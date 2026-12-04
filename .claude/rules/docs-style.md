---
paths:
  - "hpc-docs/docs/**"
  - "worktrees/*/docs/**"
---

# House style for NCAR HPC-Docs

Loaded with docs pages. This codifies the voice the docs already mostly
have. A survey of all 152 pages (2026-12-04) measured each convention, and
the counts are in `etc/style-rules.toml`. `scripts/prose_check.py` enforces
what a regex can see: on every edit (the hook) and in `make check`, but
only on text a change introduces. The rest is judgment, described here.
When a page's established voice differs, keep your edit consistent with the
page and mention the drift to Ben. Don't restyle text you aren't changing.

## The reader

Someone with a job to run, on a deadline, who arrived from a search. They
want the command, the limit, or the reason their job failed. Every
sentence should help them do or decide something.

## Voice

- **Second person and imperatives.** "Run `qsub job.pbs`." "You can check
  usage with `gladequota`." ("you" outnumbers "we" 4 to 1.) "We" is fine for
  CISL's own recommendations ("We recommend …"). Tutorial "we" ("Now we will
  build …") and `Let's` are not the house voice.
- **Plain and specific.** Name the system (Derecho, Casper), the queue, the
  path and the number. Say what happens, not that something is
  "important" or "essential".
- **Present tense**, and no promises about the future unless there is a
  date.
- `please` is house usage in requests to users ("Please contact …"). Keep
  it, but don't sprinkle it.

## Page shape

- **Open with one plain sentence** on what the system, service or task is
  (92 of 152 pages do): "Casper is a heterogeneous cluster for …". Not
  "This page describes …", not an "About this page" box.
- **Then the content, in the order the reader needs it:** what it is, how to
  get access, how to use it, limits, troubleshooting.
- **End when the content ends.** No summary, conclusion, "Key points", or
  "Next steps" that repeats the page.
- **Procedures are numbered lists**, one action per step. Unordered facts
  are bullets. A table is for comparing items on the same attributes.
- **Admonitions** use the types in use: `note`, `tip`, `info`, `warning`,
  `danger`, `example` (lowercase). Danger titles may end in "!" (house
  habit). Never a bold "Note:" paragraph.

## Headings

- **Sentence case** ("Checking memory use", "Submitting jobs with PBS").
  Proper nouns keep their capitals; `etc/style-terms.txt` lists the common
  ones. The CIRRUS guides use Title Case throughout. When editing there,
  match the page and flag it rather than converting.
- Plain text: no bold, no trailing colon or "!", no "Step 1: Understanding
  …" framing, rarely a question.
- Prefer gerund or noun phrases for task sections ("Transferring files",
  "Job arrays").
- Renaming a heading changes its anchor. Check `make check`'s anchors step,
  and search for `#old-slug`.

## Formatting

- **Code format** for commands, paths, hostnames, queue names, module
  names, environment variables and file names: `qsub`, `/glade/u/home/$USER`,
  `derecho.hpc.ucar.edu`, `main`, `ncarenv/24.12`, `$TMPDIR`.
- **Bold** marks UI labels ("Click **Submit**") and a term at the point it is
  defined. Not emphasis, not every bullet's lead-in.
- **The Oxford comma** (about 20 to 1 in the tree).
- **No em dashes.** Use a comma, colon, parentheses, or a new sentence.
  Spaced hyphens and en dashes as dashes are also out.
- "For example" and "e.g." are both established. "i.e." is rare; prefer
  "that is".
- No emoji, except a ✅/❌ comparison table. No exclamation marks in prose.

## Terms

One form each, the one the tree mostly uses:

| Use | Not |
|---|---|
| NSF NCAR (first mention on a page), then NCAR or NSF NCAR | (both are in use; don't churn existing text) |
| Derecho, Casper, GLADE, PBS, Duo, JupyterHub, Open OnDemand | derecho (in prose), Glade, PBS Pro, DUO, Jupyterhub |
| Conda (the product), `conda` (the command) | |
| login node, compute node, job script, batch job | login-node (as a noun), jobscript |
| core-hours, GPU-hours | core hours, GPU hours |
| email, log in to (verb), login (noun or adjective) | e-mail, "login to Derecho" |

## Slop: what generated prose looks like

The hook blocks the word-level tells (`etc/style-rules.toml`, level
`error`): inflated words, filler frames, summary headings and em dashes. A
regex can't see the structural tells, so read for them:

- **Restating.** An intro that previews the headings, a closing summary,
  "as mentioned above", "In this section, you will learn …".
- **Benefit tails.** "… This ensures your jobs run efficiently." "… making
  it easy to manage your data." Cut the tail and keep the instruction.
- **Inflated verbs and hedges.** "allows you to", "provides the ability
  to", "can help ensure", "is designed to". Say what it does.
- **Triplets for rhythm.** "fast, reliable, and scalable", when the facts
  support one adjective or none.
- **Label-colon bullet walls.** "**Feature**: does a thing" for every bullet,
  where a sentence, a table, or a definition list says it better.
- **Bold carpet.** Bold on a phrase in every sentence.
- **Signposting.** "Here's how:", "Below you'll find", "The following
  steps will guide you through".
- **Horizontal rules** (`---`) between sections, and headings for
  one-sentence sections.
- **Cheerleading.** "Congratulations!", "You're all set!", "Happy
  computing!"

A useful test: would CISL consulting write this sentence in a reply to a
user's ticket? If not, rewrite it or cut it. The `de-slop` skill applies
this to a page or a diff, and `scripts/invariants.py` proves the rewrite
kept every fact.
