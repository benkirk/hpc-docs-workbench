# source etc/config_env.sh -- activate the workbench env (built by `make conda-env`).
_wb_root="$(cd "$(dirname "${BASH_SOURCE[0]:-${(%):-%x}}")/.." && pwd)"
if [ -d "${_wb_root}/conda-env" ]; then
    eval "$(conda shell."$(basename "${SHELL}")" hook 2>/dev/null)" || true
    conda activate "${_wb_root}/conda-env"
else
    echo "no ${_wb_root}/conda-env yet: run 'make conda-env'" >&2
fi
unset _wb_root
