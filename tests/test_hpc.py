"""hpc.sh, hpc-job.sh and pbsjob.py against a fake ssh that runs the "remote" side locally."""
import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

from helpers import WB_ROOT
import pbsjob

HPC = str(WB_ROOT / "scripts" / "hpc.sh")
JOB = str(WB_ROOT / "scripts" / "hpc-job.sh")

# Logs every call, then plays the remote host: `-O check` answers from the socket
# state, `bash -l -s [-- args]` runs stdin with bash locally, anything else runs
# as a command. FAKE_DEAD=1 is a host with no live master.
FAKE_SSH = r"""#!/usr/bin/env bash
printf '%s\n' "$*" >> "$FAKE_LOG"
for a in "$@"; do
    if [ "$a" = "-O" ]; then [ -n "${FAKE_DEAD:-}" ] && exit 255; exit 0; fi
done
[ -n "${FAKE_DEAD:-}" ] && { echo "Permission denied (keyboard-interactive)." >&2; exit 255; }
while [ $# -gt 0 ]; do case "$1" in -o) shift 2 ;; -*) shift ;; *) break ;; esac; done
shift  # the host
cmd="$*"
case "$cmd" in
    "bash -l -s"*)
        eval "set -- ${cmd#bash -l -s}"
        [ "${1:-}" = "--" ] && shift
        exec bash -s -- "$@" ;;
esac
exec bash -c "$cmd"
"""

# qsub: log the arguments, write an output file where -o points, print a job ID.
FAKE_QSUB = r"""#!/usr/bin/env bash
printf '%s\n' "$*" >> "$FAKE_QSUB_LOG"
o=.
while [ $# -gt 1 ]; do [ "$1" = "-o" ] && o=$2; shift; done
echo "hello from the job" > "${o%/}/job.pbs.o4242"
echo "4242.desched1"
exit "${FAKE_QSUB_RC:-0}"
"""

FAKE_MODULE = r"""#!/usr/bin/env bash
case "$*" in
    "-t spider") printf 'gcc/12.2.0\ngcc/13.2.0\nnetcdf/4.9.2\n' >&2 ;;
    *) echo "   gcc/12.2.0    gcc/13.2.0 (D)" >&2 ;;
esac
"""


def page(*blocks):
    return "\n".join(f"Text.\n\n```bash\n{textwrap.dedent(b).strip()}\n```\n" for b in blocks)


class Fake(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        bin_ = self.d / "bin"
        bin_.mkdir()
        qstat = "#!/bin/sh\necho 'Queue: main'\n"
        for name, body in (("ssh", FAKE_SSH), ("qsub", FAKE_QSUB), ("module", FAKE_MODULE), ("qstat", qstat)):
            (bin_ / name).write_text(body)
            (bin_ / name).chmod(0o755)
        (self.d / "scratch").mkdir()
        self.env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}",
                        FAKE_LOG=str(self.d / "ssh.log"), FAKE_QSUB_LOG=str(self.d / "qsub.log"),
                        SCRATCH=str(self.d / "scratch"), HPC_PROBE="0",
                        HPC_JOBS_DIR=str(self.d / "jobs"), HPC_SNAPSHOT_DIR=str(self.d / "snap"))
        for k in ("BIG", "HPC_ACCOUNT", "HPC_TIMEOUT"):
            self.env.pop(k, None)

    def tearDown(self):
        self.tmp.cleanup()

    def sh(self, *args, **env):
        return subprocess.run(args, env={**self.env, **env}, capture_output=True, text=True, timeout=60)

    def log(self, name):
        p = self.d / name
        return p.read_text() if p.exists() else ""

    def job(self, text, gate="small", queue="", **env):
        f = self.d / "page.md"
        f.write_text(text)
        return self.sh(JOB, f"--gate={gate}", "derecho", "", "", str(f), "1", queue, **env)


class Access(Fake):
    def test_run_uses_batchmode_and_a_login_shell(self):
        r = self.sh(HPC, "run", "derecho", "echo hi from $SCRATCH")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), f"hi from {self.d / 'scratch'}")
        call = self.log("ssh.log")
        for opt in ("BatchMode=yes", "ConnectTimeout=8", "ServerAliveInterval=5", "derecho bash -l -s"):
            self.assertIn(opt, call)

    def test_script_passes_arguments(self):
        s = self.d / "r.sh"
        s.write_text('printf "<%s>" "$@"\n')
        r = self.sh(HPC, "script", "casper", str(s), "a b", "c")
        self.assertEqual(r.stdout, "<a b><c>", r.stderr)

    def test_interactive_alias_and_unknown_host_refused(self):
        for host in ("dec0001", "derecho.hpc.ucar.edu", ""):
            r = self.sh(HPC, "run", host, "true")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("is not one of", r.stderr)
        self.assertEqual(self.log("ssh.log"), "")

    def test_dead_master_fails_fast_with_the_hint(self):
        r = self.sh(HPC, "check", "derecho", FAKE_DEAD="1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("! ssh derecho true", r.stderr)
        r = self.sh(HPC, "run", "casper", "true", FAKE_DEAD="1")
        self.assertEqual(r.returncode, 255)
        self.assertIn("! ssh casper true", r.stderr)

    def test_check_live(self):
        r = self.sh(HPC, "check")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split("\n")[:2], ["derecho: master running", "casper: master running"])

    def test_snapshot(self):
        r = self.sh(HPC, "snapshot", "derecho")
        self.assertEqual(r.returncode, 0, r.stderr)
        latest = self.d / "snap" / "derecho" / "latest"
        self.assertEqual((latest / "modules-spider.txt").read_text().split(),
                         ["gcc/12.2.0", "gcc/13.2.0", "netcdf/4.9.2"])
        self.assertIn("gcc/13.2.0 (D)", (latest / "modules-avail.txt").read_text())
        self.assertIn(f"SCRATCH={self.d / 'scratch'}", (latest / "env.txt").read_text())
        self.assertIn("Queue: main", (latest / "queues.txt").read_text())

    def test_snapshot_refuses_an_empty_listing(self):
        (self.d / "bin" / "module").write_text("#!/bin/sh\nexit 0\n")
        r = self.sh(HPC, "snapshot", "casper")
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.d / "snap" / "casper" / "latest").exists())

    def test_modules_list_through_the_shim(self):
        docs = self.d / "docs-repo"
        (docs / "utils").mkdir(parents=True)
        (docs / "docs/compute-systems/casper").mkdir(parents=True)
        out = docs / "docs/compute-systems/casper/casper-modules-list.md"
        out.write_text("old\n")
        subprocess.run(["git", "init", "-q", str(docs)], check=True)
        (docs / "utils/update_module_list.sh").write_text(
            '#!/bin/bash\necho "# list"\nssh casper.hpc.ucar.edu "module --width=80 avail 2>&1"\n')
        many = "\n".join(f"echo '   mod{i}/1.0' >&2" for i in range(25))
        (self.d / "bin" / "module").write_text(f"#!/bin/bash\n{many}\n")
        r = self.sh(HPC, "modules-list", str(docs), "casper")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("mod24/1.0", out.read_text())
        self.assertIn("casper bash -l -s", self.log("ssh.log"))
        (self.d / "bin" / "module").write_text("#!/bin/sh\nexit 0\n")
        r = self.sh(HPC, "modules-list", str(docs), "casper")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("mod24/1.0", out.read_text())  # left as it was


SMALL = """
#!/bin/bash
#PBS -N hello
#PBS -A <project_code>
#PBS -l select=1:ncpus=1
#PBS -l walltime=00:10:00
#PBS -M you@example.org
#PBS -m abe
echo hi
"""


class Jobs(Fake):
    def test_small_job_runs_and_comes_home(self):
        r = self.job(page("echo not a job", SMALL))
        self.assertEqual(r.returncode, 0, r.stderr)
        q = self.log("qsub.log")
        for arg in ("-W block=true", "-A SCSG0001", "-m n", "-q main"):
            self.assertIn(arg, q)
        self.assertNotIn("walltime", q)
        run = next((self.d / "jobs").iterdir())
        staged = (run / "job.pbs").read_text()
        self.assertIn("#PBS -A SCSG0001\n", staged)
        self.assertNotIn("-M", staged)
        self.assertEqual((run / "job.pbs.o4242").read_text(), "hello from the job\n")
        self.assertIn("job 4242.desched1 on derecho: exit 0", r.stdout)
        staged_remote = list((self.d / "scratch" / "hpc-docs-workbench" / "main").iterdir())
        self.assertEqual(len(staged_remote), 1)

    def test_job_exit_status_passes_through_and_output_still_fetched(self):
        r = self.job(page(SMALL), FAKE_QSUB_RC="3")
        self.assertEqual(r.returncode, 3)
        run = next((self.d / "jobs").iterdir())
        self.assertTrue((run / "job.pbs.o4242").exists())

    def test_two_nodes_refused_even_with_big_in_env(self):
        r = self.job(page(SMALL.replace("select=1", "select=2")), BIG="1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("2 nodes", r.stderr)
        self.assertEqual(self.log("qsub.log"), "")

    def test_array_refused(self):
        r = self.job(page(SMALL.replace("#PBS -N hello", "#PBS -J 1-10")))
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.log("qsub.log"), "")

    def test_long_or_missing_walltime_cut_to_30_minutes(self):
        for text in (SMALL.replace("00:10:00", "00:45:00"), SMALL.replace("#PBS -l walltime=00:10:00\n", "")):
            (self.d / "qsub.log").unlink(missing_ok=True)
            r = self.job(page(text))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("-l walltime=00:30:00", self.log("qsub.log"))

    def test_big_gate_lifts_the_limits(self):
        r = self.job(page(SMALL.replace("select=1", "select=4").replace("00:10:00", "02:00:00")), gate="big")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("walltime", self.log("qsub.log"))

    def test_script_queue_kept_and_q_overrides(self):
        self.job(page(SMALL.replace("#PBS -m abe", "#PBS -q develop")))
        self.assertNotIn("-q", self.log("qsub.log"))
        (self.d / "qsub.log").unlink()
        self.job(page(SMALL), queue="develop")
        self.assertIn("-q develop", self.log("qsub.log"))

    def test_gate_flag_is_required(self):
        f = self.d / "page.md"
        f.write_text(page(SMALL))
        r = self.sh(JOB, "derecho", "", "", str(f), "1", "")
        self.assertNotEqual(r.returncode, 0)
        r = self.sh(JOB, "--gate=small", "--gate=big", "", "", str(f), "1", "")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.log("qsub.log"), "")


class PbsJob(unittest.TestCase):
    def test_blocks_skip_non_pbs_and_dedent(self):
        text = page("ls", "#PBS -N a\necho a") + '!!! note\n    ```bash\n    #PBS -N b\n    echo b\n    ```\n'
        blocks = pbsjob.pbs_blocks(text)
        self.assertEqual(blocks, [["#PBS -N a", "echo a"], ["#PBS -N b", "echo b"]])

    def test_size(self):
        self.assertEqual(pbsjob.size("#!/bin/bash\n#PBS -l select=1:ncpus=4+2:ncpus=8\n#PBS -l walltime=1:30:00\n"),
                         (3, 5400, 0, None))
        self.assertEqual(pbsjob.size("#PBS -l walltime=45:00,select=2\n#PBS -q casper\n"), (2, 2700, 0, "casper"))
        self.assertEqual(pbsjob.size("#PBS -J 1-4\n"), (1, None, 1, None))
        # Directives after the first command do not count.
        self.assertEqual(pbsjob.size("#PBS -l select=1\necho x\n#PBS -l select=9\n"), (1, None, 0, None))


if __name__ == "__main__":
    unittest.main()
