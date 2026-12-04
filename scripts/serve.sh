#!/usr/bin/env bash
# mkdocs serve a worktree (or hpc-docs/ when no branch is given).
# The port is stable per branch, so several worktrees can serve at once.
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
b="${1:-}"; d="$(docs_dir "$b")"
if [ -z "${PORT:-}" ]; then
    if [ -z "$b" ]; then PORT=8000
    else PORT=$(( 8001 + $(printf '%s' "$b" | cksum | cut -d' ' -f1) % 98 )); fi
fi
note "serving ${d#"${WB_ROOT}"/} at http://127.0.0.1:${PORT}/"
cd "$d"
exec env DISABLE_MKDOCS_2_WARNING=true NO_MKDOCS_2_WARNING=1 PATH="${CONDA_PREFIX_WB}/bin:${PATH}" mkdocs serve --strict --dev-addr "127.0.0.1:${PORT}" ${SERVE_ARGS:+"${SERVE_ARGS}"}
