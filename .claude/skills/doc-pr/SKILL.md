---
name: doc-pr
description: >-
  Taking a request for new or changed NCAR HPC documentation all the way to an
  open pull request on NCAR/HPC-Docs: worktree, writing in the house style, nav
  entry, `make check`, a look at the rendered page, Ben's go-ahead, push, PR
  with the Read the Docs preview link. Also covers a companion slide deck.
  Load before starting any docs change (`/doc-pr <what to write>`), so the
  page lands reviewable, previewable and in one topic-sized PR.
---

# Docs change to pull request

The workbench's `CLAUDE.md` has the layout and guardrails, and
`.claude/rules/docs-content.md` has the writing conventions (it loads when you
open a docs page). This skill is the order of operations.

## 1. Pin down the change

- Restate the request as one topic and one PR. If it is really two (a new page
  plus an unrelated fix you spotted), plan two branches and say so.
- Find where it belongs. `git -C hpc-docs grep -n -i "<term>" -- docs mkdocs.yml`
  finds existing coverage. Read the neighboring pages and the `nav:` section
  around the target to match their structure and tone.
- If facts are needed that the tree does not have (queue limits, module
  versions, dates, URLs), ask Ben. Don't invent them. Mark any you could not
  confirm in the PR body.

## 2. Branch

```bash
make sync
make new B=<short-kebab-topic>
```

All edits happen in `worktrees/<branch>/`. Never edit `hpc-docs/`.

## 3. Write

- A new page needs a `nav:` entry in `mkdocs.yml` next to its siblings.
  Moving a page needs a `redirects:` entry.
- Reuse what exists: snippets for shared job-script examples, existing
  admonition types, the `media/` directory for images.
- Keep the diff to the change. Don't reflow or restyle untouched text.
- Write in the house style (`.claude/rules/docs-style.md`). The prose hook
  blocks British spelling, slop words and em dashes after each edit, and
  passes style warnings back. Fix them right away.

## 4. Companion deck (only when asked for slides)

```bash
make deck-new D=<deck>                     # or edit decks/<deck>/<deck>.qmd
make deck D=<deck>                         # self-contained HTML in the livery container
make deck-qa D=<deck>                      # then load the deck-polish skill for its report
make deck-embed D=<deck> B=<branch> P=<section/page.md>
```

Paste the printed snippet where the page wants the slides. For Google Slides
instead, run `make deck D=<deck> FMT=pptx` and **stop**. Give Ben the pptx path
and this checklist: upload it to Drive, choose open with Google Slides (which
converts it), share as anyone with the link can view, and paste the file ID
into `decks/<deck>/gslides.id`. Once the ID exists, run
`MODE=gslides make deck-embed D=<deck> B=<branch> P=<page.md>`.

The deck sources are committed to the workbench, not to HPC-Docs. Commit them
here in a separate commit.

## 5. Check and look

```bash
make check B=<branch>                      # must pass
make shot B=<branch> P=<section/page/>     # then Read the PNG
```

Read the screenshot. Check that admonitions render (not as literal `!!!`),
tabs switch, tables fit, images load and embeds show. Fix and repeat. A
check failure on something the branch did not touch is upstream's. Note it
for Ben and don't fix it in this PR.

If the change adds or edits a job script, a command or sample output, try
it on the machine (`.claude/rules/hpc.md`; `make hpc-check` first). Run a job
script with `make job H=<host> B=<branch> P=<page.md> N=<k>` in the
background: one node and up to 30 minutes need no OK. Check a module or
command with `scripts/hpc.sh run <host> '<cmd>'`. Say in the PR body what you
ran and on which system, without user names or paths from the output.

Then read your new prose against the style guide's slop list (the de-slop
skill, scoped to your branch: `make style B=<branch>`). Generated drafts
reliably carry benefit tails, restating intros and summaries, and bold
carpets that the hook can't see.

Then review your own change the way a reviewer would: doc-review step 3
(the ripple sweep) and step 4 (your PR body's claims) against this branch.
`make check` prints the consistency leads. For every fact you changed,
search the whole tree for the old value as well. Fix what belongs to this
topic. Anything outside the topic goes in the PR body under "Related, not
changed here", or into the ledger.

## 6. Ben's review

Show Ben: a summary of the change, the files touched, the `make check`
result, and either the screenshot or `make serve B=<branch>` (give the
URL). **Wait for his go-ahead before anything leaves the machine.**

## 7. Commit, push, open the PR

```bash
git -C worktrees/<branch> add -A
git -C worktrees/<branch> commit -m "<imperative summary>"   # plus the attribution trailer the session specifies
git -C worktrees/<branch> push -u origin <branch>
gh pr create --repo NCAR/HPC-Docs --head <branch> --base main --title "..." --body-file <file>
```

The PR body has:
- **What and why**, in two to four sentences.
- **Pages:** each new or changed page, as a link into the preview:
  `https://ncar-hpc-docs--<PR>.org.readthedocs.build/en/<PR>/<page/path>/`.
  Since the PR number only exists after creation, create the PR first, then
  `gh pr edit <PR> --body-file <file>` to add the links.
- **Checks:** what `make check` ran and its result.
- **Open questions:** facts not confirmed and anything for reviewers to decide.

## 8. Preview and hand-off

```bash
make preview PR=<n> WAIT=1
```

When the build finishes, give Ben the preview URL and the PR URL. Don't
merge, and don't request reviewers unless Ben names them. After the merge,
`make rm B=<branch>`.
