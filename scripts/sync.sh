#!/usr/bin/env bash
# Bring hpc-docs/ up to date with NCAR/HPC-Docs main.
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
d="$(docs_dir)"
git -C "$d" fetch --prune origin
branch="$(git -C "$d" branch --show-current)"
if [ "${branch}" = "main" ]; then
    git -C "$d" merge --ff-only origin/main
else
    note "hpc-docs/ is on '${branch}', not main; only fetched"
fi
git -C "$d" submodule update --init --recursive
git -C "$d" log --oneline -1
