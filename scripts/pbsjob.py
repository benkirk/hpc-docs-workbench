#!/usr/bin/env python3
"""PBS job scripts in the docs: pull one out of a page and size it (stdlib only).

Usage:
  pbsjob.py count PAGE       how many fenced blocks in PAGE hold a #PBS line
  pbsjob.py extract PAGE N   print the Nth such block (1-based), dedented
  pbsjob.py size FILE        print "<nodes> <walltime seconds or -> <array 0|1> <queue or ->"

Directives count only above the first command line, as qsub reads them.
"""
import re
import shlex
import sys

from mdscan import OPEN


def pbs_blocks(text):
    """Fenced blocks (as lists of dedented lines) that hold a #PBS line."""
    blocks, run, indent, body = [], None, 0, []
    for line in text.splitlines():
        if run is None:
            m = OPEN.match(line)
            if m and not (m["run"][0] == "`" and "`" in m["info"]):
                run, indent, body = m["run"], len(line) - len(line.lstrip()), []
            continue
        s = line.strip()
        if s and set(s) == {run[0]} and len(s) >= len(run):
            if any(b.lstrip().startswith("#PBS") for b in body):
                blocks.append(body)
            run = None
            continue
        body.append(line[indent:] if line[:indent].strip() == "" else line.lstrip())
    return blocks


def seconds(walltime):
    """PBS walltime ([[HH:]MM:]SS) in seconds, or None if unreadable."""
    try:
        parts = [float(p) for p in walltime.split(":")]
    except ValueError:
        return None
    if not 1 <= len(parts) <= 3:
        return None
    total = 0.0
    for p in parts:
        total = total * 60 + p
    return int(total)


def chunk_nodes(spec):
    """Nodes in a select=/nodes= spec: chunks joined by '+', each led by an optional count."""
    n = 0
    for chunk in spec.split("+"):
        m = re.match(r"(\d+)(?::|$)", chunk)
        n += int(m.group(1)) if m else 1
    return n


def size(text):
    nodes, wall, array, queue = 1, None, 0, None
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if not s.startswith("#"):
            break  # qsub stops reading directives at the first command
        if not s.startswith("#PBS"):
            continue
        try:
            toks = shlex.split(s[4:], comments=False)
        except ValueError:
            toks = s[4:].split()
        for i, tok in enumerate(toks):
            val = toks[i + 1] if i + 1 < len(toks) else ""
            if tok == "-J":
                array = 1
            elif tok == "-q":
                queue = val or None
            elif tok == "-l":
                for res in val.split(","):
                    key, _, v = res.partition("=")
                    if key in ("select", "nodes"):
                        nodes = chunk_nodes(v)
                    elif key == "walltime":
                        wall = seconds(v)
    return nodes, wall, array, queue


def main(argv):
    if len(argv) >= 2 and argv[0] == "count":
        print(len(pbs_blocks(open(argv[1], encoding="utf-8").read())))
    elif len(argv) >= 3 and argv[0] == "extract":
        blocks = pbs_blocks(open(argv[1], encoding="utf-8").read())
        k = int(argv[2])
        if not 1 <= k <= len(blocks):
            sys.exit(f"{argv[1]} has {len(blocks)} PBS block(s); N={k} is out of range")
        print("\n".join(blocks[k - 1]))
    elif len(argv) >= 2 and argv[0] == "size":
        nodes, wall, array, queue = size(open(argv[1], encoding="utf-8").read())
        print(nodes, "-" if wall is None else wall, array, queue or "-")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
