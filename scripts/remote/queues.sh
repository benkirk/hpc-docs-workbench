#!/bin/bash
# Read-only, runs on Derecho or Casper: the PBS queues and their limits.
# The live qstat binary: Derecho's default qstat is a cached wrapper.
set -uo pipefail
q=/opt/pbs/bin/qstat
[ -x "$q" ] || q="qstat"
"$q" -Q -f 2>&1
