#!/usr/bin/env python3
"""Check that a prose rewrite kept the facts (the de-slop pass's guard).

For each changed page, compares the base version with the working copy and
reports what was lost or gained in:

  code      fenced code blocks (whole) and inline `code` spans
  links     link and image targets, bare URLs
  numbers   numbers with the word after them ("10 minutes", "2,488 nodes")
  anchors   heading ids (what other pages link to)
  macros    {{ ... }} and {% ... %}
  blocks    admonitions, tabs and snippet includes, by kind

Wording may change freely; these may not, unless the rewrite meant to.
Usage:
  invariants.py [--repo DIR] [--base REF] [FILE...]   (default: changed pages)
Exit 1 when anything was lost; gains are listed but do not fail. A lost
heading anchor that no page links to is reported as renamed and does not
fail (an external bookmark to it would break; mention renames in the PR).
"""
import argparse
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mdscan import fence_flags  # noqa: E402
from sweep import HEADING, heading_text, slugify, ATTR_ID  # noqa: E402

INLINE = re.compile(r"`([^`\n]+)`")
LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
URL = re.compile(r"(?<![(<\"'])\bhttps?://[^\s)>\"'`]+")
NUMBER = re.compile(r"(?<![\w.$/-])(\d[\d,]*(?:\.\d+)?)\s*(%|[A-Za-z]+)?")
MACRO = re.compile(r"\{\{.*?\}\}|\{%.*?%\}")
BLOCK = re.compile(r"^\s*(?:(!!!|\?\?\?\+?)\s*([\w-]+)|(===)\s|(-{2,}8<-{2,})\s*(\S+))")


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)


def facts(text):
    lines = text.splitlines()
    flags = fence_flags(lines)
    got = {k: Counter() for k in ("code", "links", "numbers", "anchors", "macros", "blocks")}
    block, seen = [], Counter()
    for line, fenced in zip(lines, flags):
        if fenced:
            block.append(line.strip())
            if len(block) > 1 and set(line.strip()) <= set("`~") and line.strip():
                got["code"]["```" + " / ".join(b for b in block[1:-1] if b)[:200] + "```"] += 1
                block = []
            continue
        block = []
        for m in INLINE.finditer(line):
            got["code"]["`" + m.group(1) + "`"] += 1
        bare = INLINE.sub(" ", line)
        for m in LINK.finditer(bare):
            got["links"][m.group(1)] += 1
        for m in URL.finditer(LINK.sub(" ", bare)):
            got["links"][m.group(0).rstrip(".,;:")] += 1
        for m in MACRO.finditer(bare):
            got["macros"][re.sub(r"\s+", "", m.group(0))] += 1
        prose = MACRO.sub(" ", LINK.sub(" ", URL.sub(" ", bare)))
        prose = re.sub(r"^\s*\d+[.)]\s", " ", prose)  # ordered-list markers are not facts
        prose = re.sub(r"<[^>]+>", " ", prose)
        for m in NUMBER.finditer(prose):
            unit = (m.group(2) or "").lower()
            got["numbers"][f"{m.group(1).replace(',', '')} {unit}".strip()] += 1
        if (h := HEADING.match(line)):
            ex = ATTR_ID.search(h.group(2))
            slug = ex.group(1) if ex else slugify(heading_text(h.group(2)))
            got["anchors"][slug if not seen[slug] else f"{slug}_{seen[slug]}"] += 1
            seen[slug] += 1
        if (b := BLOCK.match(line)):
            kind = (f"{b.group(1)} {b.group(2)}" if b.group(1) else
                    "tab" if b.group(3) else f"snippet {b.group(5)}")
            got["blocks"][kind] += 1
    return got


def compare(old, new):
    a, b = facts(old), facts(new)
    lost = {k: a[k] - b[k] for k in a if a[k] - b[k]}
    gained = {k: b[k] - a[k] for k in b if b[k] - a[k]}
    return lost, gained


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--base", help="default: merge-base with origin/main")
    a = ap.parse_args()
    repo = Path(a.repo).resolve()
    base = a.base or git(repo, "merge-base", "HEAD", "origin/main").stdout.strip() or "HEAD"
    files = a.files or [f for f in git(repo, "diff", "--name-only", "--diff-filter=M", base, "--",
                                       "docs").stdout.split() if f.endswith(".md")]
    bad = 0
    for f in files:
        rel = str(Path(f).resolve().relative_to(repo)) if Path(f).is_absolute() else f
        old = git(repo, "show", f"{base}:{rel}")
        if old.returncode != 0:
            continue  # new page: nothing to preserve
        new = (repo / rel).read_text(encoding="utf-8")
        lost, gained = compare(old.stdout, new)
        if not lost and not gained:
            print(f"{rel}: facts unchanged")
            continue
        print(f"{rel}:")
        page = Path(rel).name
        for k, c in lost.items():
            for item, n in c.items():
                if k == "anchors":
                    refs = git(repo, "grep", "-n", "-F", f"#{item}", "--", "docs").stdout.splitlines()
                    refs = [r for r in refs if page in r or r.startswith(rel + ":")]
                    if not refs:
                        print(f"  renamed {k:7s} #{item} (no page links to it)")
                        continue
                    print(f"  LOST   {k:8s} #{item}, linked from: {', '.join(r.split(':')[0] + ':' + r.split(':')[1] for r in refs)}")
                    bad += 1
                    continue
                bad += 1
                print(f"  LOST   {k:8s} {item}" + (f"  (x{n})" if n > 1 else ""))
        for k, c in gained.items():
            for item, n in c.items():
                print(f"  gained {k:8s} {item}" + (f"  (x{n})" if n > 1 else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
