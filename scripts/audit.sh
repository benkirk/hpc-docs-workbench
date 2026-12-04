#!/usr/bin/env bash
# Whole-tree consistency report of hpc-docs/ (origin/main), for docs-audit.
#   audit.sh [area]      area: a directory under docs/, e.g. pbs or compute-systems/casper
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
area="${1:-}"
d="$(docs_dir)"
out="${BUILD_ROOT}/audit"; mkdir -p "${out}"
args=(--repo "$d" --markdown)
[ -n "${area}" ] && args+=(--area "${area}")
python3 "${WB_ROOT}/scripts/sweep.py" "${args[@]}" > "${out}/report.md"
python3 "${WB_ROOT}/scripts/sweep.py" "${args[@]/--markdown/--json}" > "${out}/report.json"
sed -n '1,/^$/p;/^| Detector/,/^$/p' "${out}/report.md"
note "report: ${out#"${WB_ROOT}"/}/report.md (and report.json)"
