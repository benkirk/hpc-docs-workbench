---
paths:
  - "scripts/hpc*.sh"
  - "scripts/pbsjob.py"
  - "scripts/remote/**"
  - "build/hpc/**"
  - "build/*/jobs/**"
---

# Derecho and Casper

Loaded with the scripts that reach the machines and with what they bring back.
The setup is the one the SAMuel-watcher and HFU sessions use: plain ssh over
the OpenSSH ControlMaster sockets in Ben's `~/.ssh/config` (aliases `derecho`,
`casper`, `gust`; `ControlPersist 240h`). There is no MCP server and nothing
to install.

## 1. Sockets and 2FA

- Ben opens each master by hand with password and Duo (`ssh derecho true`).
  Each lasts about 10 days. You never answer a Duo prompt.
- Every scripted call goes through `scripts/common.sh` (`hpc_ssh`, `hpc_run`,
  `hpc_script`). These set BatchMode, an 8 s connect timeout, keepalives and
  a `timeout`, so a dead socket fails at once instead of hanging.
- `make hpc-check` first. If a master is gone, stop and ask Ben to type
  `! ssh <host> true` in the prompt, then retry once. Don't loop. If the
  port itself is unreachable, the VPN is down.
- Never script the `dec????` aliases (RemoteCommand + RequestTTY). The plain
  aliases land on a round-robin login node; `/glade` is the same on all of
  them, but `/tmp` is not.

## 2. Reading (no need to ask)

- `make hpc-snapshot [H=]` runs the readers in `scripts/remote/` and writes
  `build/hpc/<host>/<date>/`: `modules-spider.txt`, `modules-avail.txt`,
  `queues.txt`, `env.txt`. `latest` points to the newest snapshot. The
  `modules` detector in `scripts/sweep.py` checks `module load` lines against
  it before it checks the docs' generated lists.
- Other read-only look-ups are fine: `hpc.sh run <host> '<cmd>'` for `ls`,
  `cat`, `module spider x`, `/opt/pbs/bin/qstat -Q`, `pbsnodes -a`. Keep them
  light: cap output, shallow `find` only, no compiles or long runs on a login
  node.
- A new reader goes in `scripts/remote/`: it runs locally-held code remotely
  and writes nothing there. Commands run in a login shell (`bash -l -s`), so
  `module` works. A bare `ssh host 'module ...'` may not.
- Use `/opt/pbs/bin/qstat`, not plain `qstat`. Derecho's default is a cached
  wrapper: a new job shows "Unknown Job Id" for a minute or more. Leave at
  least 30 s between polls and run one poller at a time. `qstat -x` shows
  finished jobs.
- `NCAR_HOST` says derecho or casper; `$HOST` is the login node's name.
  Hosts report Mountain time.

## 3. Jobs

- `make job H=derecho|casper (F=<script> | P=<page.md> N=<k>) [B=] [Q=]` runs
  a docs job script. `python3 scripts/pbsjob.py count <page>` says how many
  `#PBS` blocks a page has. Ben's rule (2026-12-04): one node and up to 30
  minutes runs without asking. The script enforces it: more nodes or a job
  array is refused, and a longer or missing walltime is cut to 30 minutes on
  the qsub line.
- Anything bigger is `make big-job`, with Ben's OK each time. So are
  expediting, `qalter`, and `qdel` of anything you did not submit. Never
  `qrun`. Don't use the `system` queue.
- The job charges `SCSG0001` (the staged copy's `#PBS -A` is rewritten, and
  `-M` lines are dropped). It keeps the script's own `-q`; otherwise `main`
  on Derecho and `casper` on Casper. Submit from the host the job is for.
- `qsub -W block=true` returns when the job ends, with its exit status. Run
  `make job` as a background Bash command and wait for its notification
  rather than polling. Its output comes back to `build/<branch>/jobs/<run>/`.
- Docs scripts often use placeholders (`./my_executable`, `cd /glade/.../my_dir`).
  A failure from a placeholder is expected. Report what the run proves (the
  directives parse, the modules load, the launcher starts) and what it doesn't.

## 4. Writes, and what leaves the machines

- Writes go only under `$SCRATCH/hpc-docs-workbench/<branch>/<run>/`, one
  directory per run. Anything else on GLADE, any deletion there (including
  `rsync --delete`), tape recalls, and bulk reads of other groups' trees
  need Ben's OK.
- HPC-Docs is public. Snapshots and job output stay in `build/`. Don't copy
  user names, scratch paths, other users' jobs, or log contents into a page,
  commit or PR. A command's output in a page is sample output: trim it to
  what the reader needs, and use `$USER` for the user name.
