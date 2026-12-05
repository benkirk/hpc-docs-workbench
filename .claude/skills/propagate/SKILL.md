---
name: propagate
description: >-
  Carrying one changed fact through the whole NCAR HPC docs tree: a new limit,
  quota, version, hostname, endpoint or policy, a system or path retired, or
  an audit question an expert has now settled. Load when Ben says what
  changed (`/propagate the preemption grace period is 10 minutes`) to find
  every statement of it, copies and snippets included, update them in one PR,
  and record the confirmed value in the fact registry so the detectors hold it.
---

# Propagate a changed fact

One fact, every place it appears, one PR. The fact registry
(`etc/facts.toml`) remembers the confirmed value afterward, so `make check`
and `make audit` catch the next page that drifts.

## 1. Pin the fact

Restate it as **subject, value, scope and source**: "Derecho preempt queue:
SIGTERM-to-SIGKILL grace period is 10 minutes; source: <who or what Ben
cites>". If Ben gives no source, ask for one. The registry records it, and a
reviewer will want it. If the fact is ambiguous (which system? which
queue?), ask before searching. When the machine can show the value (a
queue limit in `build/hpc/<host>/latest/queues.txt` after `make
hpc-snapshot`, a module version, a path), check it there and tell Ben what
you saw. Seeing the value live does not confirm the fact: Ben still does.

## 2. Find every statement

- **Registered fact:** `python3 scripts/sweep.py --only facts` lists every
  statement its patterns match. Patterns miss rewordings, so also run the
  manual search below.
- **Manual search** (always): the subject's distinctive words plus the
  value's forms. Cover numerals and words ("5", "five"), units ("10 minutes",
  "10-minute", "ten minutes"), old and new values, and host or path variants.
  Use `git -C hpc-docs grep -n -i -E '<pattern>' -- docs mkdocs.yml`, scoped
  to the sections that discuss the subject. Bare numbers are noise.
- **Places a grep misses:**
  - snippet sources (`--8<--` targets) and `extra:` macro values;
  - the copy partners from `python3 scripts/sweep.py --only copies` (the
    use-policies trio, the Derecho and Casper compiling pages);
  - tables and HTML blocks;
  - the workbench's deck sources (`decks/*/*.qmd`);
  - pages embedding Google Slides on the subject. Flag these for Ben; their
    text can't be searched.
- **For a retirement** (system, host, path): add the pattern to
  `etc/retired.txt`, and run `python3 scripts/sweep.py --only retired`.

Classify each hit:
- **update:** states the old value as current;
- **already right;**
- **historical:** describes the past on purpose, such as the migration page,
  benchmark history or release notes. Leave it, and add the page to an
  `allow:` line in `etc/retired.txt` if it is a retirement.

Show Ben the classified list before editing anything when there are more
than about ten hits, or any "historical" judgment calls.

## 3. Edit

```bash
make sync
make new B=propagate-<short-subject>
```

Change only the statements classified as update. Match each page's
phrasing, and don't rewrite the surrounding text. If a sentence becomes
wrong rather than stale (for example, "you must ask the team" when it is
self-service now), rewrite that sentence and say so in the PR.

Then update the registry, which lives in the workbench, not in the docs. Set the
fact's `value`, set `status = "confirmed"`, and put the source in `note`.
Add the fact if it is new, with patterns that match the forms you found.
Test with `python3 scripts/sweep.py --repo worktrees/propagate-<subject> --only facts`.
It should report nothing for this fact.

## 4. Check, review, PR

Follow doc-pr steps 5–8: `make check`, look at the changed pages
(`make shot`), Ben's go-ahead, then push and open the PR. The PR body lists:

- the fact, the new value and its source;
- every changed `file:line`, plus the hits left alone as historical, with the reason;
- the Google Slides decks flagged for a manual update;
- `Closes NCAR/HPC-Docs#<n>` when this settles an audit issue.

Commit the registry change to the workbench separately, so it records what
was confirmed. Mark the ledger finding with the PR link.

## Boundaries

- Never propagate a value Ben has not confirmed. An unconfirmed conflict is
  a docs-audit issue, not a propagate.
- One fact per PR. Two related facts that always change together (a node
  count and the matching total memory) may share one.
