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
        wt="${WT_ROOT}/${b}"
        if [ -e "${wt}/.git" ]; then
            # git refuses to remove a worktree holding a submodule (themes/)
            # without --force, so check for local work ourselves first.
            dirty="$(git -C "${wt}" status --porcelain --ignore-submodules=dirty)"
            [ -z "${dirty}" ] || die "worktrees/${b} has uncommitted changes:
${dirty}"
            git -C "${DOCS_CLONE}" worktree remove --force "${wt}"
        fi
        rm -rf "${BUILD_ROOT:?}/${b}"
        # Upstream squash-merges, so 'branch -d' rarely sees the branch as
        # merged: also accept a merged PR whose head was this branch at this commit.
        head="$(git -C "${DOCS_CLONE}" rev-parse --verify --quiet "refs/heads/${b}" || true)"
        merged_pr=""
        if [ -n "${head}" ] && command -v gh >/dev/null; then
            merged_pr="$(gh pr list --repo NCAR/HPC-Docs --state merged --head "${b}" \
                --json number,headRefOid --jq ".[] | select(.headRefOid == \"${head}\") | .number" 2>/dev/null | head -1)"
        fi
        if [ -z "${head}" ]; then
            :
        elif git -C "${DOCS_CLONE}" branch -d "${b}" >/dev/null 2>&1; then
            note "deleted merged local branch ${b}"
        elif [ -n "${merged_pr}" ]; then
            git -C "${DOCS_CLONE}" branch -D "${b}" >/dev/null
            note "deleted local branch ${b} (squash-merged as #${merged_pr})"
        else
            note "kept local branch ${b} (no merged PR at its tip; 'git -C hpc-docs branch -D ${b}' to drop it)"
        fi
        git -C "${DOCS_CLONE}" fetch --quiet --prune origin || true
        ;;
    *) die "unknown command '${cmd}' (new|list|rm)" ;;
esac
