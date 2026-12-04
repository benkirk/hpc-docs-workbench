"""Markdown scanning shared by prose_check.py and sweep.py (stdlib only).

Fences follow CommonMark closely enough for these docs: a fence opens with 3+
backticks or tildes (indented any amount, so fences inside admonitions and
tabs count), a backtick fence's info string has no backticks (so a line like
```code``` is inline code, not a fence), and only a run of the same character
at least as long closes it.
"""
import re

OPEN = re.compile(r"^\s*(?P<run>`{3,}|~{3,})(?P<info>.*)$")
SNIPPET = re.compile(r"""^\s*-{2,}8<-{2,}\s*["']?([^"'\s]+)["']?\s*$""")


def fence_flags(lines):
    """For each line: True if it is a fence delimiter or inside a fenced block."""
    flags, run = [], None
    for line in lines:
        if run is None:
            m = OPEN.match(line)
            if m and not (m["run"][0] == "`" and "`" in m["info"]):
                run = m["run"]
                flags.append(True)
                continue
            flags.append(False)
        else:
            s = line.strip()
            if s and set(s) == {run[0]} and len(s) >= len(run):
                run = None
            flags.append(True)
    return flags


def snippet_targets(text):
    """Paths named by pymdownx.snippets lines (relative to the repo root)."""
    return [m.group(1) for m in map(SNIPPET.match, text.splitlines()) if m]
