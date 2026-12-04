#!/usr/bin/env bash
# Companion decks (quarto-livery-decks).
#   deck.sh new <deck>               scaffold decks/<deck>/<deck>.qmd from decks/_template.qmd
#   deck.sh build <deck> [targets]   make html (default), pptx, pdf, qa, ... for that deck
# Builds run in the pinned container image (decks/decks.mk), in the framework's
# bare-directory mode. FRAMEWORK=<checkout> builds with that checkout's
# Make.common instead (its own runtime choice: native env or its image).
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
cmd="${1:-}"; deck="${2:-}"; shift 2 || true
[ -n "${deck}" ] || die "usage: deck.sh new|build <deck> [targets]"
dir="${WB_ROOT}/decks/${deck}"

case "${cmd}" in
    new)
        [ ! -e "${dir}" ] || die "decks/${deck} exists"
        mkdir -p "${dir}/images"
        sed "s/@DECK@/${deck}/g" "${WB_ROOT}/decks/_template.qmd" > "${dir}/${deck}.qmd"
        note "created decks/${deck}/${deck}.qmd; cookbooks: vendor/quarto-livery-decks/decks/{quickstart,sample}"
        ;;
    build)
        [ -f "${dir}/${deck}.qmd" ] || die "no decks/${deck}/${deck}.qmd"
        [ "$#" -gt 0 ] || set -- html
        if [ -n "${FRAMEWORK:-}" ]; then
            fw="$(cd "${FRAMEWORK}" && pwd)"
            note "building with ${fw}/Make.common"
            make -C "${dir}" -f "${fw}/Make.common" DECKS="${deck}" "$@"
        else
            image="$(decks_var DECKS_IMAGE):$(decks_var DECKS_IMAGE_TAG)"
            runtime="${DECKS_RUNTIME:-docker}"
            note "building in ${image} (${runtime})"
            "${runtime}" run --rm --user "$(id -u):$(id -g)" -v "${dir}:/work" "${image}" make DECKS="${deck}" "$@"
        fi
        ls -lh "${dir}/${deck}".{html,pptx,pdf} 2>/dev/null || true
        ;;
    *) die "unknown command '${cmd}' (new|build)" ;;
esac
