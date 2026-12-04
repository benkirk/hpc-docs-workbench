# The one pin for companion decks: the quarto-livery-decks release whose
# container image builds them and whose git tag `make bootstrap` clones into
# vendor/ for reference. Bump here, then rerun `make bootstrap`.
DECKS_IMAGE_TAG := 26.11.2
DECKS_IMAGE     := ghcr.io/benkirk/quarto-livery-decks
DECKS_REPO      := https://github.com/benkirk/quarto-livery-decks.git
