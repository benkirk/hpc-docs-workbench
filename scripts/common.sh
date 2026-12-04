# Sourced by the other scripts. Defines paths and small helpers.
# shellcheck shell=bash
set -euo pipefail

WB_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DOCS_CLONE="${WB_ROOT}/hpc-docs"
WT_ROOT="${WB_ROOT}/worktrees"
BUILD_ROOT="${WB_ROOT}/build"
CONDA_PREFIX_WB="${WB_ROOT}/conda-env"

UPSTREAM_URL="${UPSTREAM_URL:-git@github.com:NCAR/HPC-Docs.git}"
FORK_URL="${FORK_URL-git@github.com:benkirk/NCAR-HPC-Docs.git}"
RTD_PROJECT="${RTD_PROJECT:-ncar-hpc-docs}"

die() { echo "error: $*" >&2; exit 1; }
note() { echo "==> $*" >&2; }

# The decks pin, read from decks/decks.mk so Make and the scripts agree.
decks_var() { sed -n "s/^$1[[:space:]]*:=[[:space:]]*//p" "${WB_ROOT}/decks/decks.mk"; }

# Directory of the checkout to work in: worktrees/<B>, or the main clone when B is empty.
docs_dir() {
    local b="${1:-}"
    if [ -z "$b" ]; then
        [ -d "${DOCS_CLONE}/.git" ] || die "no hpc-docs/ clone: run 'make bootstrap'"
        echo "${DOCS_CLONE}"
    else
        [ -e "${WT_ROOT}/${b}/.git" ] || die "no worktree worktrees/${b}: run 'make new B=${b}'"
        echo "${WT_ROOT}/${b}"
    fi
}

# Run a command inside the workbench conda env without needing shell activation.
in_env() {
    [ -x "${CONDA_PREFIX_WB}/bin/python" ] || die "no conda-env/: run 'make conda-env'"
    DISABLE_MKDOCS_2_WARNING=true NO_MKDOCS_2_WARNING=1 PATH="${CONDA_PREFIX_WB}/bin:${PATH}" "$@"
}
