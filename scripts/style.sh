#!/usr/bin/env bash
# House-style counts (scripts/prose_check.py with etc/style-rules.toml).
#   style.sh [branch] [area]
# With a branch: what it adds, hit by hit. With an area (a directory under
# docs/) or neither: every line of upstream main, as counts per rule and page.
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
b="${1:-}"
area="${2:-}"
if [ -n "$b" ]; then
    exec python3 "${WB_ROOT}/scripts/prose_check.py" --changed "$(docs_dir "$b")"
fi
d="$(docs_dir)"
files=()
while IFS= read -r f; do
    files+=("$d/$f")
done < <(git -C "$d" ls-files "docs/${area}" | grep '\.md$')
[ "${#files[@]}" -gt 0 ] || die "no pages under docs/${area}"
python3 "${WB_ROOT}/scripts/prose_check.py" --summary "${files[@]}" || true
