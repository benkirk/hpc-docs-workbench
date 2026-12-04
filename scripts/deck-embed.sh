#!/usr/bin/env bash
# Embed a companion deck in a docs page of a worktree.
#   deck-embed.sh <deck> <branch> <page>  [MODE=html|gslides]
#     <page> is relative to docs/, e.g. getting-started/tutorials-and-calendar/globus.md
# MODE=html (default): copy decks/<deck>/<deck>.html (self-contained) next to the
#   page as <deck>-slides.html and print an iframe snippet for the page.
# MODE=gslides: print the house-style Google Slides snippet from decks/<deck>/gslides.id.
# The snippet is printed, not inserted: place it where the page wants it.
# shellcheck source=common.sh
source "$(dirname "$0")/common.sh"
deck="${1:-}"; b="${2:-}"; page="${3:-}"; mode="${MODE:-html}"
[ -n "${deck}" ] && [ -n "${page}" ] || die "usage: deck-embed.sh <deck> <branch> <page.md>"
src="${WB_ROOT}/decks/${deck}"

case "${mode}" in
    gslides)
        [ -s "${src}/gslides.id" ] || die "no decks/${deck}/gslides.id (upload the pptx to Google Slides, paste its file ID there)"
        id="$(tr -d '[:space:]' < "${src}/gslides.id")"
        cat <<SNIP
<iframe src="https://docs.google.com/presentation/d/${id}/embed?start=false&loop=false&delayms=3000" frameborder="0" width="1280" height="836" allowfullscreen="true" mozallowfullscreen="true" webkitallowfullscreen="true"></iframe>

[Slides](https://docs.google.com/presentation/d/${id})
SNIP
        ;;
    html)
        d="$(docs_dir "$b")"
        [ -f "${d}/docs/${page}" ] || die "no docs/${page} in ${d#"${WB_ROOT}"/}"
        [ -f "${src}/${deck}.html" ] || die "no decks/${deck}/${deck}.html: run 'make deck D=${deck}'"
        grep -q 'embed-resources: *true' "${src}/${deck}.qmd" \
            || die "decks/${deck}/${deck}.qmd must set engine-revealjs: embed-resources: true"
        pagedir="$(dirname "${page}")"
        file="${deck}-slides.html"
        cp "${src}/${deck}.html" "${d}/docs/${pagedir}/${file}"
        note "copied ${file} ($(du -h "${d}/docs/${pagedir}/${file}" | cut -f1)) to docs/${pagedir}/"
        # Directory URLs: foo.md is served at foo/, index.md at its directory.
        case "$(basename "${page}")" in index.md|README.md) up="" ;; *) up="../" ;; esac
        cat <<SNIP
<div style="position:relative; width:100%; aspect-ratio:16/9;">
<iframe src="${up}${file}" title="${deck} slides" loading="lazy" allowfullscreen style="position:absolute; inset:0; width:100%; height:100%; border:0;"></iframe>
</div>

[Open the slides in a new tab](${file}){:target="_blank"}
SNIP
        ;;
    *) die "MODE must be html or gslides" ;;
esac
