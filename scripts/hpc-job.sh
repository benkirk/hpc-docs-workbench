#!/usr/bin/env bash
# Run a docs PBS job script on Derecho or Casper and bring its output home.
#   hpc-job.sh --gate=small|big <host> <branch> <file> <page> <N> [queue]
# Give <file> (a script) or <page> + <N> (the Nth fenced block in a docs page
# holding #PBS; <page> is a path, or relative to the branch's checkout or its docs/).
#
# --gate=small (make job): at most 1 node, no job arrays; a walltime over 30
# minutes (or none) is cut to 30 minutes on the qsub line. --gate=big (make
# big-job, Ben's OK each time) lifts both. Only the flag decides; no env var does.
#
# The staged copy charges HPC_ACCOUNT (SCSG0001) and sends no mail. The job is
# submitted with qsub -W block=true, so this script returns when the job ends,
# with its exit status: run it in the background. Output lands in
# build/<branch>/jobs/<run>/ (HPC_JOBS_DIR overrides).
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"

usage() { sed -n '2,5s/^# \{0,1\}//p' "$0" >&2; exit 2; }
[ $# -ge 6 ] || usage
case "$1" in
    --gate=small) big=0 ;;
    --gate=big) big=1 ;;
    *) usage ;;
esac
host=$2 branch=$3 file=$4 page=$5 nth=$6 queue=${7:-}
case "$host" in derecho|casper) ;; *) die "make job: H=derecho or H=casper, not '${host}'" ;; esac
label=${branch:-main}
LIMIT_SECS=1800
JOB_TIMEOUT="${HPC_JOB_TIMEOUT:-10800}"

stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT

# 1. The script.
if [ -n "$file" ]; then
    [ -f "$file" ] || die "no such file: $file"
    cp "$file" "${stage}/job.pbs"
    name=$(basename "${file%.*}")
elif [ -n "$page" ]; then
    [ -n "$nth" ] || die "P= needs N=<block number> (pbsjob.py count <page> says how many)"
    if [ -f "$page" ]; then
        src=$page
    else
        root=$(docs_dir "$branch")
        src="${root}/${page}"
        [ -f "$src" ] || src="${root}/docs/${page}"
        [ -f "$src" ] || die "no page $page in ${root#"${WB_ROOT}/"}"
    fi
    python3 "${WB_ROOT}/scripts/pbsjob.py" extract "$src" "$nth" > "${stage}/job.pbs"
    name="$(basename "${src%.md}")-${nth}"
else
    usage
fi

# 2. Size gate.
read -r nodes wall array squeue < <(python3 "${WB_ROOT}/scripts/pbsjob.py" size "${stage}/job.pbs")
qsub_args=(-W block=true -A "$HPC_ACCOUNT" -m n)
if [ "$big" = 0 ]; then
    [ "$nodes" -le 1 ] || die "the script asks for ${nodes} nodes; make job runs 1. A bigger job is 'make big-job', with Ben's OK."
    [ "$array" = 0 ] || die "the script is a job array (#PBS -J); make job runs none. Use 'make big-job', with Ben's OK."
    if [ "$wall" = - ] || [ "$wall" -gt "$LIMIT_SECS" ]; then
        note "walltime ${wall/#-/unset} s -> 00:30:00 on the qsub line (make job's limit)"
        qsub_args+=(-l walltime=00:30:00)
    fi
fi
if [ -n "$queue" ]; then
    qsub_args+=(-q "$queue")
elif [ "$squeue" = - ]; then
    case "$host" in derecho) qsub_args+=(-q main) ;; casper) qsub_args+=(-q casper) ;; esac
fi

# 3. Staged copy: our account, no mail to a placeholder address.
sed -E -i.bak \
    -e "s/^([[:space:]]*#PBS[[:space:]]+-A)([[:space:]].*)?\$/\\1 ${HPC_ACCOUNT}/" \
    -e '/^[[:space:]]*#PBS[[:space:]]+-M([[:space:]]|$)/d' \
    "${stage}/job.pbs"
rm -f "${stage}/job.pbs.bak"

run="$(date +%Y%m%d-%H%M%S)-${name}"
out="${HPC_JOBS_DIR:-${BUILD_ROOT}/${label}/jobs}/${run}"
mkdir -p "$out"
cp "${stage}/job.pbs" "${out}/job.pbs"

# 4. Upload to a scratch directory of its own (nothing else is written remotely).
rdir=$(hpc_run 60 "$host" ": \"\${SCRATCH:?SCRATCH is not set}\"
d=\"\$SCRATCH/hpc-docs-workbench/${label}/${run}\"
mkdir -p \"\$d\" && echo \"\$d\"" | tail -1)
[ -n "$rdir" ] || die "could not make a scratch directory on $host"
q_rdir=$(printf '%q' "$rdir")
hpc_ssh 60 "$host" "cat > ${q_rdir}/job.pbs" < "${stage}/job.pbs"

# 5. Submit and wait.
note "$host: qsub ${qsub_args[*]} job.pbs  (in ${rdir})"
rc=0
HPC_ALIVE_MAX=24 hpc_run "$JOB_TIMEOUT" "$host" \
    "cd ${q_rdir} && qsub $(printf '%q ' "${qsub_args[@]}") -o ${q_rdir}/ -e ${q_rdir}/ job.pbs" \
    | tee "${out}/qsub.log" || rc=$?
jobid=$(grep -oE '^[0-9]+(\[\])?\.[A-Za-z0-9.-]+' "${out}/qsub.log" | head -1 || true)

# 6. Bring the output home, whatever the exit status.
hpc_ssh 120 "$host" "cd ${q_rdir} && tar cf - --exclude=job.pbs ." | tar xf - -C "$out" \
    || echo "warning: could not fetch ${rdir}" >&2

case $rc in
    0) echo "job ${jobid:-?} on ${host}: exit 0. Output: ${out#"${WB_ROOT}/"}" ;;
    124|255) echo "job ${jobid:-?} on ${host}: lost the connection while waiting. The job may still run: /opt/pbs/bin/qstat -x ${jobid:-<id>}, at most every 30 s" >&2 ;;
    *) echo "job ${jobid:-?} on ${host}: exit ${rc}. Output: ${out#"${WB_ROOT}/"}" >&2 ;;
esac
exit "$rc"
