# hpc-docs-workbench

[![canary](https://github.com/benkirk/hpc-docs-workbench/actions/workflows/canary.yml/badge.svg)](https://github.com/benkirk/hpc-docs-workbench/actions/workflows/canary.yml)

A workbench for contributing to the
[NSF NCAR HPC user documentation](https://ncar-hpc-docs.readthedocs.io/)
([NCAR/HPC-Docs](https://github.com/NCAR/HPC-Docs)) by hand or with a coding
agent such as Claude Code. The docs stay in their own repository. This repo
holds the tooling around them: a managed clone with one worktree per pull
request, local build and preview, checks that run before a PR is opened,
companion slide decks, and agent guidance (`CLAUDE.md`, `.claude/`).

## Quick start

```bash
git clone https://github.com/benkirk/hpc-docs-workbench.git
cd hpc-docs-workbench
make bootstrap        # clone NCAR/HPC-Docs into hpc-docs/, pin the deck framework into vendor/
make conda-env        # ./conda-env: upstream's conda.yaml plus lychee, codespell, shellcheck

make new B=my-topic   # worktrees/my-topic, a new branch off origin/main
$EDITOR worktrees/my-topic/docs/...
make check B=my-topic # strict build, nav, spelling, new broken links
make serve B=my-topic # live preview at the printed localhost URL
```

Then push the branch to NCAR/HPC-Docs and open a PR. Read the Docs builds a
preview of every PR at
`https://ncar-hpc-docs--<PR>.org.readthedocs.build/en/<PR>/`, and
`make preview PR=<n> WAIT=1` waits for it. `make help` lists every target.
Other people's forks: `FORK_URL=... make bootstrap`. To skip the fork remote:
`FORK_URL= make bootstrap`.

## What `make check` runs

| Check | Why |
|---|---|
| `mkdocs build --strict` | what upstream CI and Read the Docs run |
| `theme.yml` symlink | upstream's `verify_default_theme` check |
| new pages are in the nav | upstream ignores omitted files, so strict mode misses this |
| American spelling on changed lines | [`scripts/prose_check.py`](scripts/prose_check.py) plus codespell's `en-GB_to_en-US`; proper nouns go in `etc/prose-allow.txt` |
| codespell on changed files | upstream's dictionary and ignore list |
| whitespace, final newline | upstream's pre-commit fixers |
| internal links the branch newly breaks | lychee on the built site, compared with a cached build of `origin/main` |

## Companion decks

Docs pages sometimes carry a slide deck. Decks are Quarto files under
`decks/`, built with
[quarto-livery-decks](https://github.com/benkirk/quarto-livery-decks) in its
container image (so only Docker is needed). The image tag in `decks/decks.mk`
is the one pin.

```bash
make deck-new D=globus-intro
make deck D=globus-intro FMT="html pptx"
make deck-embed D=globus-intro B=my-topic P=getting-started/tutorials-and-calendar/globus.md
```

`deck-embed` copies the self-contained HTML deck next to the page and prints
an iframe snippet. For Google Slides, upload the pptx, save its file ID in
`decks/<deck>/gslides.id`, and run with `MODE=gslides` to get the house-style
embed.

## Layout

```
CLAUDE.md, .claude/   agent guide, path-scoped rules, skills (doc-pr, deck-polish), spelling hook
scripts/              everything the Makefile runs
decks/                companion deck sources
notes/                working notes (Zensical readiness)
hpc-docs/ worktrees/ vendor/ build/ conda-env/   managed, gitignored
```

## Nightly canary

[`.github/workflows/canary.yml`](.github/workflows/canary.yml) builds
upstream main strictly with the unpinned dependencies, as Read the Docs would.
This catches breakage while Material for MkDocs is in maintenance mode (end of
life 2027-05-05). It also tries an advisory [Zensical](https://zensical.org)
build (see [`notes/zensical-readiness.md`](notes/zensical-readiness.md)),
lints the workbench, and builds the decks.


## License

The workbench tooling (scripts, Makefile, CI, agent guidance) is under the
[MIT License](LICENSE). Deck sources under `decks/` are under
[CC BY-SA 4.0](decks/LICENSE.txt), the same license as the NCAR HPC
documentation they are embedded in.
