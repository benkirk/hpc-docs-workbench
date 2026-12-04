---
name: de-slop
description: >-
  Rewriting NCAR HPC docs prose into the house voice without changing a single
  fact: inflated words, filler frames, restating intros and summaries, benefit
  tails, bold carpets, Title Case headings, em dashes. Load to tidy one page or
  section (`/de-slop docs/pbs/preemption.md`), your own branch before review,
  or the lines a teammate's PR adds, so the result reads like the rest of the
  docs and `scripts/invariants.py` proves every command, number, link and
  anchor survived.
---

# De-slop a page or a diff

The style guide is `.claude/rules/docs-style.md`. It loads with any docs
page, so read it first if it isn't in context. This skill is the procedure.
The goal is the house voice: plain, second person, specific. It is not the
shortest possible text, and it is not your own taste. A page that already
reads well gets a report saying so and no edits.

## 1. Pick the scope

- **A page or section (cleanup PR):** one topic is one PR. A page, or a
  few small pages of one section. Branch `style-<section-or-page>`:
  `make sync && make new B=style-<x>`. Get the page's numbers first:
  `python3 scripts/prose_check.py hpc-docs/docs/<page>.md`, or for a section
  `make style AREA=<dir>`, to choose which pages are worth it.
- **Your own branch (doc-pr step 5):** only what the branch adds.
  `make style B=<branch>`.
- **A teammate's PR (doc-review):** only lines the PR adds, delivered as
  suggestions, at most about five, and never the reason a PR looks
  unready. Style findings rank below every factual finding.

## 2. Read the whole page before touching it

Learn its job, its reader, its established voice, and where its headings
are linked from (`git -C hpc-docs grep -n '<page>.md#' -- docs`). Then
list what to change in three groups:

1. **Flagged by the linter:** the `prose_check` hits on the scope. Errors
   must go. Warnings go unless there's a reason.
2. **Structural tells** from the style guide's slop list: restating intros
   and summaries, benefit tails, inflated verbs, triplets, label-colon
   walls, bold carpet, signposting, rules between sections, cheerleading.
3. **Shape:** a missing plain opening sentence, a procedure written as
   prose that should be numbered steps, one-sentence sections that should
   merge into their neighbor.

## 3. Rewrite

- **Facts are frozen:** commands, code blocks, numbers and units, paths,
  hostnames, links, macro calls, admonition kinds and snippet includes.
  If a sentence is wrong as well as sloppy, don't fix the fact here. Note
  it for `docs-audit`/`propagate`, or make it a separate commit Ben can see.
- **Edit sentences in place.** Keep the line breaks of lines you don't
  change, so the diff shows only rewrites. Don't reflow paragraphs.
- **Keep headings unless they're slop.** Changing case keeps the anchor
  (slugs are lowercase). Changing words, or deleting a "Key points"
  section, changes it: fix the inbound links in the same commit, or keep the
  old id with `{#old-slug}`.
- **Match the page.** In the CIRRUS guides, keep Title Case headings
  unless the PR is about converting the whole subtree.
- **Shorter is usual but not the goal.** Cutting a benefit tail is good.
  Cutting the one sentence that explains why a limit exists is not.

## 4. Verify

```bash
python3 scripts/invariants.py --repo worktrees/<branch>       # must say "facts unchanged", or list only intended changes
python3 scripts/prose_check.py worktrees/<branch>/docs/<page>.md  # whole page, after
make check B=<branch>
make shot B=<branch> P=<page/path/>                           # read the PNG: lists, admonitions, tables intact
```

`invariants.py` compares every changed page with its base. It lists code
spans and blocks, link targets, numbers with their unit word, heading
anchors, macros, and admonition, tab and snippet blocks that were LOST or
gained. Any LOST item must be deliberate and explained in the PR (for
example, a removed "Key points" anchor whose inbound links were fixed).

## 5. Report

- **In plain terms:** what the page is, what read badly, and what changed,
  in three sentences.
- **Numbers:** `prose_check` hits before and after, by rule, and the line
  count before and after.
- **Two or three before → after pairs** that show the kind of change.
- **Left alone, and why:** the voice of the page, a proper noun, or a fact
  that looks wrong (sent to the ledger).
- **The invariants result.**

For a cleanup PR, continue with doc-pr steps 6–8: Ben's go-ahead, then PR.
The PR body says "prose only, facts unchanged", with the invariants output.

## Boundaries

- Never change meaning to improve rhythm. If you can't tell whether a
  rewrite keeps the meaning, keep the original.
- Never mass-convert a section's voice (say, all CIRRUS headings) without
  Ben asking for exactly that.
- No drive-by style edits in a PR about something else, and no style
  suggestions on lines a teammate's PR didn't touch.
