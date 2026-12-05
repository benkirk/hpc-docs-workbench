#!/bin/bash
# Read-only, runs on Derecho or Casper: what a fresh login shell gets.
# Paths printed here hold the user name: they stay in build/, never in a PR.
set -uo pipefail
echo "NCAR_HOST=${NCAR_HOST:-}"
echo "SCRATCH=${SCRATCH:-}"
echo "WORK=${WORK:-}"
echo "kernel=$(uname -r)"
grep -E '^PRETTY_NAME=' /etc/os-release 2>/dev/null
echo "lmod=$(module --version 2>&1 | grep -oE 'Version [0-9][^ ]*' | head -1)"
q=/opt/pbs/bin/qstat
[ -x "$q" ] || q="qstat"
echo "pbs=$("$q" --version 2>&1 | head -1)"
echo "--- module -t list (loaded at login)"
module -t list 2>&1
