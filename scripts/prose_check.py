#!/usr/bin/env python3
"""House-style check for Markdown and Quarto prose: American spelling plus
the rules in etc/style-rules.toml (slop words and frames, em dashes, Title
Case headings, house terms, filler).

Spelling is ported from project_samuel's tests/unit/gates/test_docs.py
(BRITISH, prose_lines): fenced blocks, inline code, URLs, HTML tags and
admonition/tab markers are blanked in place, so a doc can quote a banned
word in backticks and line numbers still hold. Proper nouns ("European
Centre for Medium-Range Weather Forecasts") go in etc/prose-allow.txt; a
line ending in <!-- prose-ok --> is skipped.

On changed lines (--changed, --hook) only what the change introduces is
judged: a match that also appears on the lines the change removed from the
same file (an edited line keeping its old wording) is not reported.

Usage:
  prose_check.py FILE...             judge every prose line of each file
  prose_check.py --changed DIR       judge what DIR's branch adds vs origin/main
  prose_check.py --hook              PostToolUse hook: judge what Claude's edit
                                     added to the file (JSON on stdin)
  --codespell                        also run codespell's en-GB_to_en-US
  --only RULE,...                    only these rule ids ("spelling" included)
  --summary                          counts per rule instead of each hit

Errors exit 1 (2 in --hook mode, which Claude Code feeds back to the
model); warnings are printed (in --hook mode, passed to the model as
additional context) and exit 0.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from collections import Counter, namedtuple
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mdscan import fence_flags  # noqa: E402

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

INLINE_CODE = re.compile(r"`[^`]*`")
MARKERS = re.compile(r"^\s*(?:[!?]{3}\+?\s*[\w-]*|={3}\s*)|\{:?[^}]*[#.=][^}]*\}")
HEADING = re.compile(r"^\s*(#{1,6})\s+(.*)$")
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
    out = {}
    lines = text.splitlines()
    for n, (line, fenced) in enumerate(zip(lines, fence_flags(lines)), 1):
        if fenced or line.rstrip().endswith(LINE_OK):
            continue
        for rx in (INLINE_CODE, URL, HTML_TAG, MARKERS):
            line = rx.sub(blank, line)
        if ALLOW:
            line = ALLOW.sub(blank, line)
        out[n] = line
    return out


Rule = namedtuple("Rule", "id level where rx message unless")
Hit = namedtuple("Hit", "file line rule level text message")


def load_rules(path=WB_ROOT / "etc" / "style-rules.toml"):
    if not path.exists():
        return []
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return [Rule(r["id"], r.get("level", "warn"), r.get("where", "prose"),
                 re.compile(r["pattern"]), r["message"],
                 re.compile(r["unless"]) if r.get("unless") else None)
            for r in data.get("rule", [])]


def load_terms(path=WB_ROOT / "etc" / "style-terms.txt"):
    if not path.exists():
        return set()
    return {t.strip() for t in path.read_text(encoding="utf-8").splitlines()
            if t.strip() and not t.startswith("#")}


RULES = load_rules()
TERMS = load_terms()
TERM_WORDS = {w for t in TERMS for w in t.split()}
WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")
SMALL = {"a", "an", "the", "and", "or", "for", "of", "to", "in", "on", "at", "by", "with", "vs"}


def page_proper_nouns(prose):
    """Words the page capitalizes mid-sentence in running text (not headings)."""
    found = set()
    for line in prose.values():
        if HEADING.match(line):
            continue
        for m in re.finditer(r"(?<=[a-z,;] )([A-Z][a-z][\w-]*)", line):
            found.add(m.group(1))
    return found


def heading_case(text, proper):
    """Title-Case words in a heading that sentence case would lowercase."""
    m = HEADING.match(text)
    if not m:
        return []
    body = re.sub(r"\*+", "", m.group(2))
    words = WORD.findall(body)
    out, after_colon = [], False
    for i, w in enumerate(words):
        if i == 0:
            continue
        prev_end = body.find(w)  # rough: a word after ':' may be capitalized
        after_colon = ":" in body[:prev_end] and body[:prev_end].rstrip().endswith(":")
        if (len(w) >= 4 and w[0].isupper() and not w.isupper() and w[1:].islower()
                and w not in TERM_WORDS and w not in proper and not after_colon):
            out.append(w)
    return out if len(out) >= 2 else []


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


def diff_info(path):
    """(added line numbers or None for 'all', removed lines) vs the repo's base."""
    path = Path(path).resolve()
    top = git("rev-parse", "--show-toplevel", cwd=path.parent)
    if top.returncode != 0:
        return None, []
    repo = top.stdout.strip()
    rel = os.path.relpath(path, repo)
    if git("ls-files", "--error-unmatch", rel, cwd=repo).returncode != 0:
        return None, []  # untracked: every line is new
    diff = git("diff", "-U0", base_ref(repo), "--", rel, cwd=repo).stdout
    lines, removed = set(), []
    for hunk in diff.splitlines():
        m = HUNK.match(hunk)
        if m:
            start, count = int(m.group(1)), int(m.group(2) or 1)
            lines.update(range(start, start + count))
        elif hunk.startswith("-") and not hunk.startswith("---"):
            removed.append(hunk[1:])
    return lines, removed


def added_lines(path):
    """Line numbers a file adds relative to its repo's base, or None for 'all'."""
    return diff_info(path)[0]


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


def blank_line(line):
    for rx in (INLINE_CODE, URL, HTML_TAG, MARKERS):
        line = rx.sub(blank, line)
    return ALLOW.sub(blank, line) if ALLOW else line


def line_hits(f, n, line, proper, only):
    """Every rule hit on one blanked prose line."""
    out = []
    want = (lambda rid: only is None or rid in only)
    if want("spelling"):
        for m in BRITISH.finditer(line):
            out.append(Hit(f, n, "spelling", "error", m.group(0), "British spelling; use the American form"))
    is_heading = bool(HEADING.match(line))
    for r in RULES:
        if not want(r.id) or (r.where == "heading" and not is_heading):
            continue
        if r.unless and r.unless.search(line):
            continue
        for m in r.rx.finditer(line):
            out.append(Hit(f, n, r.id, r.level, m.group(0), r.message))
    if is_heading and want("heading-case"):
        words = heading_case(line, proper)
        if words:
            out.append(Hit(f, n, "heading-case", "warn", " ".join(words),
                           "Title Case heading; the house uses sentence case (proper nouns excepted)"))
    return out


def check(files, only_added, use_codespell, only=None):
    hits = []
    judged = {}
    for f in files:
        if not f.endswith(SUFFIXES):
            continue
        prose = prose_lines(f)
        proper = page_proper_nouns(prose)
        scope, removed = diff_info(f) if only_added else (None, [])
        keep = set(prose) if scope is None else set(prose) & scope
        judged[os.path.abspath(f)] = (prose, keep)
        # Matches on the removed lines were already there: don't report them again.
        old = Counter((h.rule, h.text.lower()) for i, line in enumerate(removed)
                      for h in line_hits(f, i, blank_line(line), proper, only))
        for n in sorted(keep):
            for h in line_hits(f, n, prose[n], proper, only):
                key = (h.rule, h.text.lower())
                if old[key] > 0:
                    old[key] -= 1
                    continue
                hits.append(h)
    if use_codespell and (only is None or "spelling" in only):
        seen = {(os.path.abspath(h.file), h.line) for h in hits if h.rule == "spelling"}
        for f, n, msg in codespell_hits(list(judged)):
            prose, keep = judged.get(os.path.abspath(f), ({}, set()))
            word = msg.split(" ==>")[0].strip()
            if n in keep and word.lower() in prose[n].lower() and (os.path.abspath(f), n) not in seen:
                hits.append(Hit(f, n, "spelling", "error", word, f"codespell: {msg}"))
    return hits


def report(hits, stream):
    for h in hits:
        rel = os.path.relpath(h.file, WB_ROOT) if os.path.abspath(h.file).startswith(str(WB_ROOT)) else h.file
        print(f"{rel}:{h.line}: [{h.rule}] {h.text!r}: {h.message}", file=stream)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--changed", metavar="DIR", help="judge what DIR's branch adds vs origin/main")
    ap.add_argument("--hook", action="store_true", help="Claude Code PostToolUse hook mode")
    ap.add_argument("--codespell", action="store_true", help="also apply codespell en-GB_to_en-US")
    ap.add_argument("--only", help="comma-separated rule ids (spelling, heading-case, or ids in etc/style-rules.toml)")
    ap.add_argument("--errors-only", action="store_true", help="hide warnings")
    ap.add_argument("--summary", action="store_true", help="counts per rule and file instead of each hit")
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None

    if a.hook:
        try:
            event = json.load(sys.stdin)
        except json.JSONDecodeError:
            return 0
        path = (event.get("tool_input") or {}).get("file_path", "")
        if not path.endswith(SUFFIXES) or not os.path.exists(path):
            return 0
        hits = check([path], only_added=True, use_codespell=True, only=only)
        errors = [h for h in hits if h.level == "error"]
        warns = [h for h in hits if h.level != "error"]
        if errors:
            print("House style: fix these in what you just wrote (American spelling; no generated-"
                  "sounding words, frames or em dashes). A proper noun goes in etc/prose-allow.txt.",
                  file=sys.stderr)
            report(errors, sys.stderr)
            if warns:
                print("Also worth fixing (house style, advisory):", file=sys.stderr)
                report(warns, sys.stderr)
            return 2
        if warns:
            import io
            buf = io.StringIO()
            report(warns, buf)
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": "House-style advice on what you just wrote (fix unless there "
                                     "is a reason):\n" + buf.getvalue()}}))
        return 0

    if a.changed:
        files, only_added = changed_files(a.changed), True
    else:
        files, only_added = a.files, False
    hits = check(files, only_added, a.codespell, only)
    if a.errors_only:
        hits = [h for h in hits if h.level == "error"]
    n_files = len([f for f in files if f.endswith(SUFFIXES)])
    if a.summary:
        by_rule = Counter((h.rule, h.level) for h in hits)
        by_file = Counter(h.file for h in hits)
        print(f"{len(hits)} hit(s) in {len(by_file)} of {n_files} file(s)")
        for (rule, level), k in by_rule.most_common():
            print(f"  {k:5d}  {rule} ({level})")
        print("most hits:")
        for f, k in by_file.most_common(10):
            print(f"  {k:5d}  {os.path.relpath(f)}")
        return 1 if any(h.level == "error" for h in hits) else 0
    errors = [h for h in hits if h.level == "error"]
    warns = [h for h in hits if h.level != "error"]
    if warns:
        print("House-style advice:", file=sys.stderr)
        report(warns, sys.stderr)
    if errors:
        print("House-style errors:", file=sys.stderr)
        report(errors, sys.stderr)
        return 1
    print(f"prose_check: {n_files} file(s), no errors" + (f", {len(warns)} warning(s)" if warns else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
