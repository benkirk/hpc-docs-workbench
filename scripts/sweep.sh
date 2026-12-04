#!/usr/bin/env bash
# Consistency leads for a branch (what it changes), or the whole tree.
#   sweep.sh [branch]
# A review-<PR> worktree is judged against the base pr_brief.sh recorded.
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
b="${1:-}"
if [ -z "$b" ]; then
    exec python3 "${WB_ROOT}/scripts/sweep.py" --repo "$(docs_dir)"
fi
d="$(docs_dir "$b")"
args=(--repo "$d" --changed)
[ -s "${BUILD_ROOT}/${b}/base" ] && args+=(--base "$(cat "${BUILD_ROOT}/${b}/base")")
exec python3 "${WB_ROOT}/scripts/sweep.py" "${args[@]}"
