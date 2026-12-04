---
name: docs-audit
description: >-
  A sweep of the NCAR HPC docs for drift that no single PR shows: facts stated
  differently on different pages, past deadlines, retired systems in live
  instructions, module versions the systems no longer have, broken anchors,
  unreachable pages, and copied pages that have diverged. Load to audit the
  merges since the last sweep (window), one section (area), or everything
  (full). Produces a ranked report Ben picks from, then one PR per clear-fix
  topic and GitHub issues for questions only an expert can settle, recorded in
  the ledger.
---

# Audit the docs

The output is a **ranked report first**. Ben picks. Clear fixes become PRs,
and questions needing an authority become issues on NCAR/HPC-Docs. Every
finding and its disposition goes in `notes/audit-ledger.md`. "Nothing worth
doing" is a complete report.

## 1. Pick the mode

Start from fresh upstream: `make sync`.

- **Window:** read everything merged since the ledger's newest end commit.
  `git -C hpc-docs log --oneline <end>..origin/main` lists the commits, and
  `gh pr list --repo NCAR/HPC-Docs --state merged --search "merged:>=<date>"`
  the PRs. Run each PR through doc-review steps 1–3 (`make review PR=<n>`),
  report-only. Missed connections show up after merge.
- **Area:** one section, `make audit AREA=<dir under docs/>` (for example
  `pbs`, `compute-systems/casper`, `storage-systems`, `allocations`), plus the
  judgment passes below for that area.
- **Full:** `make audit`, then the judgment passes across the tree. This is
  the most expensive mode; run it after big upstream changes or before a
  migration.

Start the ledger's open items before new ones: an open finding from the last
sweep may already be fixed (mark it) or still waiting.

## 2. Read the detector report

`build/audit/report.md` lists the leads by detector. How much to trust each:

| Detector | Signal | Reading it |
|---|---|---|
| `anchors` | high | a link to a heading that doesn't exist. Find the heading's current slug, or where the content moved. |
| `dates` | high | an `extra:` deadline in the past means the macro needs the next date, and only Ben or the allocations team knows it. A past date in future tense needs rewording. |
| `facts` | high | pages disagree on a registered fact. Unconfirmed means ask: it is an *issue*, not a guess. Confirmed means the page is wrong: a *PR*. |
| `retired` | high | a dead path or host in a live instruction. The fix is the current path (`/glade/derecho/scratch/$USER`, `derecho.hpc.ucar.edu`). Sample output from a retired system needs fresh output, which Ben may need to generate. |
| `modules` | medium | `make hpc-snapshot` before the audit: a lead that names a live snapshot means the version is not on the machine now, which is a fix. Without a snapshot it is checked against the generated list. When that list is stale (the detector reports its age), regenerate it in its own PR with `make modules-list B=<branch>`. A miss against the list alone can mean the prose is newer than the list. |
| `inbound` | medium | an unreachable page: link it from where readers look, or retire it with a redirect. |
| `copies` | lead | pages sharing many lines. Diff them (`git diff --no-index a b`) for drift. Consider proposing one source with `--8<--` snippets. |

## 3. Judgment passes

These need reading, not grepping. The pilot found most real conflicts here.

- **Hardware inventory.** Node counts, GPUs, memory (physical vs usable),
  and CPU models, per system: compare the system's index page, its
  node-types page, `pbs/charging.md` and `pbs/checking-memory-use`.
- **Charging and queues.** Queue names, limits, charge factors and the
  formula, across `pbs/charging.md`, `pbs/preemption.md`, the use-policies
  copies and `getting-started/managing-your-allocation.md`.
- **Storage and retention.** Quotas, purge rules, and what happens at
  project or account end, across `storage-systems/glade/*`,
  `getting-started/data-retention-policies.md` and the migration page.
- **Time.** "Currently", "latest" and "will be replaced" next to version
  numbers. Phrase searches are noisy, so check only sentences that carry a
  version or a date.

When a pass finds a fact stated on three or more pages, add it to
`etc/facts.toml` (`status = "unconfirmed"`) so the detector watches it.

## 4. Report

1. **In plain terms:** what was swept (mode, end commit), how many findings,
   and the three that matter most to a user.
2. **Clear fixes**, grouped into PR-sized topics (one topic is one PR, for
   example "dead Cheyenne paths in data-transfer pages"). Each has
   `file:line` evidence and the fix.
3. **Questions for an authority:** each conflict with the statements on
   every side, and who likely knows the answer (CISL consulting, the
   allocations team, the CIRRUS team).
4. **Structural:** copies to consolidate, pages to retire.

Then ask one multi-select question (AskUserQuestion) listing the PR topics
and the issues. Nothing is filed until Ben picks.

## 5. Deliver

- **PRs:** one per picked topic, each through the doc-pr skill (worktree,
  check, look, Ben's go-ahead, PR). The PR body links the ledger finding IDs.
- **Issues:** confirm the batch with Ben, then for each one:

  ```bash
  gh issue create --repo NCAR/HPC-Docs --title "Docs disagree: <fact>" --body-file issue.md
  ```

  The body gives the question in one sentence, every statement as a
  `file:line` link to `blob/<commit>/<path>#L<line>`, what a reader gets
  wrong today, and "found by an automated consistency audit" with the
  session's attribution footer. Labels are applied only if the repo already
  uses them (`gh label list`). Don't invent labels.
- **Ledger:** add a dated entry with the end commit, a metrics row (detector
  counts from the report), each finding with its disposition (PR or issue
  link, deferred with the reason, dropped with the reason), and mark earlier
  open items that this sweep found fixed.

## Boundaries

- An unconfirmed fact is never "fixed" by picking the majority value. It
  becomes an issue, or Ben confirms the value and `propagate` applies it.
- One topic per PR, and no drive-by edits outside the topic.
- No issue, PR or comment goes out without Ben's go-ahead for that batch.
