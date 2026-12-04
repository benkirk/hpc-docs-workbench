#!/usr/bin/env bash
# Build NCAR/HPC-Docs main as RTD would (strict, unpinned conda.yaml), to catch
# upstream breakage or plugin drift before RTD does. Used locally and in CI.
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
d="$(docs_dir)"
out="${BUILD_ROOT}/canary"
mkdir -p "${out}"
note "hpc-docs at $(git -C "$d" log --oneline -1)"
(cd "$d" && in_env mkdocs build --strict --site-dir "${out}/site") 2>&1 | tee "${out}/mkdocs.log"
status="${PIPESTATUS[0]}"
note "upstream British-spelling count (advisory): $(cd "$d" && git ls-files 'docs/*.md' | sed "s|^|$d/|" | xargs python3 "${WB_ROOT}/scripts/prose_check.py" 2>&1 | grep -c ": '" || true)"
exit "${status}"
