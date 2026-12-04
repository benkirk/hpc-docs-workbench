---
paths:
  - "decks/**"
---

# Companion decks

Loaded with anything under `decks/`. Decks are quarto-livery-decks sources.
The framework's own guide is `vendor/quarto-livery-decks/docs/authoring.md`.
Its cookbooks are `vendor/quarto-livery-decks/decks/sample/sample.qmd` (every
pattern) and `decks/quickstart/quickstart.qmd` (the headline features).

## 1. Layout

- `decks/<deck>/<deck>.qmd` plus its `images/`. `make deck-new D=<deck>`
  scaffolds from `decks/_template.qmd`.
- `decks/<deck>/gslides.id` holds the Google Slides file ID once Ben uploads
  the pptx. Commit it.
- Build outputs (`.html`, `.pptx`, `.pdf`, `*_files/`) and the framework's
  links (`_quarto.yml`, `_extensions`, `_livery`) are gitignored.

## 2. Building

- `make deck D=<deck> FMT="html pptx"` runs in
  `ghcr.io/benkirk/quarto-livery-decks:<DECKS_IMAGE_TAG>` (`decks/decks.mk`).
  No Quarto install is needed, only Docker.
- `FRAMEWORK=~/Documents/quarto-livery-decks make deck D=<deck>` builds with
  Ben's live framework checkout instead. Use it when the deck needs a framework
  fix. The fix lands in quarto-livery-decks first, then the pin moves here.
- `make deck-qa D=<deck>` runs the framework's visual QA. Load the
  `deck-polish` skill to read its report and apply fixes. Where that skill says
  `make -C decks/<deck> qa` or `make <target>` in the deck directory, run
  `make deck D=<deck> FMT=<target>` from the workbench root instead (deck
  directories here have no Makefile).

## 3. Publishing

- **HTML in the docs** needs `embed-resources: true` and `chalkboard: false`
  under `format: engine-revealjs:` (the template sets both). The result is one
  file of roughly 7–10 MB, most of it the livery's fonts and art. Math loads
  MathJax from a CDN at view time, as the docs site does. Mermaid is embedded.
- **Google Slides**: build the pptx. The framework keeps its pptx importable by
  Google Slides (no `stroke="0"` paths, PNG fallbacks for SVG); movies
  become their poster frames.

## 4. Content

A deck accompanies a docs page; it does not replace it. One idea per slide,
the detail stays on the page, and the deck links back to the page. Use NCAR
system names and real commands (PBS directives, module names) that match the
page. American spelling.
