#!/usr/bin/env bash
# Read the Docs preview for a PR: build state and URL, from RTD's public API.
#   rtd-preview.sh <PR> [--wait]
# RTD builds every PR (legacy webhook integration) but posts no GitHub status,
# so this is how to know when the preview is ready.
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
pr="${1:-}"; [ -n "$pr" ] || die "usage: rtd-preview.sh <PR> [--wait]"
wait="${2:-}"
url="https://${RTD_PROJECT}--${pr}.org.readthedocs.build/en/${pr}/"
api="https://readthedocs.org/api/v3/projects/${RTD_PROJECT}/builds/?limit=50"

latest() {
    curl -fsS "${api}" | python3 -c '
import json, sys
pr = sys.argv[1]
for b in json.load(sys.stdin)["results"]:
    if b["version"] == pr:
        print(b["state"]["code"], b["success"], b["created"], b["commit"][:9])
        break
else:
    print("none")' "${pr}"
}

while :; do
    read -r state success created commit <<<"$(latest)"
    if [ "${state}" = "none" ]; then
        echo "PR ${pr}: no RTD build among the latest 50"
    else
        echo "PR ${pr}: ${state} (success=${success}) commit ${commit} at ${created}"
    fi
    if [ "${wait}" != "--wait" ] || [ "${state}" = "finished" ] || [ "${state}" = "cancelled" ]; then break; fi
    sleep 20
done
code=$(curl -s -o /dev/null -w '%{http_code}' "${url}")
echo "preview: ${url} (HTTP ${code})"
[ "${state}" != "finished" ] || [ "${success}" = "True" ]
