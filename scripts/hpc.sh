#!/usr/bin/env bash
# Reach Derecho and Casper over Ben's ssh ControlMaster sockets (rules: .claude/rules/hpc.md).
#   hpc.sh check [host...]                 is each master live? (default: derecho casper)
#   hpc.sh run <host> '<command>'          one command in a remote login shell
#   hpc.sh script <host> <file> [args...]  run a local script remotely (nothing is copied there)
#   hpc.sh snapshot [host...]              read-only readers -> build/hpc/<host>/<date>/, latest -> it
#   hpc.sh modules-list <branch> [host...] regenerate the docs' module lists with upstream's
#                                          utils/update_module_list.sh, in worktrees/<branch>
# HPC_TIMEOUT (seconds, default 120) bounds each call. HPC_PROBE=0 skips the network probe.
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"

TIMEOUT="${HPC_TIMEOUT:-120}"
REMOTE="${WB_ROOT}/scripts/remote"
SNAP_ROOT="${HPC_SNAPSHOT_DIR:-${BUILD_ROOT}/hpc}"

# Can we reach port 22 at all? Tells a dead socket from a dead VPN.
probe() {
    [ "${HPC_PROBE:-1}" = 0 ] && return 0
    "$(hpc_timeout_bin)" 5 bash -c ": </dev/tcp/$1.hpc.ucar.edu/22" 2>/dev/null
}

cmd_check() {
    local h bad=0
    [ $# -gt 0 ] || set -- derecho casper
    for h in "$@"; do
        hpc_host "$h"
        if ssh -O check "$h" 2>/dev/null; then
            echo "$h: master running"
        elif ! probe "$h"; then
            echo "$h: cannot reach $h.hpc.ucar.edu:22: check the VPN" >&2
            bad=1
        else
            echo "$h: no master" >&2
            hpc_dead_hint "$h"
            bad=1
        fi
    done
    return "$bad"
}

# snap_one <host>: write the readers' output to a dated directory; move `latest`
# only when the module listing came back non-empty.
snap_one() {
    local h=$1 day dir
    day=$(date +%F)
    dir="${SNAP_ROOT}/${h}/${day}"
    mkdir -p "$dir"
    note "$h: modules, queues, login environment -> ${dir#"${WB_ROOT}/"}"
    hpc_script "$TIMEOUT" "$h" "${REMOTE}/modules.sh" spider > "${dir}/modules-spider.txt"
    # The rest is useful but not required: a failure warns and the snapshot stands.
    hpc_script "$TIMEOUT" "$h" "${REMOTE}/modules.sh" avail > "${dir}/modules-avail.txt" \
        || echo "warning: $h: module avail failed" >&2
    hpc_script "$TIMEOUT" "$h" "${REMOTE}/queues.sh" > "${dir}/queues.txt" \
        || echo "warning: $h: qstat -Q -f failed" >&2
    hpc_script "$TIMEOUT" "$h" "${REMOTE}/env.sh" > "${dir}/env.txt" \
        || echo "warning: $h: env.sh failed" >&2
    grep -qE '^[A-Za-z0-9].*/' "${dir}/modules-spider.txt" \
        || die "$h: module -t spider came back empty; latest left as it was"
    ln -sfn "$day" "${SNAP_ROOT}/${h}/latest"
    echo "$h: $(wc -l < "${dir}/modules-spider.txt" | tr -d ' ') modules, snapshot ${day}"
}

cmd_snapshot() {
    local h
    [ $# -gt 0 ] || set -- derecho casper
    for h in "$@"; do hpc_host "$h"; done
    for h in "$@"; do snap_one "$h"; done
}

# modules-list: upstream's script runs `ssh <host>.hpc.ucar.edu "<command>"`.
# A shim first on PATH turns each such call into hpc_run: BatchMode, a timeout,
# a login shell for module init, and the alias (same ControlMaster socket).
cmd_modules_list() {
    local branch=${1:-} dir sys out h
    shift || true
    [ -n "$branch" ] || die "usage: hpc.sh modules-list <branch> [derecho|casper ...]"
    if [ -d "$branch" ]; then dir=$branch; else dir=$(docs_dir "$branch"); fi
    [ -f "${dir}/utils/update_module_list.sh" ] || die "no utils/update_module_list.sh in $dir"
    [ $# -gt 0 ] || set -- derecho casper
    for sys in "$@"; do
        case $sys in derecho|casper) ;; *) die "modules-list: derecho or casper, not '$sys'" ;; esac
    done
    shim=$(mktemp -d)  # global: the EXIT trap runs after this function returns
    trap 'rm -rf "$shim"' EXIT
    cat > "${shim}/ssh" <<SHIM
#!/usr/bin/env bash
# Written by hpc.sh modules-list: ssh <host> "<command>" -> hpc_run.
export PATH="\${PATH#"${shim}:"}"  # the real ssh, not this shim
source "${WB_ROOT}/scripts/common.sh"
host=\${1%.hpc.ucar.edu}
hpc_run "${TIMEOUT}" "\$host" "\${*:2}"
SHIM
    chmod +x "${shim}/ssh"
    for sys in "$@"; do
        out="${dir}/docs/compute-systems/${sys}/${sys}-modules-list.md"
        h=$(mktemp)
        note "$sys: utils/update_module_list.sh $sys -> ${out#"${dir}/"}"
        (cd "$dir" && PATH="${shim}:${PATH}" bash ./utils/update_module_list.sh "$sys") > "$h" \
            || { rm -f "$h"; die "$sys: update_module_list.sh failed; ${out#"${dir}/"} unchanged"; }
        # Both sections must have content: an ssh failure leaves empty fences.
        if [ "$(grep -cE '^[[:space:]]+[A-Za-z0-9][^[:space:]]*/' "$h")" -lt 20 ]; then
            rm -f "$h"
            die "$sys: listing looks empty; ${out#"${dir}/"} unchanged"
        fi
        mv "$h" "$out"
    done
    git -C "$dir" diff --stat -- docs/compute-systems
}

sub=${1:-}
shift || true
case "$sub" in
    check) cmd_check "$@" ;;
    run)
        [ $# -eq 2 ] || die "usage: hpc.sh run <host> '<command>'"
        hpc_run "$TIMEOUT" "$1" "$2" ;;
    script)
        [ $# -ge 2 ] || die "usage: hpc.sh script <host> <file> [args...]"
        hpc_script "$TIMEOUT" "$@" ;;
    snapshot) cmd_snapshot "$@" ;;
    modules-list) cmd_modules_list "$@" ;;
    *) sed -n '2,10s/^# \{0,1\}//p' "$0" >&2; exit 2 ;;
esac
