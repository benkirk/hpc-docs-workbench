# Docs audit ledger

The record of `docs-audit` sweeps over NCAR/HPC-Docs. Each entry gives the
upstream commit swept to, the findings, and what became of each one. A
finding is either a PR (clear fix), an issue (needs an authority to settle
the true value), deferred, or dropped (a false lead, with the reason). The
next window sweep starts from the newest entry's end commit.

Dispositions: `PR #n`, `issue #n`, `deferred: <why>`, `dropped: <why>`, or
`open` (reported, not yet picked).

## Metrics

| Date | End commit | Mode | anchors | inbound | facts | dates | modules | retired | copies |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-04 | fc5859b | full (pilot) | 3 | 6 | 5 | 2 | 7 | 17 | 11 |

## 2026-12-04: pilots (end commit fc5859b)

Two read-only pilots: a missed-connections review of PRs #395–#412, and a
whole-tree audit. They motivated `scripts/sweep.py` and the
doc-review / docs-audit / propagate skills.

### Clear fixes (PR candidates)

| # | Finding | Where | Disposition |
|---|---|---|---|
| A1 | 3 links to `conda.md#the-ncar-python-library`, broken by #395 (the heading moved to `npl.md`) | `derecho/index.md:92`, `casper/index.md:102`, `jupyterhub/index.md:84` | branch `fix-npl-anchors` (local, awaiting go-ahead) |
| A2 | Same-page anchor `#using-github-actions-mpijob`; the heading reads "Using GitHub Actions with MPIJob" (#399) | `cirrus/guides/13-mpi/mpi.md:15` | fixed upstream in 1b1d8f4 |
| A3 | NPL "includes Python 3.10" and the `npl-2022b` example, carried over in #395; current NPL is 2025b with Python 3.12 | `conda.md:17`, `npl.md:14,22` | open |
| A4 | LLM endpoint given as `qwen.k8s.ucar.edu` and `llm.k8s.ucar.edu` on one page (#399) | `cirrus/guides/14-llm/llm.md:46,106` vs `:75,114,126,141` | open: confirm which is current |
| A5 | S3 credentials comment still describes asking the CIRRUS team (#399 made keys self-service) | `cirrus/guides/11-storage/s3.md:83` | open |
| A6 | Classroom syllabus requirement stated twice: #410 and #411 edited the same paragraph two minutes apart | `allocations/university-allocations/index.md:242,246-248` | open |
| A7 | Both allocation-deadline macros are past (CHAP 2026-09-18, NSC 2026-10-09) and render "The next deadline will be…" on 5 pages | `mkdocs.yml` `extra:` | open: needs the next dates |
| A8 | Dead paths and hosts in live instructions: `/glade/scratch/`, `cheyenne.ucar.edu`, Cheyenne `qstat` sample output | `casper/index.md:139`, `data-transfer/scp-and-sftp.md`, `glade/using-access-control-lists.md:152`, `pbs/index.md:222-225`, `pbs/checking-memory-use/index.md:276` | open |
| A9 | Module versions absent from the generated lists: `cce/14.0.3`, `nvhpc/22.5` `cuda/11.4` `openmpi/4.1.4`, and the lists are 19 months old | `compiling-code-on-derecho/index.md:360`, `casper-job-script-examples-content.md:301`, `*-modules-list.md` | open: regenerate the lists first |
| A10 | `docs/contributing.md` duplicates `docs/contributing/index.md` and blocks a Zensical build | `docs/contributing.md` | open |
| A11 | 6 pages that no page links to and the nav omits | see `make audit`, inbound | open: link or retire each |
| A13 | "See also Logging In … which discusses compression": the Getting started "Logging in" section has nothing on compression (`ssh -C`) | `getting-started/connecting-to-systems.md:20` | open |
| A14 | "if your Casper username is the same" under a Derecho/Casper tabbed example; applies to both systems | `getting-started/index.md:59` | open |
| A12 | New CIRRUS pages (S3, FaaS GitOps, MPI, LLM) are not linked from the CIRRUS intro's guide list | `cirrus/guides/01-intro/index.md` | open |

### Needs an authority (issue candidates)

| # | Question | Statements | Disposition |
|---|---|---|---|
| Q1 | Preempt queue charge factor: 0.2 or 0? | 0.2: `pbs/charging.md:77`, `pbs/preemption.md:87`; 0: `getting-started/system-usage-policies.md:117` | open |
| Q2 | Preemption grace period after SIGTERM: 10 or 5 minutes? | 10: `pbs/preemption.md:33,39,97`; five: `derecho/derecho-use-policies.md:153`, `getting-started/system-usage-policies.md:158` | open |
| Q3 | Derecho scratch file-count quota: 10M or 12M? | 10M: `glade/index.md:57,61`; 12 Million: `derecho/moving-from-cheyenne.md:25` | open |
| Q4 | Is a preempted job requeued (`#PBS -r y`) or deleted? | `pbs/preemption.md:63-65` vs the `launch_cf` text from #408 | open |
| Q5 | Jobs using both CPUs and GPUs: one allocation type, or both charged? | `pbs/charging.md:82` vs `getting-started/managing-your-allocation.md:77` | open |
| Q6 | Casper node and memory inventory (GPU and large-memory node counts, usable memory per node type) | `pbs/checking-memory-use/index.md:40-75` vs `casper/index.md`, `casper/casper-node-types.md:58,60` | open |
| Q7 | Work-space retention after account closure | `glade/index.md:170-175` vs `getting-started/data-retention-policies.md:35-42` | open |

### Style (de-slop)

| # | Page | Disposition |
|---|---|---|
| S1 | `getting-started/index.md`: marketing tone, em dashes, cheerleading, unnumbered procedure (worst page in the voice survey) | branch `style-getting-started` (local, awaiting go-ahead) |

### Structural

- Three copies of the use-policies page have drifted: `getting-started/system-usage-policies.md`, `derecho/derecho-use-policies.md`, `casper/casper-use-policies.md` (which also mentions a develop queue Casper does not have). Consider one source plus snippets. Disposition: open.
