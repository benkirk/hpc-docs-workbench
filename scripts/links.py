#!/usr/bin/env python3
"""Internal-link check of a built MkDocs site, relative to a baseline build.

Upstream main already carries broken internal links, so a branch fails only on
links it newly breaks: (page, target) pairs broken in SITE but not in BASELINE.
Absolute /en/latest/ links (valid on Read the Docs) are remapped to the site
root, and directory links resolve to index.html.

  links.py SITE [--baseline BASESITE]
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

WB_ROOT = Path(__file__).resolve().parent.parent


def lychee(site):
    site = os.path.abspath(site)
    exe = os.environ.get("LYCHEE") or str(WB_ROOT / "conda-env" / "bin" / "lychee")
    cmd = [exe, "--offline", "--no-progress", "--format", "json",
           "--root-dir", site, "--index-files", "index.html",
           "--remap", f"file://{re.escape(site)}/en/(latest|stable|[0-9]+)/ file://{site}/",
           "--exclude-path", os.path.join(site, "search"),
           site]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        sys.exit("lychee produced no JSON:\n" + proc.stderr[-2000:])
    broken = set()
    for source, items in (data.get("error_map") or {}).items():
        src = os.path.relpath(source, site) if source.startswith("/") else source
        for item in items:
            url = item.get("url", "") if isinstance(item, dict) else str(item)
            url = url.replace("file://" + site, "")
            broken.add((src, url))
    return broken


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("site")
    ap.add_argument("--baseline")
    a = ap.parse_args()
    broken = lychee(a.site)
    base = lychee(a.baseline) if a.baseline else set()
    new = sorted(broken - base)
    fixed = len(base - broken)
    print(f"links: {len(broken)} broken internal link(s); baseline {len(base)}; "
          f"new {len(new)}; fixed {fixed}")
    for src, url in new:
        print(f"  {src} -> {url}")
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
