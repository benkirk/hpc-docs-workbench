#!/usr/bin/env bash
# Screenshot a page of a built site (run `make check B=...` first), with the
# headless Chromium in the pinned livery image, so an agent can look at what
# it changed. Prints the PNG path.
#   screenshot.sh <branch|main> <page path, e.g. getting-started/> [width] [height]
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
b="${1:-main}"; path="${2:-}"; w="${3:-1400}"; h="${4:-1800}"
site="${BUILD_ROOT}/${b}/site"
[ -d "${site}" ] || die "no ${site#"${WB_ROOT}"/}: run 'make check B=${b}' first"
shots="${BUILD_ROOT}/${b}/shots"; mkdir -p "${shots}"
name="$(printf '%s' "${path:-index}" | tr '/' '_' | sed 's/_$//')"
port=$(( 8700 + RANDOM % 200 ))
python3 -m http.server "${port}" --bind 0.0.0.0 --directory "${site}" >/dev/null 2>&1 &
srv=$!; trap 'kill ${srv} 2>/dev/null' EXIT
sleep 1
image="$(decks_var DECKS_IMAGE):$(decks_var DECKS_IMAGE_TAG)"
"${DECKS_RUNTIME:-docker}" run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "${shots}:/out" --add-host=host.docker.internal:host-gateway \
    --entrypoint /opt/pw-browsers/headless_shell "${image}" \
    --no-sandbox --hide-scrollbars --virtual-time-budget=10000 --window-size="${w},${h}" \
    --screenshot="/out/${name}.png" "http://host.docker.internal:${port}/${path}" >/dev/null 2>&1 \
    || die "screenshot failed"
echo "${shots}/${name}.png"
