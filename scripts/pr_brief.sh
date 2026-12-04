#!/usr/bin/env bash
# Brief for reviewing an NCAR/HPC-Docs pull request (the doc-review skill).
#   pr_brief.sh <PR>
# Fetches pull/<PR>/head into a local branch review-<PR> with a worktree at
# worktrees/review-<PR> (fork PRs work too), records the base the PR is
# judged against, prints the PR, recent merged PRs touching the same files,
# and the consistency sweep of what the PR changes.
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
pr="${1:-}"; [ -n "${pr}" ] || die "usage: pr_brief.sh <PR>"
repo="NCAR/HPC-Docs"
b="review-${pr}"
json="$(gh pr view "${pr}" --repo "${repo}" --json number,title,author,state,url,headRefName,headRepositoryOwner,mergeCommit,mergedAt,additions,deletions,files,body)"
field() { python3 -c 'import json,sys; d=json.loads(sys.argv[1]); print(eval(sys.argv[2]))' "${json}" "$1"; }

git -C "${DOCS_CLONE}" fetch --quiet origin "+pull/${pr}/head:${b}" 2>/dev/null \
    || git -C "${DOCS_CLONE}" fetch --quiet origin "+refs/pull/${pr}/head:${b}"
git -C "${DOCS_CLONE}" fetch --quiet origin main
if [ -e "${WT_ROOT}/${b}/.git" ]; then
    git -C "${WT_ROOT}/${b}" diff --quiet || die "worktrees/${b} has local edits; commit or discard them first"
    git -C "${WT_ROOT}/${b}" reset --quiet --hard "${b}"
else
    "${WB_ROOT}/scripts/wt.sh" new "${b}" >/dev/null 2>&1
fi

state="$(field 'd["state"]')"
if [ "${state}" = "MERGED" ]; then
    # Judge against main just before the merge, so later commits don't count.
    base="$(git -C "${DOCS_CLONE}" merge-base "${b}" "$(field 'd["mergeCommit"]["oid"]')^1")"
else
    base="$(git -C "${DOCS_CLONE}" merge-base "${b}" origin/main)"
fi
mkdir -p "${BUILD_ROOT}/${b}"
echo "${base}" > "${BUILD_ROOT}/${b}/base"

cat <<HDR
# PR #${pr}: $(field 'd["title"]')
author:   $(field 'd["author"]["login"]') ($(field '(d.get("headRepositoryOwner") or {}).get("login","?")'):$(field 'd["headRefName"]'))
state:    ${state} $(field 'd.get("mergedAt") or ""')
url:      $(field 'd["url"]')
preview:  https://${RTD_PROJECT}--${pr}.org.readthedocs.build/en/${pr}/
size:     +$(field 'd["additions"]') -$(field 'd["deletions"]')
worktree: worktrees/${b} (judged against ${base:0:9})

## Files
$(field '"\n".join("  +%-4s -%-4s %s" % (f["additions"], f["deletions"], f["path"]) for f in d["files"])')

## Body
$(field 'd["body"] or "(empty)"')

HDR

echo "## Other PRs merged in the 14 days before this one that touched the same files"
# Window: the 14 days before the merge (or before today, for an open PR).
until="$(field '(d.get("mergedAt") or "")[:10]')"; until="${until:-$(date -u +%Y-%m-%d)}"
since="$(python3 -c 'import datetime as d,sys; print(d.date.fromisoformat(sys.argv[1]) - d.timedelta(days=14))' "${until}")"
files="$(field '" ".join(f["path"] for f in d["files"])')"
gh pr list --repo "${repo}" --state merged --search "merged:${since}..${until}" --limit 50 \
    --json number,title,files,mergedAt | python3 -c '
import json, sys
pr, mine = int(sys.argv[1]), set(sys.argv[2].split())
hits = [(p["number"], p["title"], sorted(mine & {f["path"] for f in p["files"]}))
        for p in json.load(sys.stdin) if p["number"] != pr]
hits = [h for h in hits if h[2]]
for n, t, f in hits:
    print(f"  #{n} {t}: {chr(44).join(f)}")
print("  (none)" if not hits else "")' "${pr}" "${files}"

echo "## Consistency sweep of what the PR changes (leads, not verdicts)"
python3 "${WB_ROOT}/scripts/sweep.py" --repo "${WT_ROOT}/${b}" --changed --base "${base}"
