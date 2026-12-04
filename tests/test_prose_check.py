import json
import subprocess
import sys
import unittest

from helpers import WB_ROOT, DocsRepo
import prose_check as pc

SCRIPT = str(WB_ROOT / "scripts" / "prose_check.py")


class BritishSpelling(unittest.TestCase):
    def hits(self, text):
        repo = DocsRepo({"docs/a.md": text})
        try:
            return [repr(h.text) for h in pc.check([str(repo.path / "docs/a.md")], False, False,
                                                   only={"spelling"})]
        finally:
            repo.cleanup()

    def test_flags_common_forms(self):
        found = self.hits("The colour is grey whilst we organise and prioritised jobs.\n")
        self.assertEqual(found, ["'colour'", "'grey'", "'whilst'", "'organise'", "'prioritised'"])

    def test_code_urls_and_html_are_not_prose(self):
        text = (
            "Use `colour` here and [a link](https://x.org/colour) and <img alt=\"colour\">.\n"
            "```bash\necho colour\n```\n"
        )
        self.assertEqual(self.hits(text), [])

    def test_prose_ok_marker_and_allowlist(self):
        text = (
            "Whilst quoted. <!-- prose-ok -->\n"
            "Data from the European Centre for Medium-Range Weather Forecasts.\n"
        )
        self.assertEqual(self.hits(text), [])

    def test_american_forms_pass(self):
        self.assertEqual(self.hits("Color, gray, organize, center, behavior, modeling.\n"), [])


class ChangedLinesOnly(unittest.TestCase):
    def test_legacy_lines_are_not_judged(self):
        repo = DocsRepo({"docs/a.md": "Shared amongst users.\n"})
        try:
            repo.commit({"docs/a.md": "Shared amongst users.\nWe organise jobs.\n"})
            hits = pc.check([str(repo.path / "docs/a.md")], True, False)
            self.assertEqual([(h.line, h.text) for h in hits], [(2, "organise")])
        finally:
            repo.cleanup()

    def test_untracked_file_is_all_new(self):
        repo = DocsRepo({"docs/a.md": "ok\n"})
        try:
            repo.write({"docs/new.md": "The colour.\n"})
            hits = pc.check([str(repo.path / "docs/new.md")], True, False)
            self.assertEqual(len(hits), 1)
        finally:
            repo.cleanup()


class HookMode(unittest.TestCase):
    def run_hook(self, path):
        event = json.dumps({"tool_name": "Edit", "tool_input": {"file_path": path}})
        return subprocess.run([sys.executable, SCRIPT, "--hook"], input=event,
                              capture_output=True, text=True)

    def test_hook_blocks_with_exit_2(self):
        repo = DocsRepo({"docs/a.md": "ok\n"})
        try:
            repo.write({"docs/a.md": "ok\nThe colour.\n"})
            r = self.run_hook(str(repo.path / "docs/a.md"))
            self.assertEqual(r.returncode, 2)
            self.assertIn("colour", r.stderr)
        finally:
            repo.cleanup()

    def test_hook_ignores_non_markdown(self):
        r = self.run_hook(str(WB_ROOT / "Makefile"))
        self.assertEqual(r.returncode, 0)


class StyleRules(unittest.TestCase):
    def hits(self, text, only=None):
        repo = DocsRepo({"docs/a.md": text})
        try:
            return [(h.rule, h.level, h.text) for h in
                    pc.check([str(repo.path / "docs/a.md")], False, False, only=only)]
        finally:
            repo.cleanup()

    def test_slop_is_an_error(self):
        found = self.hits("Let's delve into this robust tool \u2014 it is seamless.\n")
        self.assertEqual([r for r, lvl, _ in found if lvl == "error"],
                         ["slop-word", "slop-word", "slop-word", "slop-frame", "em-dash"])

    def test_code_and_markers_are_not_prose(self):
        text = ('!!! danger "Don\'t run `sudo` here!"\n'
                "    Run `robust --seamless` and see [docs](https://x.org/leverage).\n"
                "```\nlet's delve\n```\n")
        self.assertEqual(self.hits(text), [])

    def test_heading_rules(self):
        text = ("# Submitting Batch Jobs On Derecho\n"
                "## Key Points:\n"
                "## **Bold heading**\n"
                "## Using Globus with Campaign Storage\n")
        rules = [r for r, _, _ in self.hits(text)]
        self.assertEqual(rules.count("heading-case"), 1)  # proper nouns spare the last heading
        self.assertIn("key-points-heading", rules)
        self.assertIn("heading-punctuation", rules)
        self.assertIn("heading-bold", rules)

    def test_page_capitalized_words_count_as_proper_nouns(self):
        text = "# Using Frobnicator Services\nYou can run the Frobnicator and the Services tool.\n"
        self.assertEqual(self.hits(text, only={"heading-case"}), [])

    def test_house_terms(self):
        found = self.hits("Send an e-mail about your jobscript and core hours.\n")
        self.assertEqual([t for _, _, t in found], ["e-mail", "jobscript", "core hours"])

    def test_house_usage_is_not_flagged(self):
        text = ("Please log in to Derecho. For example, use a job script, the login node, "
                "core-hours, and email. Note that PBS runs it.\n")
        self.assertEqual(self.hits(text), [])


class Introduced(unittest.TestCase):
    def test_edit_keeping_old_wording_is_not_reported(self):
        repo = DocsRepo({"docs/a.md": "This robust tool runs.\n"})
        try:
            repo.write({"docs/a.md": "This robust tool runs fast.\nA seamless one.\n"})
            hits = pc.check([str(repo.path / "docs/a.md")], True, False)
            self.assertEqual([(h.line, h.text) for h in hits], [(2, "seamless")])
        finally:
            repo.cleanup()

    def test_second_copy_of_old_phrase_is_reported(self):
        repo = DocsRepo({"docs/a.md": "A robust tool.\n"})
        try:
            repo.write({"docs/a.md": "A robust tool and a robust plan.\n"})
            hits = pc.check([str(repo.path / "docs/a.md")], True, False)
            self.assertEqual([h.text for h in hits], ["robust"])
        finally:
            repo.cleanup()


class HookWarnings(unittest.TestCase):
    def test_warnings_go_back_as_context_without_blocking(self):
        repo = DocsRepo({"docs/a.md": "ok\n"})
        try:
            repo.write({"docs/a.md": "ok\nSimply send an e-mail.\n"})
            event = json.dumps({"tool_name": "Edit", "tool_input": {"file_path": str(repo.path / "docs/a.md")}})
            r = subprocess.run([sys.executable, SCRIPT, "--hook"], input=event, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
            self.assertIn("e-mail", ctx)
            self.assertIn("Simply", ctx)
        finally:
            repo.cleanup()


if __name__ == "__main__":
    unittest.main()
