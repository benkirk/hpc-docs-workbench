#!/bin/bash
# Read-only, runs on Derecho or Casper (streamed by hpc.sh, never copied there).
#   modules.sh avail    the default module view, as the docs' module lists show it
#   modules.sh spider   every name/version, one per line (module -t spider)
# Lmod writes to stderr; both views go to stdout.
set -uo pipefail
case "${1:-}" in
    avail)  module --width=80 avail 2>&1 ;;
    spider) module -t spider 2>&1 | grep -E '^[A-Za-z0-9].*/' | sed 's/[[:space:]]*$//' | sort -u ;;
    *) echo "usage: modules.sh avail|spider" >&2; exit 2 ;;
esac
