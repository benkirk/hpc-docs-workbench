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
make check B=my-topic # strict build, nav, anchors, house style, new broken links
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
| house style on what the branch adds | [`scripts/prose_check.py`](scripts/prose_check.py) plus codespell's `en-GB_to_en-US`; proper nouns go in `etc/prose-allow.txt` |
| codespell on changed files | upstream's dictionary and ignore list |
| whitespace, final newline | upstream's pre-commit fixers |
| internal links the branch newly breaks | lychee on the built site, compared with a cached build of `origin/main` |
| anchors the branch newly breaks | `scripts/sweep.py`, compared with the base commit (mkdocs ignores these upstream) |
| consistency leads (advisory) | the other sweep detectors, on changed lines |

## Consistency: review, audit, propagate

Many problems in the docs are not mechanical. A PR updates a limit on one
page while three others still state the old value. A heading is renamed and
the links to it break. Copied pages drift apart. `scripts/sweep.py` finds
leads for these (broken anchors, removed text still referenced elsewhere,
unlinked new pages, facts that disagree with `etc/facts.toml`, past dates,
module versions missing from the generated lists, retired systems, copied
pages). An agent reads each lead in context.

```bash
make review PR=412        # brief for reviewing a PR: worktree, collisions with recent PRs, sweep
make audit AREA=pbs       # whole-tree or per-section report -> build/audit/report.md
make sweep B=my-topic     # leads for what a branch changes
```

The agent skills build on it. `doc-review` reviews a PR and posts suggested
changes. `docs-audit` sweeps and files PRs for clear fixes and issues for
questions only an expert can settle. `propagate` carries one changed fact to
every page that states it. Findings are tracked in
[`notes/audit-ledger.md`](notes/audit-ledger.md).

## House style and de-slop

`.claude/rules/docs-style.md` is the style guide: the voice the docs
already mostly have, measured across all pages, plus the tells of generated
prose. `scripts/prose_check.py` enforces the mechanical part
(`etc/style-rules.toml`) on what each change introduces. Claude's edits get
it as a hook, and branches get it in `make check`. `make style AREA=pbs`
counts hits for a section. The `de-slop` skill rewrites a page or a diff
into the house voice. `scripts/invariants.py` checks that the rewrite kept
every command, number, link and anchor.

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
CLAUDE.md, .claude/   agent guide, path-scoped rules, skills, house-style hook
scripts/              everything the Makefile runs
decks/                companion deck sources
notes/                audit ledger, Zensical readiness
etc/                  fact registry, retired patterns, proper-noun allowlist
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
