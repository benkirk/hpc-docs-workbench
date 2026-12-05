#!/usr/bin/env python3
"""Consistency detectors for NCAR HPC-Docs: leads, not verdicts.

Every hit is printed as `file:line: [detector] message` for an agent (or a
person) to read in context before reporting it. Standard library only.

  sweep.py [--repo DIR] [--changed] [--base REF] [--area SUBPATH]
           [--only a,b] [--json] [--markdown]

  --repo     the docs checkout (default: hpc-docs/)
  --changed  judge only what DIR's branch changes relative to --base
             (default: merge-base with origin/main); enables `removed`
  --area     limit whole-tree detectors to docs/<SUBPATH>

Detectors: anchors removed inbound facts dates modules retired copies
Data: etc/facts.toml (fact registry), etc/retired.txt (retired patterns).
"""
import argparse
import datetime as dt
import fnmatch
import json
import os
import re
import subprocess
import sys
import tomllib
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mdscan import OPEN, fence_flags, snippet_targets  # noqa: E402

WB_ROOT = Path(__file__).resolve().parent.parent
FACTS_PATH = WB_ROOT / "etc" / "facts.toml"
RETIRED_PATH = WB_ROOT / "etc" / "retired.txt"
SNAPSHOT_ROOT = WB_ROOT / "build" / "hpc"  # make hpc-snapshot
DETECTORS = ["anchors", "removed", "inbound", "facts", "dates", "modules", "retired", "copies"]
TODAY = dt.date.today()

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
ATTR_ID = re.compile(r"\{[^}]*#([\w-]+)[^}]*\}\s*$")
HTML_ID = re.compile(r"""<[^>]+\b(?:id|name)=["']([^"']+)["']""")
MD_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HTML_HREF = re.compile(r"""href=["']([^"']+)["']""")
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20,
         "thirty": 30, "sixty": 60, "ninety": 90}


# --------------------------------------------------------------------------
# Corpus
# --------------------------------------------------------------------------

def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True).stdout


class Corpus:
    """The tracked (and untracked, unignored) Markdown pages of a docs checkout."""

    def __init__(self, repo, ref=None):
        """The working tree, or with `ref` the tree of that commit."""
        self.repo = Path(repo).resolve()
        self.ref = ref
        if ref:
            names = git(self.repo, "ls-tree", "-r", "--name-only", ref, "docs").split()
            self.pages = sorted(n for n in names if n.endswith(".md"))
        else:
            names = git(self.repo, "ls-files", "docs").split()
            names += git(self.repo, "ls-files", "--others", "--exclude-standard", "docs").split()
            self.pages = sorted({n for n in names if n.endswith(".md") and (self.repo / n).exists()})
        self._text = {}

    def text(self, page):
        if page not in self._text:
            try:
                if self.ref:
                    self._text[page] = git(self.repo, "show", f"{self.ref}:{page}")
                else:
                    self._text[page] = (self.repo / page).read_text(encoding="utf-8")
            except (UnicodeDecodeError, FileNotFoundError):
                self._text[page] = ""
        return self._text[page]

    def lines(self, page, code=True):
        """(n, line, in_fence) for each line; code=False skips fenced lines.
        Fence delimiter lines themselves are skipped."""
        lines = self.text(page).splitlines()
        for n, (line, fenced) in enumerate(zip(lines, fence_flags(lines)), 1):
            if fenced and (not code or OPEN.match(line) or not line.strip()
                           or set(line.strip()) <= {"`", "~"}):
                continue
            yield n, line, fenced

    def config(self):
        if self.ref:
            return git(self.repo, "show", f"{self.ref}:mkdocs.yml")
        p = self.repo / "mkdocs.yml"
        return p.read_text(encoding="utf-8") if p.exists() else ""


def slugify(value):
    """python-markdown toc's default slugify (what mkdocs uses)."""
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^\w\s-]", "", value).strip().lower()
    return re.sub(r"[-\s]+", "-", value)


def heading_text(raw):
    raw = ATTR_ID.sub("", raw)
    raw = re.sub(r"`([^`]*)`", r"\1", raw)
    raw = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", raw)
    raw = re.sub(r"<[^>]+>", "", raw)
    return raw.replace("*", "")


def anchors_of(corpus, page, _depth=0):
    """Ids a page renders: heading slugs (with toc's _1 suffixes for
    repeats), {#id} attributes, HTML id/name, and those of snippets it
    includes."""
    ids, seen = set(), defaultdict(int)
    for _, line, in_fence in corpus.lines(page):
        if not in_fence and _depth < 3:
            for t in snippet_targets(line):
                if t in corpus.pages or t.startswith("docs/"):
                    ids |= anchors_of(corpus, t, _depth + 1)
        if in_fence:
            continue
        m = HEADING.match(line)
        if m:
            explicit = ATTR_ID.search(m.group(2))
            if explicit:
                ids.add(explicit.group(1))
            slug = slugify(heading_text(m.group(2)))
            ids.add(slug if seen[slug] == 0 else f"{slug}_{seen[slug]}")
            seen[slug] += 1
        for hid in HTML_ID.findall(line):
            ids.add(hid)
        for aid in re.findall(r"\{[^}]*#([\w-]+)[^}]*\}", line):
            ids.add(aid)
    return ids


def resolve(page, target):
    """Docs-relative path a link target points at, or None if external."""
    if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith("//"):
        return None
    path = target.split("#", 1)[0].split("?", 1)[0]
    if not path:
        return page
    base = Path(page).parent
    resolved = os.path.normpath(base / path) if not path.startswith("/") else os.path.normpath("docs" + path)
    return resolved


def links_of(corpus, page):
    """(n, target) for Markdown and HTML links outside code."""
    for n, line, in_fence in corpus.lines(page):
        if in_fence:
            continue
        line = re.sub(r"`[^`]*`", "", line)
        for t in MD_LINK.findall(line) + HTML_HREF.findall(line):
            yield n, t


# --------------------------------------------------------------------------
# Scope (--changed)
# --------------------------------------------------------------------------

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class Scope:
    def __init__(self, repo, base):
        self.repo = repo
        self.base = base
        names = git(repo, "diff", "--name-status", base, "--", "docs", "mkdocs.yml").splitlines()
        self.added_pages, self.changed_pages = set(), set()
        for row in names:
            parts = row.split("\t")
            status, path = parts[0], parts[-1]
            if status.startswith(("A", "R", "C")):
                self.added_pages.add(path)
            self.changed_pages.add(path)
        for u in git(repo, "ls-files", "--others", "--exclude-standard", "docs").split():
            self.added_pages.add(u)
            self.changed_pages.add(u)
        self.added_lines, self.removed_text, self.added_text = defaultdict(set), [], []
        diff = git(repo, "diff", "-U0", base, "--", "docs", "mkdocs.yml")
        cur = None
        new_n = 0
        for line in diff.splitlines():
            if line.startswith("+++ "):
                cur = line[6:] if line.startswith("+++ b/") else None
            elif m := HUNK.match(line):
                new_n = int(m.group(3))
            elif line.startswith("-") and not line.startswith("---"):
                self.removed_text.append((cur, line[1:]))
            elif line.startswith("+") and not line.startswith("+++"):
                if cur:
                    self.added_lines[cur].add(new_n)
                self.added_text.append(line[1:])
                new_n += 1
        for u in git(repo, "ls-files", "--others", "--exclude-standard", "docs").split():
            n = len((Path(repo) / u).read_text(encoding="utf-8", errors="ignore").splitlines())
            self.added_lines[u] = set(range(1, n + 1))

    def keep(self, page, n):
        return n in self.added_lines.get(page, ())


# --------------------------------------------------------------------------
# Detectors
# --------------------------------------------------------------------------

class Hits(list):
    def add(self, page, n, det, msg):
        self.append({"file": page, "line": n, "detector": det, "message": msg})


def det_anchors(c, scope, pages, hits):
    """Links to page.md#slug (or #slug) whose heading does not exist."""
    cache = {}
    # A renamed heading breaks links from unchanged pages, so scan them all.
    for page in (c.pages if scope else pages):
        for n, t in links_of(c, page):
            if "#" not in t:
                continue
            target = resolve(page, t)
            if target is None:
                continue
            frag = t.split("#", 1)[1]
            if not frag or not target.endswith(".md"):
                continue
            if target not in cache:
                cache[target] = anchors_of(c, target) if target in c.pages else None
            ids = cache[target]
            if ids is None or frag in ids:
                continue
            if scope and not (scope.keep(page, n) or target in scope.changed_pages):
                continue
            hits.add(page, n, "anchors", f"#{frag} not found in {target}")


TOKEN_RES = [
    ("host", re.compile(r"\b(?:[a-z0-9-]+\.)+(?:ucar\.edu|org|com|gov|io|net)\b", re.I)),
    ("path", re.compile(r"/glade/[\w./${}-]+")),
    ("module", re.compile(r"\b[a-z][\w-]*/\d[\w.-]*\b")),
    ("flag", re.compile(r"(?<![\w-])--[a-z][\w-]{2,}")),
]


def det_removed(c, scope, pages, hits):
    """Distinctive tokens and heading slugs a branch removed that still appear elsewhere."""
    added = "\n".join(scope.added_text)
    tokens = defaultdict(set)
    for src, line in scope.removed_text:
        m = HEADING.match(line)
        if m:
            slug = slugify(heading_text(m.group(2)))
            if slug and not any(slugify(heading_text(h.group(2))) == slug
                                for h in map(HEADING.match, scope.added_text) if h):
                tokens[("heading", "#" + slug)].add(src)
        for kind, rx in TOKEN_RES:
            for tok in rx.findall(line):
                tok = tok.rstrip(".,;:)")
                if tok and tok not in added:
                    tokens[(kind, tok)].add(src)
    for (kind, tok), srcs in sorted(tokens.items()):
        for page in c.pages:
            for n, line, _ in c.lines(page):
                if tok in line:
                    hits.add(page, n, "removed",
                             f"{kind} {tok!r} was removed in {', '.join(sorted(s for s in srcs if s))} but still appears here")


def det_inbound(c, scope, pages, hits):
    """Pages no other page links to (the nav alone is not discovery from content)."""
    inbound = defaultdict(int)
    for page in c.pages:
        for _, t in links_of(c, page):
            target = resolve(page, t)
            if target and target != page:
                inbound[target] += 1
                if target.endswith("/"):
                    inbound[target + "index.md"] += 1
    config = c.config()
    candidates = sorted(scope.added_pages) if scope else pages
    snippets = "\n".join(c.text(p) for p in c.pages if "--8<--" in c.text(p))
    for page in candidates:
        if not page.endswith(".md") or page not in c.pages or inbound[page]:
            continue
        if page in snippets:
            continue
        rel = page[len("docs/"):]
        where = "in the nav only" if rel in config else "not in the nav either"
        # Whole tree: only pages nothing reaches (not linked, not in the nav).
        # Changed scope: any new page that no other page links to.
        if scope or rel not in config:
            hits.add(page, 1, "inbound", f"no other page links here ({where})")


def norm_value(v):
    v = v.strip().lower().replace(",", "")
    if v in WORDS:
        return float(WORDS[v])
    try:
        return float(v)
    except ValueError:
        return v


def det_facts(c, scope, pages, hits):
    """Statements that disagree with each other or with etc/facts.toml."""
    path = FACTS_PATH
    if not path.exists():
        return
    facts = tomllib.loads(path.read_text(encoding="utf-8")).get("fact", [])
    for f in facts:
        rxs = [re.compile(p) for p in f.get("patterns", [])]
        globs = f.get("paths", ["docs/**"])
        stated = []
        for page in c.pages:
            if not any(fnmatch.fnmatch(page, g) for g in globs):
                continue
            for n, line, _ in c.lines(page):
                for rx in rxs:
                    for m in rx.finditer(line):
                        stated.append((page, n, m.group("v")))
        if not stated:
            continue
        if len(pages) < len(c.pages) and not scope and not {p for p, _, _ in stated} & set(pages):
            continue  # --area: only facts stated somewhere in the area
        want = norm_value(str(f["value"]))
        confirmed = f.get("status") == "confirmed"
        values = {norm_value(v) for _, _, v in stated}
        if not confirmed and len(values) <= 1:
            continue
        for page, n, v in stated:
            if norm_value(v) == want:
                continue
            if scope and not scope.keep(page, n):
                continue
            agree = [f"{p}:{k}" for p, k, w in stated if norm_value(w) == want][:3]
            if confirmed:
                msg = f"{f['id']}: states {v!r}; registry says {f['value']!r} (confirmed)"
            else:
                msg = (f"{f['id']}: states {v!r}, but {f['value']!r} at {', '.join(agree) or f['source']}"
                       " (registry unconfirmed: which is right?)")
            hits.add(page, n, "facts", msg)


MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE = re.compile(rf"\b({MONTHS})\.?\s+(\d{{1,2}}),?\s+(\d{{4}})\b")
FUTURE = re.compile(r"\b(will|upcoming|next|soon|scheduled|planned|expected to)\b", re.I)


def parse_date(m):
    try:
        return dt.datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%B %d %Y").date()
    except ValueError:
        return None


def det_dates(c, scope, pages, hits):
    """extra: dates in the past, and past dates in future-tense sentences."""
    in_extra = False
    for n, line in enumerate(c.config().splitlines(), 1):
        if re.match(r"^extra:\s*$", line):
            in_extra = True
            continue
        if in_extra and re.match(r"^\S", line):
            in_extra = False
        if in_extra and (m := DATE.search(line)) and (d := parse_date(m)) and d < TODAY:
            key = line.split(":", 1)[0].strip()
            users = [p for p in c.pages if "{{ " + key in c.text(p) or "{{" + key in c.text(p)]
            if scope and "mkdocs.yml" not in scope.changed_pages and not set(users) & scope.changed_pages:
                continue
            if not scope and len(pages) < len(c.pages) and not set(users) & set(pages):
                continue  # --area: only deadlines a page in the area renders
            hits.add("mkdocs.yml", n, "dates",
                     f"extra.{key} is {d.isoformat()}, in the past; rendered on {len(users)} page(s)")
    for page in pages:
        for n, line, in_fence in c.lines(page, code=False):
            for m in DATE.finditer(line):
                d = parse_date(m)
                if d and d < TODAY and FUTURE.search(line):
                    if scope and not scope.keep(page, n):
                        continue
                    hits.add(page, n, "dates", f"{m.group(0)} is past, in a future-tense sentence")


MODLINE = re.compile(r"\bmodule\s+(?:load|add|swap|switch)\s+(.+)")


def live_modules(system):
    """(snapshot date, {name/version}) from build/hpc/<system>/latest, or None."""
    d = SNAPSHOT_ROOT / system / "latest"
    f = d / "modules-spider.txt"
    if not f.is_file():
        return None
    mods = {s.strip() for s in f.read_text(encoding="utf-8").splitlines() if "/" in s}
    return (d.resolve().name, mods) if mods else None


def det_modules(c, scope, pages, hits):
    """module load name/ver absent from the machine (live snapshot) or the generated module lists."""
    live = {s: v for s in ("derecho", "casper") if (v := live_modules(s))}
    lists = {}
    for system in ("derecho", "casper"):
        p = f"docs/compute-systems/{system}/{system}-modules-list.md"
        if p in c.pages:
            lists[system] = c.text(p)
            age = git(c.repo, "log", "-1", "--format=%cs", "--", p).strip()
            if age:
                days = (TODAY - dt.date.fromisoformat(age)).days
                if days > 180 and not scope and len(pages) == len(c.pages):
                    hits.add(p, 1, "modules", f"generated list last updated {age} ({days} days ago): regenerate with make modules-list")
    if not lists and not live:
        return
    for page in pages:
        if page.endswith("-modules-list.md"):
            continue
        system = "casper" if "/casper/" in page or "casper" in Path(page).name else \
                 "derecho" if "/derecho/" in page or "derecho" in Path(page).name else None
        for n, line, _ in c.lines(page):
            m = MODLINE.search(line)
            if not m:
                continue
            if scope and not scope.keep(page, n):
                continue
            for tok in re.findall(r"\b([a-z][\w-]*)/(\d[\w.-]*)", m.group(1)):
                name, ver = tok
                ver = ver.rstrip(".,;")
                spec = f"{name}/{ver}"
                where = system or "derecho or casper"
                pool = [lists[system]] if system in lists else list(lists.values())
                in_list = any(re.search(rf"(?<![\w/.-]){re.escape(spec)}(?![\w.-])", t) for t in pool)
                # The machine itself outranks the docs' copy of its list. A page
                # not tied to one system needs snapshots of both.
                snaps = [live[system]] if system in live else \
                        list(live.values()) if system is None and len(live) == 2 else []
                if snaps:
                    if any(spec in mods for _, mods in snaps):
                        continue
                    also = "; the docs' module list still has it" if in_list else ""
                    hits.add(page, n, "modules", f"{spec} is not on {where} (live snapshot of {snaps[0][0]}){also}")
                    continue
                if in_list:
                    continue
                truncated = any(re.search(rf"^\s*{re.escape(name)}: .*\.\.\.\s*$", t, re.M) for t in pool)
                note = " (the list truncates this module's versions; check `module spider`)" if truncated else ""
                hits.add(page, n, "modules", f"{spec} is not in the {where} module list{note}")


def det_retired(c, scope, pages, hits):
    """References to retired systems and paths, outside history pages."""
    path = RETIRED_PATH
    if not path.exists():
        return
    pats, allow = [], []
    for raw in path.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            continue
        if raw.startswith("allow:"):
            allow.append(raw[len("allow:"):].strip())
        else:
            pats.append(re.compile(raw))
    for page in pages:
        if any(fnmatch.fnmatch(page, a) for a in allow):
            continue
        for n, line, _ in c.lines(page):
            for rx in pats:
                m = rx.search(line)
                if m:
                    if scope and not scope.keep(page, n):
                        continue
                    hits.add(page, n, "retired", f"{m.group(0)!r} refers to a retired system or path")
                    break


def det_copies(c, scope, pages, hits):
    """Page pairs that share many prose lines: copies that may drift."""
    sets = {}
    for page in c.pages:
        s = {re.sub(r"\s+", " ", line.strip().lower()) for _, line, _ in c.lines(page, code=False)}
        sets[page] = {x for x in s if len(x) > 50 and not x.startswith(("|", "<", "!!!", "???", "==="))}
    done = set()
    for a in pages:
        for b in c.pages:
            if a == b or (b, a) in done or not sets.get(a) or not sets.get(b):
                continue
            done.add((a, b))
            shared = len(sets[a] & sets[b])
            ratio = shared / min(len(sets[a]), len(sets[b]))
            if shared >= 8 and ratio >= 0.3:
                if scope and not ({a, b} & scope.changed_pages):
                    continue
                hits.add(a, 1, "copies",
                         f"shares {shared} prose lines ({ratio:.0%}) with {b}: changes to one may need the other")


# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(WB_ROOT / "hpc-docs"))
    ap.add_argument("--changed", action="store_true")
    ap.add_argument("--base")
    ap.add_argument("--area")
    ap.add_argument("--only")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--new-only", action="store_true",
                    help="with --changed: drop leads already present in the base commit's tree")
    ap.add_argument("--fail", action="store_true", help="exit 1 when there are leads")
    a = ap.parse_args()

    c = Corpus(a.repo)
    scope = None
    if a.changed:
        base = a.base or git(c.repo, "merge-base", "HEAD", "origin/main").strip() or "HEAD"
        scope = Scope(c.repo, base)
    pages = c.pages
    if a.area:
        pages = [p for p in pages if p.startswith(f"docs/{a.area.strip('/')}/")]
    if scope:
        pages = [p for p in pages if p in scope.changed_pages] or []
    wanted = a.only.split(",") if a.only else [d for d in DETECTORS if d != "removed" or scope]
    hits = Hits()
    for d in wanted:
        globals()[f"det_{d}"](c, scope, pages, hits)
    if a.new_only and scope:
        base_c, base_hits = Corpus(c.repo, ref=scope.base), Hits()
        for d in wanted:
            if d != "removed":
                globals()[f"det_{d}"](base_c, None, base_c.pages, base_hits)
        known = {(h["file"], h["detector"], h["message"]): h for h in base_hits}
        # Whole-tree leads on the branch, to tell which base leads it resolved.
        now = Hits()
        for d in wanted:
            if d != "removed":
                globals()[f"det_{d}"](c, None, c.pages, now)
        current = {(h["file"], h["detector"], h["message"]) for h in now}
        for key in sorted(set(known) - current):
            h = known[key]
            print(f"resolved: {h['file']}:{h['line']}: [{h['detector']}] {h['message']}", file=sys.stderr)
        hits = Hits(h for h in hits if (h["file"], h["detector"], h["message"]) not in known)

    if a.json:
        json.dump(hits, sys.stdout, indent=1)
        print()
        return 1 if a.fail and hits else 0
    by = defaultdict(list)
    for h in hits:
        by[h["detector"]].append(h)
    if a.markdown:
        head = git(c.repo, "log", "-1", "--format=%h %cs %s").strip()
        print(f"# Consistency sweep\n\n{c.repo.name} at {head}; {len(c.pages)} pages; "
              f"{'changed lines vs ' + scope.base[:9] if scope else 'whole tree'}"
              f"{'; area ' + a.area if a.area else ''}. Leads, not verdicts.\n")
        print("| Detector | Leads |\n|---|---|")
        for d in wanted:
            print(f"| {d} | {len(by[d])} |")
        for d in wanted:
            if by[d]:
                print(f"\n## {d}\n")
                for h in by[d]:
                    print(f"- `{h['file']}:{h['line']}` {h['message']}")
        return 1 if a.fail and hits else 0
    for d in wanted:
        for h in by[d]:
            print(f"{h['file']}:{h['line']}: [{d}] {h['message']}")
    summary = ", ".join(f"{d} {len(by[d])}" for d in wanted)
    print(f"sweep: {summary}", file=sys.stderr)
    return 1 if a.fail and hits else 0


if __name__ == "__main__":
    sys.exit(main())
