#!/usr/bin/env python3
"""American-spelling check for Markdown and Quarto prose.

Ported from project_samuel's tests/unit/gates/test_docs.py (BRITISH,
prose_lines): fenced blocks, inline code, URLs and HTML tags are blanked
in place, so a doc can quote a banned word in backticks and line numbers
still hold. Proper nouns ("European Centre for Medium-Range Weather
Forecasts") go in etc/prose-allow.txt; a line ending in
<!-- prose-ok --> is skipped.

Usage:
  prose_check.py FILE...             judge every prose line of each file
  prose_check.py --changed DIR       judge lines DIR's branch adds vs origin/main
  prose_check.py --hook              PostToolUse hook: judge the added lines of
                                     the file Claude just edited (JSON on stdin)
  --codespell                        also run codespell's en-GB_to_en-US
                                     dictionary, keeping hits on judged lines

Exit 0 when clean, 1 on hits (2 in --hook mode, which Claude Code feeds back
to the model).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

WB_ROOT = Path(__file__).resolve().parent.parent
SUFFIXES = (".md", ".qmd")

_ISE = r"(?:e|ed|es|ing|ation|ations|er|ers)"
BRITISH = re.compile(
    r"(?<![A-Za-z])(?:"
    r"modell(?:ed|ing)|labell(?:ed|ing)|cancell(?:ed|ing)|travell(?:ed|ing)"
    r"|signall(?:ed|ing)|totall(?:ed|ing)|fuell(?:ed|ing)|levell(?:ed|ing)"
    r"|artefacts?|behaviours?|honour(?:s|ed|ing|able)?|colours?|coloured"
    r"|favour(?:s|ed|ing|ite|able)?|labour(?:s|ed|ing)?|neighbour(?:s|ing|hood)?"
    r"|centres?|licence|catalogues?|programmes?|judgement|defence|offence"
    r"|whilst|amongst|learnt|fulfil|grey|enquiry|sceptic(?:al|ism)?|mould"
    r"|aluminium|cheque|draught|manoeuvre|counsellor|enrolment|instil|distil"
    r"|skilful|spelt|spilt|burnt|dreamt|leapt"
    r"|(?:normalis|organis|initialis|serialis|optimis|recognis|summaris|minimis"
    r"|maximis|prioritis|customis|standardis|synchronis|utilis|visualis|realis"
    r"|characteris|emphasis|capitalis|centralis|generalis|specialis|sanitis|materialis"
    r"|authoris|memoris|finalis|parametris|randomis|tokenis|categoris"
    r"|apologis|familiaris|legitimis|marginalis|neutralis|stabilis)" + _ISE +
    r")(?![A-Za-z])",
    re.IGNORECASE)

FENCE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE = re.compile(r"`[^`]*`")
URL = re.compile(r"https?://\S+|\]\([^)]*\)|\{\{.*?\}\}|\{%.*?%\}")
HTML_TAG = re.compile(r"<[^>]+>")
LINE_OK = "<!-- prose-ok -->"


def allow_regex():
    path = WB_ROOT / "etc" / "prose-allow.txt"
    phrases = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                phrases.append(re.escape(line))
    return re.compile("|".join(phrases)) if phrases else None


ALLOW = allow_regex()


def blank(m):
    return " " * len(m.group(0))


def prose_lines(path):
    """{line number: prose text} for every line a prose rule may judge."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
        return {}
    out, in_fence = {}, False
    for n, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence or line.rstrip().endswith(LINE_OK):
            continue
        for rx in (INLINE_CODE, URL, HTML_TAG):
            line = rx.sub(blank, line)
        if ALLOW:
            line = ALLOW.sub(blank, line)
        out[n] = line
    return out


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def base_ref(repo):
    """origin/main's merge base when there is one, else HEAD."""
    if git("rev-parse", "--verify", "--quiet", "origin/main", cwd=repo).returncode == 0:
        mb = git("merge-base", "HEAD", "origin/main", cwd=repo)
        if mb.returncode == 0:
            return mb.stdout.strip()
    return "HEAD"


HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@")


def added_lines(path):
    """Line numbers a file adds relative to its repo's base, or None for 'all'."""
    path = Path(path).resolve()
    top = git("rev-parse", "--show-toplevel", cwd=path.parent)
    if top.returncode != 0:
        return None
    repo = top.stdout.strip()
    rel = os.path.relpath(path, repo)
    if git("ls-files", "--error-unmatch", rel, cwd=repo).returncode != 0:
        return None  # untracked: every line is new
    diff = git("diff", "-U0", base_ref(repo), "--", rel, cwd=repo).stdout
    lines = set()
    for hunk in diff.splitlines():
        m = HUNK.match(hunk)
        if m:
            start, count = int(m.group(1)), int(m.group(2) or 1)
            lines.update(range(start, start + count))
    return lines


def changed_files(repo):
    base = base_ref(repo)
    names = git("diff", "--name-only", "--diff-filter=AMR", base, "--", cwd=repo).stdout.split()
    names += git("ls-files", "--others", "--exclude-standard", cwd=repo).stdout.split()
    return sorted({str(Path(repo) / n) for n in names if n.endswith(SUFFIXES)})


def codespell_hits(files):
    """(path, line, message) from codespell's British-to-American dictionary."""
    exe = shutil.which("codespell") or str(WB_ROOT / "conda-env" / "bin" / "codespell")
    if not files or not os.access(exe, os.X_OK):
        return []
    proc = subprocess.run([exe, "--builtin", "en-GB_to_en-US", *files],
                          capture_output=True, text=True)
    hits = []
    for line in proc.stdout.splitlines():
        m = re.match(r"^(.*?):(\d+): (.*)$", line)
        if m:
            hits.append((m.group(1), int(m.group(2)), m.group(3)))
    return hits


def check(files, only_added, use_codespell):
    hits = []
    judged = {}
    for f in files:
        if not f.endswith(SUFFIXES):
            continue
        prose = prose_lines(f)
        scope = added_lines(f) if only_added else None
        keep = set(prose) if scope is None else set(prose) & scope
        judged[os.path.abspath(f)] = (prose, keep)
        for n in sorted(keep):
            for m in BRITISH.finditer(prose[n]):
                hits.append((f, n, repr(m.group(0))))
    if use_codespell:
        seen = {(os.path.abspath(f), n) for f, n, _ in hits}
        for f, n, msg in codespell_hits(list(judged)):
            prose, keep = judged.get(os.path.abspath(f), ({}, set()))
            word = msg.split(" ==>")[0].strip()
            if n in keep and word.lower() in prose[n].lower() and (os.path.abspath(f), n) not in seen:
                hits.append((f, n, msg))
    return hits


def report(hits, stream):
    for f, n, msg in hits:
        rel = os.path.relpath(f, WB_ROOT) if os.path.abspath(f).startswith(str(WB_ROOT)) else f
        print(f"{rel}:{n}: {msg}", file=stream)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--changed", metavar="DIR", help="judge lines DIR's branch adds vs origin/main")
    ap.add_argument("--hook", action="store_true", help="Claude Code PostToolUse hook mode")
    ap.add_argument("--codespell", action="store_true", help="also apply codespell en-GB_to_en-US")
    a = ap.parse_args()

    if a.hook:
        try:
            event = json.load(sys.stdin)
        except json.JSONDecodeError:
            return 0
        path = (event.get("tool_input") or {}).get("file_path", "")
        if not path.endswith(SUFFIXES) or not os.path.exists(path):
            return 0
        hits = check([path], only_added=True, use_codespell=True)
        if hits:
            print("British spelling in prose (this project is American-spelled; "
                  "fix these, or add a proper noun to etc/prose-allow.txt):", file=sys.stderr)
            report(hits, sys.stderr)
            return 2
        return 0

    if a.changed:
        files, only_added = changed_files(a.changed), True
    else:
        files, only_added = a.files, False
    hits = check(files, only_added, a.codespell)
    if hits:
        print("British spellings (American spelling required):", file=sys.stderr)
        report(hits, sys.stderr)
        return 1
    print(f"prose_check: {len([f for f in files if f.endswith(SUFFIXES)])} file(s) clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
