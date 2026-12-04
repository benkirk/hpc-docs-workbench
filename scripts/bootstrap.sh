#!/usr/bin/env bash
# Clone (or refresh) the managed checkouts: NCAR/HPC-Docs into hpc-docs/ and the
# pinned quarto-livery-decks into vendor/. Safe to rerun.
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"

if [ ! -d "${DOCS_CLONE}/.git" ]; then
    note "cloning ${UPSTREAM_URL} -> hpc-docs/"
    git clone --recurse-submodules "${UPSTREAM_URL}" "${DOCS_CLONE}"
else
    note "hpc-docs/ exists; fetching"
    git -C "${DOCS_CLONE}" fetch --prune origin
fi

if [ -n "${FORK_URL}" ] && ! git -C "${DOCS_CLONE}" remote get-url fork >/dev/null 2>&1; then
    note "adding remote 'fork' -> ${FORK_URL}"
    git -C "${DOCS_CLONE}" remote add fork "${FORK_URL}"
fi

# Hooks live in the common git dir, so every worktree shares this one.
hooks_dir="$(git -C "${DOCS_CLONE}" rev-parse --path-format=absolute --git-common-dir)/hooks"
install -m 0755 "${WB_ROOT}/scripts/hooks/pre-push" "${hooks_dir}/pre-push"
note "installed pre-push guard in ${hooks_dir#"${WB_ROOT}"/}"

tag="v$(decks_var DECKS_IMAGE_TAG)"
repo="$(decks_var DECKS_REPO)"
vendor="${WB_ROOT}/vendor/quarto-livery-decks"
have="$(git -C "${vendor}" describe --tags --exact-match 2>/dev/null || true)"
if [ "${have}" != "${tag}" ]; then
    note "pinning vendor/quarto-livery-decks at ${tag}"
    rm -rf "${vendor}"
    mkdir -p "${WB_ROOT}/vendor"
    git -c advice.detachedHead=false clone --quiet --depth 1 --branch "${tag}" "${repo}" "${vendor}"
else
    note "vendor/quarto-livery-decks already at ${tag}"
fi

mkdir -p "${WT_ROOT}" "${BUILD_ROOT}"
note "done. Next: make conda-env"
