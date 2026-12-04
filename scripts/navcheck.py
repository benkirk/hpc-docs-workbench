#!/usr/bin/env python3
"""New pages must be reachable: every .md a branch adds under docs/ appears in
mkdocs.yml (nav) or is pulled in by a `--8<--` snippet. Upstream sets
validation.nav.omitted_files to ignore, so mkdocs --strict does not catch this.

  navcheck.py DOCS_DIR      (judges files added relative to origin/main)
"""
import subprocess
import sys
from pathlib import Path


def git(d, *args):
    return subprocess.run(["git", *args], cwd=d, capture_output=True, text=True).stdout


def main():
    d = Path(sys.argv[1])
    base = git(d, "merge-base", "HEAD", "origin/main").strip() or "HEAD"
    added = git(d, "diff", "--name-only", "--diff-filter=A", base, "--").split()
    added += git(d, "ls-files", "--others", "--exclude-standard").split()
    pages = sorted({p for p in added if p.startswith("docs/") and p.endswith(".md")})
    if not pages:
        print("navcheck: no new pages")
        return 0
    config = (d / "mkdocs.yml").read_text(encoding="utf-8")
    snippets = git(d, "grep", "-h", "--8<--", "--", "docs")
    orphans = [p for p in pages
               if p[len("docs/"):] not in config and p not in snippets]
    for p in orphans:
        print(f"{p}: new page is not in mkdocs.yml nav (nor included as a snippet)")
    if not orphans:
        print(f"navcheck: {len(pages)} new page(s) all reachable")
    return 1 if orphans else 0


if __name__ == "__main__":
    sys.exit(main())
