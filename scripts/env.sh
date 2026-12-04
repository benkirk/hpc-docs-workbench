#!/usr/bin/env bash
# Build ./conda-env from upstream's hpc-docs/conda.yaml (what RTD uses) plus the
# checking tools, then snapshot what resolved. RTD resolves the same unpinned
# file, so the snapshot is a record for diagnosis, not a lock.
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
conda_bin="${CONDA_EXE:-$(command -v conda || true)}"
[ -n "${conda_bin}" ] || die "conda not found"
[ -f "${DOCS_CLONE}/conda.yaml" ] || die "no hpc-docs/conda.yaml: run 'make bootstrap'"

if [ -d "${CONDA_PREFIX_WB}" ]; then
    note "updating conda-env/ from hpc-docs/conda.yaml"
    "${conda_bin}" env update --quiet -p "${CONDA_PREFIX_WB}" -f "${DOCS_CLONE}/conda.yaml"
else
    note "creating conda-env/ from hpc-docs/conda.yaml"
    "${conda_bin}" env create --quiet -p "${CONDA_PREFIX_WB}" -f "${DOCS_CLONE}/conda.yaml"
fi
note "adding checking tools (conda-env-tools.yaml)"
"${conda_bin}" env update --quiet -p "${CONDA_PREFIX_WB}" -f "${WB_ROOT}/conda-env-tools.yaml"

{
    echo "# Resolved $(date -u +%Y-%m-%dT%H:%MZ) from hpc-docs@$(git -C "${DOCS_CLONE}" rev-parse --short HEAD)"
    in_env python -m pip list --format=freeze 2>/dev/null | grep -i -E '^(mkdocs|pymdown|markdown|jinja2|pygments)'
    in_env codespell --version | sed 's/^/codespell==/'
    in_env lychee --version
} > "${WB_ROOT}/etc/conda-env.lock.txt"
note "versions recorded in etc/conda-env.lock.txt"
