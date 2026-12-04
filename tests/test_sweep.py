import datetime as dt
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import WB_ROOT, DocsRepo
import sweep

SCRIPT = str(WB_ROOT / "scripts" / "sweep.py")
MKDOCS = """
site_name: t
nav:
  - a.md
  - b.md
extra:
  next_deadline: September 18, 2026
"""


def run(repo, only, scope=False, base="origin/main", pages=None, **files):
    c = sweep.Corpus(repo.path)
    s = sweep.Scope(repo.path, base) if scope else None
    hits = sweep.Hits()
    for d in only.split(","):
        getattr(sweep, f"det_{d}")(c, s, pages or c.pages, hits)
    return [(h["file"], h["line"], h["message"]) for h in hits]


def cli(repo, *args):
    r = subprocess.run([sys.executable, SCRIPT, "--repo", str(repo.path), "--json", *args],
                       capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout or "[]")


class Anchors(unittest.TestCase):
    def setUp(self):
        self.repo = DocsRepo({
            "mkdocs.yml": MKDOCS,
            "docs/a.md": """
                # Page A
                ## Setup `conda` *now*
                ## Setup conda now
                ## Custom {#my-id}
                <a name="legacy"></a>
                ```code --remote ssh```
                ## After inline triple backticks
                --8<-- "docs/snip.md"
                ```bash
                ## not a heading
                ```
                """,
            "docs/snip.md": "## From the snippet\n",
            "docs/b.md": """
                [ok](a.md#setup-conda-now) [dup](a.md#setup-conda-now_1) [id](a.md#my-id)
                [name](a.md#legacy) [inline](a.md#after-inline-triple-backticks)
                [snip](a.md#from-the-snippet) [self](#b-heading) [external](https://x.org/a.md#zz)
                [bad](a.md#not-a-heading)
                # B heading
                """,
        })

    def tearDown(self):
        self.repo.cleanup()

    def test_only_the_missing_anchor_is_reported(self):
        self.assertEqual(run(self.repo, "anchors"),
                         [("docs/b.md", 4, "#not-a-heading not found in docs/a.md")])

    def test_scope_reports_renamed_heading_from_unchanged_page(self):
        self.repo.commit({"docs/a.md": self.repo.path.joinpath("docs/a.md").read_text()
                          .replace("## Custom {#my-id}", "## Custom")})
        found = run(self.repo, "anchors", scope=True)
        self.assertIn(("docs/b.md", 1, "#my-id not found in docs/a.md"), found)

    def test_new_only_drops_breakage_already_on_main(self):
        self.repo.commit({"docs/b.md": self.repo.path.joinpath("docs/b.md").read_text() + "\nmore\n"})
        code, hits = cli(self.repo, "--changed", "--only", "anchors", "--new-only", "--fail")
        self.assertEqual((code, hits), (0, []))
        self.repo.commit({"docs/a.md": self.repo.path.joinpath("docs/a.md").read_text()
                          .replace("## Custom {#my-id}", "## Custom")})
        code, hits = cli(self.repo, "--changed", "--only", "anchors", "--new-only", "--fail")
        self.assertEqual(code, 1)
        self.assertEqual([h["message"] for h in hits], ["#my-id not found in docs/a.md"])


class Resolved(unittest.TestCase):
    def test_fixing_a_broken_anchor_is_reported_as_resolved(self):
        repo = DocsRepo({"docs/a.md": "## Real\n", "docs/b.md": "[x](a.md#gone)\n"})
        try:
            repo.commit({"docs/b.md": "[x](a.md#real)\n"})
            r = subprocess.run([sys.executable, SCRIPT, "--repo", str(repo.path), "--changed",
                                "--only", "anchors", "--new-only", "--fail"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            self.assertIn("resolved: docs/b.md:1: [anchors] #gone not found in docs/a.md", r.stderr)
        finally:
            repo.cleanup()


class Removed(unittest.TestCase):
    def test_removed_heading_and_host_still_referenced(self):
        repo = DocsRepo({
            "docs/a.md": "## Old Name\nLog in to old.hpc.ucar.edu now.\n",
            "docs/b.md": "See [x](a.md#old-name) and old.hpc.ucar.edu.\n",
        })
        try:
            repo.commit({"docs/a.md": "## New Name\nLog in to new.hpc.ucar.edu now.\n"})
            msgs = {(f, m.split(" was")[0]) for f, _, m in run(repo, "removed", scope=True)}
            self.assertEqual(msgs, {("docs/b.md", "heading '#old-name'"),
                                    ("docs/b.md", "host 'old.hpc.ucar.edu'")})
        finally:
            repo.cleanup()


class Inbound(unittest.TestCase):
    def test_new_unlinked_page_and_snippet_included_page(self):
        repo = DocsRepo({"mkdocs.yml": MKDOCS, "docs/a.md": "x\n", "docs/b.md": "[a](a.md)\n"})
        try:
            repo.commit({"docs/new.md": "orphan\n", "docs/inc.md": "included\n",
                         "docs/b.md": "[a](a.md)\n---8<--- \"docs/inc.md\"\n"})
            self.assertEqual([f for f, _, _ in run(repo, "inbound", scope=True)], ["docs/new.md"])
            # Whole tree: only pages that neither links nor the nav reach.
            self.assertEqual(sorted(f for f, _, _ in run(repo, "inbound")), ["docs/new.md"])
        finally:
            repo.cleanup()


class Facts(unittest.TestCase):
    def setUp(self):
        self.reg = tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False)
        self.addCleanup(self.reg.close)
        self.saved = sweep.FACTS_PATH
        sweep.FACTS_PATH = Path(self.reg.name)

    def tearDown(self):
        sweep.FACTS_PATH = self.saved
        Path(self.reg.name).unlink()

    def registry(self, status):
        self.reg.write(f'''
[[fact]]
id = "grace"
value = "10"
status = "{status}"
source = "docs/a.md"
patterns = ['(?i)waits? (?P<v>\\d+|five|ten) minutes']
''')
        self.reg.flush()

    def test_unconfirmed_reports_disagreement_only(self):
        self.registry("unconfirmed")
        repo = DocsRepo({"docs/a.md": "PBS waits 10 minutes.\n", "docs/b.md": "PBS waits five minutes.\n",
                         "docs/c.md": "PBS waits ten minutes.\n"})
        try:
            found = run(repo, "facts")
            self.assertEqual([(f, n) for f, n, _ in found], [("docs/b.md", 1)])
            self.assertIn("unconfirmed", found[0][2])
        finally:
            repo.cleanup()

    def test_unconfirmed_agreement_is_silent_but_confirmed_is_enforced(self):
        repo = DocsRepo({"docs/a.md": "PBS waits 5 minutes.\n", "docs/b.md": "It waits five minutes.\n"})
        try:
            self.registry("unconfirmed")
            self.assertEqual(run(repo, "facts"), [])
            self.reg.seek(0); self.reg.truncate()
            self.registry("confirmed")
            self.assertEqual(len(run(repo, "facts")), 2)
        finally:
            repo.cleanup()


class Dates(unittest.TestCase):
    def setUp(self):
        self.saved = sweep.TODAY
        sweep.TODAY = dt.date(2026, 12, 4)

    def tearDown(self):
        sweep.TODAY = self.saved

    def test_past_extra_deadline_and_future_tense(self):
        repo = DocsRepo({"mkdocs.yml": MKDOCS,
                         "docs/a.md": "The next deadline is {{ next_deadline }}.\n",
                         "docs/b.md": "Derecho will be down on March 3, 2026.\nIt was down on March 3, 2026.\n"})
        try:
            found = run(repo, "dates")
            self.assertEqual([(f, n) for f, n, _ in found], [("mkdocs.yml", 6), ("docs/b.md", 1)])
            self.assertIn("rendered on 1 page", found[0][2])
        finally:
            repo.cleanup()


class Retired(unittest.TestCase):
    def test_allow_list_and_code(self):
        reg = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False)
        reg.write("/glade/scratch/\nallow: docs/history.md\n"); reg.close()
        saved, sweep.RETIRED_PATH = sweep.RETIRED_PATH, Path(reg.name)
        repo = DocsRepo({"docs/a.md": "cd /glade/scratch/$USER\n```\ncp /glade/scratch/x .\n```\n",
                         "docs/history.md": "Cheyenne had /glade/scratch/.\n"})
        try:
            self.assertEqual([(f, n) for f, n, _ in run(repo, "retired")], [("docs/a.md", 1), ("docs/a.md", 3)])
        finally:
            sweep.RETIRED_PATH = saved
            Path(reg.name).unlink()
            repo.cleanup()


class Modules(unittest.TestCase):
    def setUp(self):
        # No live snapshot unless a test makes one (build/hpc/ may hold a real one).
        self.saved = sweep.SNAPSHOT_ROOT
        self.snap = tempfile.TemporaryDirectory()
        sweep.SNAPSHOT_ROOT = Path(self.snap.name)

    def tearDown(self):
        sweep.SNAPSHOT_ROOT = self.saved
        self.snap.cleanup()

    def snapshot(self, system, day, mods):
        d = Path(self.snap.name) / system / day
        d.mkdir(parents=True)
        (d / "modules-spider.txt").write_text("\n".join(mods) + "\n")
        (Path(self.snap.name) / system / "latest").symlink_to(day)

    def test_live_snapshot_outranks_the_list(self):
        self.snapshot("derecho", "2026-12-01", ["gcc/13.2.0", "gcc/14.1.0"])
        repo = DocsRepo({
            "docs/compute-systems/derecho/derecho-modules-list.md": "  gcc: gcc/12.2.0, gcc/13.2.0\n",
            "docs/compute-systems/derecho/compiling.md":
                "module load gcc/12.2.0\nmodule load gcc/14.1.0\nmodule load gcc/9.1.0\n",
            "docs/compute-systems/casper/x.md": "module load gcc/9.1.0\n",
            "docs/general.md": "module load gcc/9.1.0\n",
        })
        try:
            found = run(repo, "modules")
            self.assertEqual(sorted((f, n, m) for f, n, m in found), [
                # No casper snapshot: a casper page falls back to the lists.
                ("docs/compute-systems/casper/x.md", 1, "gcc/9.1.0 is not in the casper module list"),
                ("docs/compute-systems/derecho/compiling.md", 1,
                 "gcc/12.2.0 is not on derecho (live snapshot of 2026-12-01); the docs' module list still has it"),
                ("docs/compute-systems/derecho/compiling.md", 3,
                 "gcc/9.1.0 is not on derecho (live snapshot of 2026-12-01)"),
                ("docs/general.md", 1, "gcc/9.1.0 is not in the derecho or casper module list"),
            ])
        finally:
            repo.cleanup()

    def test_version_missing_from_list(self):
        repo = DocsRepo({
            "docs/compute-systems/derecho/derecho-modules-list.md": "  gcc: gcc/12.2.0, gcc/13.2.0\n",
            "docs/compute-systems/derecho/compiling.md": "module load gcc/12.2.0\nmodule load gcc/9.1.0\n",
        })
        try:
            found = run(repo, "modules")
            self.assertEqual([(n, m) for _, n, m in found], [(2, "gcc/9.1.0 is not in the derecho module list")])
        finally:
            repo.cleanup()


if __name__ == "__main__":
    unittest.main()
