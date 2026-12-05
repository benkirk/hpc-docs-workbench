#!/usr/bin/env bash
# Everything a PR should pass before Ben looks at it. Runs every step, then
# fails if any failed. Prose and spelling judge only what the branch changes,
# so legacy text never blocks an unrelated PR.
#   check.sh [branch]        (no branch: the hpc-docs/ clone)
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
b="${1:-}"; d="$(docs_dir "$b")"
out="${BUILD_ROOT}/${b:-main}"
site="${out}/site"
mkdir -p "${out}"
failed=()

step() { echo; note "$1"; }

step "theme.yml symlink (upstream CI: verify_default_theme)"
if [ "$(readlink "${d}/theme.yml")" = "themes/NCAR_primary.yml" ]; then echo ok
else echo "theme.yml must link to themes/NCAR_primary.yml"; failed+=(theme); fi

step "mkdocs build --strict -> ${site#"${WB_ROOT}"/}"
if (cd "$d" && in_env mkdocs build --strict --quiet --site-dir "${site}") 2>&1 | tee "${out}/mkdocs.log"; [ "${PIPESTATUS[0]}" -eq 0 ]; then
    echo ok
else failed+=(build); fi

step "new pages are in the nav (upstream ignores omitted files)"
in_env python3 "${WB_ROOT}/scripts/navcheck.py" "$d" || failed+=(nav)

step "anchors the branch newly breaks (headings renamed or removed, links to missing #ids)"
in_env python3 "${WB_ROOT}/scripts/sweep.py" --repo "$d" --changed --only anchors --new-only --fail \
    && echo ok || failed+=(anchors)

step "consistency leads on what the branch changes (advisory: read each in context)"
in_env python3 "${WB_ROOT}/scripts/sweep.py" --repo "$d" --changed --new-only \
    --only removed,inbound,facts,dates,modules,retired,copies || true

step "house style on what the branch adds (American spelling, slop, em dashes; warnings advise)"
in_env python3 "${WB_ROOT}/scripts/prose_check.py" --changed "$d" --codespell || failed+=(style)

changed=()
while IFS= read -r f; do changed+=("$f"); done < <(cd "$d" && {
    git diff --name-only --diff-filter=AMR "$(git merge-base HEAD origin/main)" --
    git ls-files --others --exclude-standard
} | sort -u)

step "codespell, upstream dictionary and ignore list, on ${#changed[@]} changed file(s)"
if [ "${#changed[@]}" -gt 0 ]; then
    # *-slides.html: decks embedded by deck-embed.sh (minified JS and base64, not
    # prose). Upstream's spellcheck.yml and .pre-commit-config.yaml skip it too.
    (cd "$d" && in_env codespell --ignore-words=.github/workflows/codespell.txt \
        --skip='LICENSE*,*-slides.html' "${changed[@]}") \
        && echo ok || failed+=(codespell)
else echo "nothing changed"; fi

step "whitespace and end-of-file on changed files (upstream pre-commit fixers)"
ws=0
for f in "${changed[@]}"; do
    [ -f "$d/$f" ] || continue
    case "$f" in *.png|*.jpg|*.jpeg|*.gif|*.pdf|*.svg|*.ico|*.html) continue ;; esac
    if grep -n -E '[[:space:]]+$' "$d/$f" | sed "s|^|$f:|" | head -5 | grep .; then ws=1; fi
    if [ -s "$d/$f" ] && [ -n "$(tail -c1 "$d/$f")" ]; then echo "$f: no newline at end of file"; ws=1; fi
done
[ "$ws" -eq 0 ] && echo ok || failed+=(whitespace)

step "internal links the branch newly breaks (lychee --offline vs a baseline build of origin/main)"
if [ -d "${site}" ]; then
    # Baseline: origin/main built once per upstream commit, cached in build/baseline.
    base="${BUILD_ROOT}/baseline"
    base_sha="$(git -C "$d" rev-parse "$(git -C "$d" merge-base HEAD origin/main)")"
    if [ "$(cat "${base}/.sha" 2>/dev/null)" != "${base_sha}" ]; then
        note "building baseline at ${base_sha:0:9} (cached after this)"
        rm -rf "${base}"; mkdir -p "${base}"
        git -C "${DOCS_CLONE}" worktree add --quiet --detach "${base}/src" "${base_sha}"
        git -C "${base}/src" submodule update --init --recursive --quiet
        (cd "${base}/src" && in_env mkdocs build --quiet --site-dir "${base}/site") > "${base}/mkdocs.log" 2>&1 || true
        git -C "${DOCS_CLONE}" worktree remove --force "${base}/src"
        echo "${base_sha}" > "${base}/.sha"
    fi
    if [ -n "$b" ]; then
        in_env python3 "${WB_ROOT}/scripts/links.py" "${site}" --baseline "${base}/site" || failed+=(links)
    else
        in_env python3 "${WB_ROOT}/scripts/links.py" "${site}" || true   # main itself: report only
    fi
else echo "skipped: no site (build failed)"; failed+=(links); fi

echo
if [ "${#failed[@]}" -eq 0 ]; then
    note "check passed: ${d#"${WB_ROOT}"/}"
else
    note "check FAILED: ${failed[*]}"
    exit 1
fi
