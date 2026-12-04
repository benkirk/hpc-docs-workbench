"""Shared fixtures: a throwaway docs repo with an origin/main and a branch."""
import os
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

WB_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WB_ROOT / "scripts"))


def sh(cwd, *args):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout


class DocsRepo:
    """A git repo laid out like HPC-Docs: docs/*.md, mkdocs.yml, origin/main."""

    def __init__(self, files):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)
        sh(self.path, "git", "init", "-q", "-b", "main")
        sh(self.path, "git", "config", "user.email", "t@example.com")
        sh(self.path, "git", "config", "user.name", "t")
        self.write(files)
        sh(self.path, "git", "add", "-A")
        sh(self.path, "git", "commit", "-q", "-m", "base")
        # Pretend the base commit is origin/main.
        sh(self.path, "git", "update-ref", "refs/remotes/origin/main", "HEAD")
        sh(self.path, "git", "checkout", "-q", "-b", "topic")

    def write(self, files):
        for rel, text in files.items():
            p = self.path / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")

    def commit(self, files, msg="change"):
        self.write(files)
        sh(self.path, "git", "add", "-A")
        sh(self.path, "git", "commit", "-q", "-m", msg)

    def cleanup(self):
        self.tmp.cleanup()
