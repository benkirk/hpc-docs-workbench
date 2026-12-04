import unittest

import helpers  # noqa: F401  (puts scripts/ on sys.path)

import invariants as inv

OLD = """# Using Globus

Globus is a powerful tool that lets you seamlessly move data. Simply run
`globus transfer` with up to 10 files, as described [here](globus.md#cli).

!!! note "Limits"
    Transfers time out after 24 hours.

## Key Points
```bash
globus login
```
"""


class Invariants(unittest.TestCase):
    def test_rewording_keeps_facts(self):
        new = OLD.replace("is a powerful tool that lets you seamlessly move data. Simply run",
                          "moves data between sites. Run")
        lost, gained = inv.compare(OLD, new)
        self.assertEqual((lost, gained), ({}, {}))

    def test_lost_number_code_link_anchor_and_block(self):
        new = (OLD.replace("up to 10 files", "several files")
                  .replace("`globus transfer`", "the transfer command")
                  .replace("[here](globus.md#cli)", "here")
                  .replace("## Key Points\n", "")
                  .replace('!!! note "Limits"\n    Transfers', "Transfers"))
        lost, _ = inv.compare(OLD, new)
        self.assertEqual(set(lost), {"numbers", "code", "links", "anchors", "blocks"})
        self.assertIn("10 files", lost["numbers"])
        self.assertIn("key-points", lost["anchors"])

    def test_heading_case_change_keeps_anchor(self):
        old = "## Moving Large Files\n"
        lost, gained = inv.compare(old, "## Moving large files\n")
        self.assertEqual((lost, gained), ({}, {}))

    def test_changed_code_block_is_lost_and_gained(self):
        lost, gained = inv.compare(OLD, OLD.replace("globus login", "globus login --no-browser"))
        self.assertEqual(set(lost), {"code"})
        self.assertEqual(set(gained), {"code"})


class Cli(unittest.TestCase):
    def test_unlinked_rename_passes_but_linked_rename_fails(self):
        import subprocess, sys
        from helpers import DocsRepo, WB_ROOT
        repo = DocsRepo({"docs/a.md": "## Old one\n## Linked\n", "docs/b.md": "[x](a.md#linked)\n"})
        script = [sys.executable, str(WB_ROOT / "scripts" / "invariants.py"), "--repo", str(repo.path)]
        try:
            repo.write({"docs/a.md": "## New one\n## Linked\n"})
            r = subprocess.run(script, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("renamed anchors #old-one (no page links to it)", r.stdout)
            repo.write({"docs/a.md": "## New one\n## Relinked\n"})
            r = subprocess.run(script, capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("LOST   anchors  #linked, linked from: docs/b.md:1", r.stdout)
        finally:
            repo.cleanup()


if __name__ == "__main__":
    unittest.main()
