# Zensical readiness

A running record of what stands between NCAR/HPC-Docs and a Zensical build.
Material for MkDocs reaches end of life on 2027-05-05; Zensical reads
`mkdocs.yml` but rebuilds its plugins and templates its own way. The nightly
canary (`.github/workflows/canary.yml`) attempts `zensical build` and keeps
the log as an artifact.

## 2026-12-04: Zensical 0.1.5 against upstream main (fc5859b)

| Finding | Effect | Fix |
|---|---|---|
| `docs/contributing.md` duplicates `docs/contributing/index.md`, and both map to `contributing/index.html` | **build aborts** ("page destination has multiple owners") | delete `docs/contributing.md` (it is not in the nav); a small upstream PR |
| Forked theme partials (`themes/NCAR_primary/partials/nav.html`, `nav-item.html`, `main.html`) | builds, but the **left navigation sidebar is missing** and the header loses its NCAR blue (white logo on white) | port the overrides to Zensical's templates, or drop them for its `classic` variant plus CSS |
| 3 links to `conda.md#the-ncar-python-library` | warning, both engines | fix the anchor upstream |
| `open-in-new-tab`, `mkdocs-jupyter` plugins | silently ignored by Zensical | `{:target="_blank"}` where it matters; no notebooks exist, so drop jupyter |

With `contributing.md` removed, Zensical builds the whole site in about 7 s
(MkDocs: about 17 s). Content, admonitions, tabs and snippets render.
Screenshots: `make shot` against `build/zensical/site` (see the canary log for
how it was built).
