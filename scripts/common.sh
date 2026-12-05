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

# --- Derecho and Casper (rules: .claude/rules/hpc.md) -----------------------
# Plain ssh over the ControlMaster sockets Ben opens by hand (`ssh derecho true`,
# password + Duo). BatchMode makes a call with no live master fail at once
# instead of waiting on a Duo prompt. Agents never answer 2FA.
HPC_HOSTS="derecho casper gust"
HPC_ACCOUNT="${HPC_ACCOUNT:-SCSG0001}"

# hpc_host <name>: die unless <name> is a host alias these scripts may use.
# The dec???? aliases carry RemoteCommand + RequestTTY and break scripted calls.
hpc_host() {
    case " ${HPC_HOSTS} " in
        *" ${1:-} "*) ;;
        *) die "host '${1:-}' is not one of: ${HPC_HOSTS} (the dec???? aliases are interactive only)" ;;
    esac
}

hpc_timeout_bin() {
    command -v timeout || command -v gtimeout || die "no timeout(1): brew install coreutils"
}

hpc_dead_hint() {
    echo "error: no live ssh master for $1 (or the VPN is down)." >&2
    echo "  Ask Ben to type this in the Claude prompt, then retry once:  ! ssh $1 true" >&2
}

# hpc_ssh <seconds> <host> <remote command...>: one ssh call under a timeout.
# HPC_ALIVE_MAX raises the keepalive tolerance for long waits (qsub -W block=true).
hpc_ssh() {
    local secs=$1 host=$2 rc=0 t
    shift 2
    hpc_host "$host"
    t=$(hpc_timeout_bin)
    "$t" "$secs" ssh -o BatchMode=yes -o ConnectTimeout=8 \
        -o ServerAliveInterval=5 -o "ServerAliveCountMax=${HPC_ALIVE_MAX:-2}" \
        "$host" "$@" || rc=$?
    case $rc in
        255) hpc_dead_hint "$host" ;;
        124) echo "error: ssh $host timed out after ${secs}s" >&2 ;;
    esac
    return "$rc"
}

# hpc_run <seconds> <host> <command>: run <command> in a remote login shell, so
# the module system is initialized. The command travels on stdin: no quoting.
hpc_run() {
    printf '%s\n' "$3" | hpc_ssh "$1" "$2" bash -l -s
}

# hpc_script <seconds> <host> <local script> [args...]: run a local script remotely.
hpc_script() {
    local secs=$1 host=$2 file=$3 args=""
    shift 3
    [ -f "$file" ] || die "no such script: $file"
    [ $# -eq 0 ] || args=$(printf '%q ' "$@")
    hpc_ssh "$secs" "$host" bash -l -s -- "$args" < "$file"
}
