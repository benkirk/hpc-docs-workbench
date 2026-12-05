# CLAUDE.md

Guidance for agents working in this repository. Keep it accurate: update it
when the layout, commands or conventions below change.

## What this is

A workbench for contributing to the NSF NCAR HPC user documentation,
[NCAR/HPC-Docs](https://github.com/NCAR/HPC-Docs) (MkDocs with Material for
MkDocs, published at <https://ncar-hpc-docs.readthedocs.io/>). The docs are
not in this repo. They live in managed checkouts that git ignores here:

| Path | What it is |
|---|---|
| `hpc-docs/` | clone of NCAR/HPC-Docs (`origin`), plus `fork` = benkirk/NCAR-HPC-Docs. Kept at `origin/main` by `make sync`. |
| `worktrees/<branch>/` | one git worktree per PR branch, made by `make new B=<branch>` |
| `vendor/quarto-livery-decks/` | the deck framework at the pinned tag, for reference: `docs/authoring.md`, `decks/sample/sample.qmd` |
| `decks/<deck>/` | companion slide decks (tracked here) |
| `build/<branch>/` | build output, logs and screenshots of `make check` and `make shot`; `jobs/` from `make job` |
| `build/hpc/<host>/` | read-only snapshots of Derecho and Casper from `make hpc-snapshot` |

Start sessions at the workbench root so this file and `.claude/` apply to
everything under `hpc-docs/` and `worktrees/`. `make help` lists every target.

## Setup

```bash
make bootstrap    # clones, pins vendor/, installs the pre-push guard
make conda-env    # ./conda-env from hpc-docs/conda.yaml (what RTD uses) + lychee, codespell, shellcheck
```

Scripts call `conda-env/bin` directly; no activation is needed. For an
interactive shell, `source etc/config_env.sh`.

## The PR loop

1. `make sync`, then `make new B=<topic-branch>`. Branch names are short and
   kebab-case, and the branch goes to NCAR/HPC-Docs itself (`origin`), not the fork.
2. Edit in `worktrees/<branch>/docs/`. Follow `.claude/rules/docs-content.md`.
3. `make check B=<branch>` until it passes. It runs:
   - a strict build and the theme symlink check;
   - new pages in the nav;
   - anchors the branch newly breaks;
   - house style on what the branch adds (American spelling, slop words and
     frames, em dashes; other style rules advise), codespell and whitespace;
   - internal links the branch newly breaks, relative to a cached build of
     `origin/main`, which already has a few broken links.

   It also prints advisory consistency leads.
4. Look at the result: `make shot B=<branch> P=<page/path/>` and read the PNG,
   or `make serve B=<branch>` and give Ben the URL.
5. **Ask Ben before pushing or opening a PR.** Then
   `git -C worktrees/<branch> push -u origin <branch>` and `gh pr create --repo NCAR/HPC-Docs`.
6. The RTD preview builds automatically at
   `https://ncar-hpc-docs--<PR>.org.readthedocs.build/en/<PR>/`. RTD posts no
   GitHub status, so `make preview PR=<n> WAIT=1` reports when it is ready.
   Put the URL in the PR body.
7. After merge: `make rm B=<branch>`.

The `doc-pr` skill walks through all of this.

## Skills

| Skill | Use it to |
|---|---|
| `doc-pr` | take a docs change from request to open PR (with a companion deck if asked) |
| `doc-review` | review a PR (`/doc-review <n>`) for what it leaves stale or broken elsewhere |
| `docs-audit` | sweep merges since the last audit, one section, or the whole tree, and file fixes and questions |
| `propagate` | carry one changed fact to every page that states it, in one PR |
| `de-slop` | rewrite a page or a diff into the house voice, facts unchanged (`scripts/invariants.py` proves it) |
| `deck-polish` | polish a companion deck (from quarto-livery-decks) |

They share `scripts/sweep.py`, which runs the detectors `anchors`, `removed`,
`inbound`, `facts`, `dates`, `modules`, `retired` and `copies`. Its output is
leads to read, not verdicts. Run it with `make sweep [B=]`,
`make audit [AREA=]` or `make review PR=<n>`. Its data:

- `etc/facts.toml`: the fact registry. A fact stays `unconfirmed` until Ben
  confirms its value. While pages disagree on an unconfirmed fact, that is a
  question for an expert; don't pick the majority value.
- `etc/retired.txt`: retired systems and paths, plus the history pages that
  may mention them.
- `notes/audit-ledger.md`: every audit and review finding, and what became
  of it.

## Rules

| Rule | Loaded with |
|---|---|
| `docs-content.md` | docs pages and `mkdocs.yml` in `hpc-docs/` and `worktrees/` |
| `docs-style.md` | docs pages: the house style guide (voice, headings, terms, slop tells) |
| `decks.md` | `decks/**` |
| `hpc.md` | `scripts/hpc*`, `scripts/remote/**`, `build/hpc/**`: reaching Derecho and Casper |

## Derecho and Casper

The workbench reaches the machines over plain ssh, through the ControlMaster
sockets Ben opens by hand with Duo (`ssh derecho true`, `ssh casper true`;
they last about 10 days). Scripts never answer 2FA. With no live socket they
fail at once, and the fix is to ask Ben for `! ssh <host> true`. The rules
are in `.claude/rules/hpc.md`.

- `make hpc-check`: are the sockets live?
- `make hpc-snapshot [H=]`: module tree, queues and login environment into
  `build/hpc/<host>/latest/`. The `modules` detector checks `module load`
  lines against it.
- `make modules-list B=<branch>`: regenerate the docs' generated module lists
  with upstream's `utils/update_module_list.sh`.
- `make job H=derecho|casper (F=<script> | P=<page.md> N=<k>)`: run a docs
  job script under `SCSG0001` and fetch its output. It runs without asking
  for one node and up to 30 minutes, and waits for the job, so run it in the
  background. `make big-job` lifts the limit, only with Ben's OK.

Nothing seen on the machines (user names, scratch paths, log contents) goes
into a PR: HPC-Docs is public.

## Companion decks

Some pages carry a slide deck. Decks are Quarto `.qmd` files under
`decks/<deck>/`, built by quarto-livery-decks in its container image. The
image tag in `decks/decks.mk` is the one pin. There are two ways to publish:

- **HTML in the docs** (default): `make deck D=x`, then
  `make deck-embed D=x B=<branch> P=<page.md>`. This copies the self-contained
  HTML next to the page and prints the iframe snippet.
- **Google Slides** (manual for now): `make deck D=x FMT=pptx`. Ben uploads
  the pptx and puts the file ID in `decks/x/gslides.id`. Then
  `MODE=gslides make deck-embed ...` prints the house-style snippet.

## Guardrails

- ❌ **DON'T** push to `main` (a pre-push hook in `hpc-docs/.git/hooks` also refuses it),
  merge PRs, or force-push a branch someone else has pushed to.
- ❌ **DON'T** push, open a PR or comment on GitHub without Ben's go-ahead for that action.
- ❌ **DON'T** write British spelling, generated-sounding words (`robust`,
  `seamless`, `leverage`), filler frames (`Let's`, `Whether you're`), summary
  headings or em dashes. A PostToolUse hook runs `scripts/prose_check.py` on
  every Markdown or Quarto file you edit. It blocks on these errors and
  passes house-style warnings back as advice. `make check` repeats it. Both
  judge only what an edit introduces. The rules are in
  `etc/style-rules.toml`; proper nouns go in `etc/prose-allow.txt` (British
  spellings) or `etc/style-terms.txt` (capitalized words in headings).
- ❌ **DON'T** edit `hpc-docs/` directly for a PR; use a worktree. `hpc-docs/` stays on `main`.
- ✅ Keep a PR to one topic. Fix existing problems you notice in a separate PR
  (or list them for Ben) rather than folding them in.

## Looking ahead: Zensical

Material for MkDocs reaches end of life on 2027-05-05. Its successor,
[Zensical](https://zensical.org), reads `mkdocs.yml` but does not run
third-party plugins: `open-in-new-tab` and `mkdocs-jupyter` have no Zensical
equivalent. Write content that ports. Prefer plain Markdown and pymdownx
syntax, and flag to Ben any change that adds a theme override, a plugin, or
custom HTML/JS beyond iframes. The nightly canary (`.github/workflows/canary.yml`)
records an advisory `zensical build` of upstream main.

## Workbench development

- `make lint` runs shellcheck, the unit tests (`tests/`, also `make test`) and
  the prose check over this repo's own Markdown; CI runs the same. A change to
  a check script comes with a test. The fixtures in `tests/helpers.py` build a
  throwaway docs repo with an `origin/main`.
- When writing about slop in this repo's own Markdown, quote the words in
  backticks. The hook treats code spans as code, not prose.
- Scripts are bash with `set -euo pipefail` and share `scripts/common.sh`.
  Python helpers use only the standard library.
- Upstream conventions worth matching come from Ben's other repos
  (`~/codes/project_samuel/devel`, `~/Documents/quarto-livery-decks`):
  path-scoped rules, skill descriptions of the form "Load before X to Y",
  and American spelling.
