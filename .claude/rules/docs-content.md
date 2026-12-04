---
paths:
  - "hpc-docs/docs/**"
  - "hpc-docs/mkdocs.yml"
  - "worktrees/*/docs/**"
  - "worktrees/*/mkdocs.yml"
---

# Writing NCAR HPC-Docs pages

Loaded with docs pages and `mkdocs.yml`. These conventions come from the
upstream tree. When a convention here and the tree disagree, follow the tree
and tell Ben.

## 1. Structure

- The nav in `mkdocs.yml` is explicit. **Every new page needs a `nav:`
  entry**: upstream sets `validation.nav.omitted_files: ignore`, so only
  `make check` (navcheck) catches a missing one. Section landing pages are
  `index.md` (`navigation.indexes`).
- Moving or renaming a page needs a `redirects:` entry (`redirect_maps`,
  old path to new path) so external links survive.
- Images and PDFs go in the nearest `media/` directory (most sections have
  one; `docs/media/` is the top-level fallback). Reference them by relative path.
- Front matter is rare. `short_title:` sets the browser `<title>` (the theme
  reads it), and `render_macros: false` turns macros off for a page.

## 2. Syntax in use

- Admonitions: `!!! note "Title"` (also `tip`, `info`, `warning`, `danger`,
  `example`), with the body indented four spaces. Collapsible: `??? note "Title"`.
- Content tabs: `=== "Derecho"` blocks (with `content.tabs.link`, tabs with the
  same label switch together across a page).
- Snippets: `--8<-- "docs/pbs/job-scripts/....md"`. Paths are from the repo
  root, and a few pull remote URLs at build time. Files used only as snippets
  need no nav entry.
- Macros: `{{ next_chap_deadline }}` and `{{ next_nsc_deadline }}` come from
  `extra:` in `mkdocs.yml`. Literal `{{ }}` or `{% %}` in a page (Helm, Jinja,
  shell examples) needs `{% raw %}...{% endraw %}` or `render_macros: false`.
- Code blocks: fence with a language. The tree uses `bash` and `sh` for
  commands and scripts, `pre` for terminal output or mixed prompt and output,
  and `yaml` and `python`.
- Tables can use `{: colspan=N}` and `{: rowspan=N}` (attr_list). Keep them rare.
- Google Slides embeds follow one house snippet. `scripts/deck-embed.sh`
  prints it, so don't hand-write it.

## 3. Don't

- Don't hand-edit `compute-systems/*/…-modules-list.md`: upstream's
  `make derecho_modules_list` and `make casper_modules_list` regenerate them
  over SSH.
- Don't touch `theme.yml` (it must stay a symlink to `themes/NCAR_primary.yml`;
  CI enforces it) or the `themes/` submodule pointer, unless the PR is about the theme.
- Don't add plugins, theme overrides, or custom JS/CSS without flagging it to
  Ben. Each one makes the Zensical migration harder.
- Don't reflow or restyle text you aren't changing. Diffs stay small and reviewable.

## 4. Voice

The house style is in `docs-style.md`, which loads with this file. In
short: second person, imperatives, present tense, sentence-case headings,
American spelling, and no slop. Name the system (Derecho, Casper) rather
than "the cluster". Spell out an acronym on first use in a page.
