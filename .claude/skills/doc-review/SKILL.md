---
name: doc-review
description: >-
  Reviewing an NCAR/HPC-Docs pull request, Ben's or a teammate's, for what it
  breaks or leaves stale elsewhere: removed or renamed headings, facts the rest
  of the tree still states the old way, new pages nothing links to, a page
  contradicting itself, a parallel PR editing the same paragraph, and the PR
  body's own claims. Load when Ben gives a PR number (`/doc-review 412`) to
  produce a plain report he can pick from, then suggested changes (teammate)
  or commits (Ben's PR), so a merged PR does not leave the docs inconsistent.
---

# Review a docs pull request

The output is a verdict Ben can act on, plain terms first. "Nothing to
change" is a complete answer. Being thorough means every changed fact was
followed through the whole tree. Not being pedantic means a finding is
something a reader would get wrong, never a style note on lines the PR
didn't touch.

The pilot that shaped this skill (`notes/audit-ledger.md`, 2026-12-04)
found that 4 of the 7 recent substantive PRs left something inconsistent.
Large PRs that move or add content are where most problems hide.

## 1. Brief

```bash
make review PR=<n>      # scripts/pr_brief.sh
```

This fetches the PR (fork PRs too) into `worktrees/review-<n>`. It records
the base the PR is judged against: the merge base, or main just before the
merge for a merged PR. It prints the body, the files, the Read the Docs
preview URL, and **other PRs merged in the previous 14 days that touched the
same files**. It ends with the sweep of what the PR changes: `[anchors]`,
`[removed]`, `[inbound]`, `[facts]`, `[dates]`, `[modules]`, `[retired]` and
`[copies]` leads. Every lead gets read in context before it becomes a finding.

For an open PR, also run `make check B=review-<n>`. Upstream CI runs only the
strict build and codespell.

## 2. Read the diff by kind

```bash
git -C worktrees/review-<n> diff $(cat build/review-<n>/base) -- mkdocs.yml   # nav, redirects, extra:
git -C worktrees/review-<n> diff $(cat build/review-<n>/base) --stat -- docs
```

Read the nav and config first, then new pages whole, then edits. Write down
every **fact the PR changes or asserts**: limits, counts, versions, module
names, hostnames and endpoints, `/glade` paths, queue names, commands and
flags, dates, and process statements ("how you get X", "what happens when
Y"). Also note every heading it renames or removes.

## 3. Ripple sweep

For each fact, search the **whole** tree for both the old and the new value:
`git -C worktrees/review-<n> grep -n -i -w '<token>' -- docs mkdocs.yml`. The
pilot showed which searches pay off:

- **Distinctive tokens work.** Hostnames, version strings
  (`python 3.1`, `npl-20`), module names, `/glade/` paths, heading slugs,
  queue names like `gpudev`. Bare numbers ("6 hours", "235 GB") and common
  words ("develop", "email") are noise. Pair a number with its unit and
  subject, and scope the search to the sections that discuss the subject.
- **Renamed or removed headings.** Search for `#old-slug`. The `anchors`
  detector catches the mechanical cases. Also check that redirects exist for
  moved pages.
- **Process and policy statements.** Search for the subject (credentials,
  preemption, purge) and read every page that describes the same process.
  #408's "deleted rather than requeued" contradicted `preemption.md`.
- **New pages.** Who should link to them? Look at the section intro, the
  index pages and sibling pages. Six CIRRUS pages from #399 had no inbound
  links.
- **A new page against itself.** Compare prose claims against the page's own
  listings and examples. `npl.md` said Python 3.10 above a listing showing
  3.12. `llm.md` gave two different endpoints.
- **Copies.** If a changed page has a `[copies]` partner (the use-policies
  trio, the compiling pages), the same change probably belongs there too.
- **Collisions.** If the brief lists a recent PR on the same file, read both
  versions of the paragraph together. #410 and #411 stated the same
  requirement twice.
- **Facts in the registry.** When the PR states a registered fact
  (`etc/facts.toml`), its value has to agree. If the PR settles an
  unconfirmed fact, note that for `propagate`.

- **Style, last and lightest.** `make style B=review-<n>` lists house-style
  hits on the lines the PR adds. Errors (slop words, em dashes, British
  spelling) are worth a suggestion. Of the warnings and structural tells
  (the de-slop skill), pick at most a handful that a reader would notice.
  Never comment on style in lines the PR didn't touch.

Say which of these passes found nothing as well as which found something.

## 4. The PR body's claims

Check each statement in the body ("updates all references to X", "no
behavior change") once, and record whether it held.

## 5. Report

In this order, in the terminal:

1. **In plain terms.** Four to six sentences: what the PR does, what was
   checked, and the verdict. No paths. Ben relays this.
2. **Verified sound.** One bullet per pass that held, with `file:line`.
3. **Findings**, ranked F1..Fn. Each has a tag:
   - *suggest in diff*: the fix is on a line the PR adds or changes;
   - *follow-up*: stale or contradicting text elsewhere, for a separate PR;
   - *ask an expert*: the tree disagrees with itself and the true value is
     unknown;
   - *style*: a house-style suggestion on an added line, ranked after every
     factual finding.

   Give each finding the evidence (`file:line` on both sides) and the fix
   with its size.

Then ask one multi-select question (AskUserQuestion): the recommended
findings first, and "None: nothing to post" last.

## 6. Deliver what Ben picked

**On a teammate's PR, use GitHub suggested changes and never push to their
branch.** Post one review with a suggestion on each picked *suggest in diff*
line, plus a summary body:

```bash
gh api repos/NCAR/HPC-Docs/pulls/<n>/reviews --method POST --input review.json
```

```json
{
  "event": "COMMENT",
  "body": "<summary: verdict, follow-ups found elsewhere with file:line, questions for an expert>",
  "comments": [
    {"path": "docs/x.md", "line": 42, "side": "RIGHT",
     "body": "<why>\n```suggestion\n<replacement line(s)>\n```"},
    {"path": "docs/y.md", "start_line": 10, "line": 12, "side": "RIGHT",
     "body": "<why>\n```suggestion\n<replacement for lines 10-12>\n```"}
  ]
}
```

Line numbers refer to the PR head's file, and the lines must be in the diff.
A fix outside the diff goes in the summary body as a follow-up, not as a
suggestion. End the body with the attribution footer the session specifies
for GitHub posts.

**On Ben's own PR,** make one commit per pick in `worktrees/review-<n>`.
Commit messages are imperative and carry the session's attribution trailer.
Run `make check B=review-<n>` before pushing, and push only with Ben's
go-ahead.

**Follow-ups and expert questions** go into `notes/audit-ledger.md` under a
dated "doc-review #n" heading with disposition `open`, so `docs-audit` picks
them up. If Ben wants them filed now, follow docs-audit step 5.

**Merged PRs** (reviewing after the fact): nothing is posted to the PR. The
findings go to the ledger, and the fixes become a PR (doc-pr) or issues.

## 7. Close out

`make rm B=review-<n>` once delivered. Note the review in the ledger entry:
the date, what was posted (with the review URL), and what was left and why.

## Boundaries

- Never push to someone else's branch, approve, request changes, or merge.
  Reviews are `COMMENT` only.
- A finding names concrete evidence on both sides, not a hypothetical.
- Nothing is posted to GitHub without Ben's go-ahead for that post.
