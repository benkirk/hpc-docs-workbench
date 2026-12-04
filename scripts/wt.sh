#!/usr/bin/env bash
# Worktrees, one per PR branch, under worktrees/<branch>.
#   wt.sh new <branch>   from origin/<branch> if it exists, else a new branch off origin/main
#   wt.sh list
#   wt.sh rm <branch>    remove the worktree; delete the local branch only if merged
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
cmd="${1:-list}"; b="${2:-}"

case "${cmd}" in
    new)
        [ -n "$b" ] || die "usage: wt.sh new <branch>"
        [ ! -e "${WT_ROOT}/${b}" ] || die "worktrees/${b} already exists"
        git -C "${DOCS_CLONE}" fetch --quiet --prune origin
        if git -C "${DOCS_CLONE}" show-ref --verify --quiet "refs/heads/${b}"; then
            note "using existing local branch ${b}"
            git -C "${DOCS_CLONE}" worktree add "${WT_ROOT}/${b}" "${b}"
        elif git -C "${DOCS_CLONE}" show-ref --verify --quiet "refs/remotes/origin/${b}"; then
            note "tracking origin/${b}"
            git -C "${DOCS_CLONE}" worktree add --track -b "${b}" "${WT_ROOT}/${b}" "origin/${b}"
        else
            note "new branch ${b} off origin/main"
            git -C "${DOCS_CLONE}" worktree add --no-track -b "${b}" "${WT_ROOT}/${b}" origin/main
        fi
        git -C "${WT_ROOT}/${b}" submodule update --init --recursive --quiet
        note "ready: worktrees/${b}"
        ;;
    list)
        git -C "${DOCS_CLONE}" worktree list
        ;;
    rm)
        [ -n "$b" ] || die "usage: wt.sh rm <branch>"
        git -C "${DOCS_CLONE}" worktree remove "${WT_ROOT}/${b}"
        rm -rf "${BUILD_ROOT:?}/${b}"
        if git -C "${DOCS_CLONE}" branch -d "${b}" 2>/dev/null; then
            note "deleted merged local branch ${b}"
        else
            note "kept local branch ${b} (not merged into its upstream or HEAD; 'git -C hpc-docs branch -D ${b}' to drop it)"
        fi
        ;;
    *) die "unknown command '${cmd}' (new|list|rm)" ;;
esac
