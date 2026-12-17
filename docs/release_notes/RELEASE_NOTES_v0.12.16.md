# SDG15-HND-VALLEYS v0.12.16 — Correct "How to cite"

**Type: partial UPDATE** — merge these files into your v0.12.15 project.

The run report and the viewer said "the author (2026). Illuminated contour pipeline (version 1.4.4)": the
project had no `CITATION.cff`, so they fell back to the Tanaka map engine's name and internal version.

- **New `CITATION.cff`** in the project root: Yanira A Rivera, ORCID 0000-0003-3309-5256, title
  "SDG15-HND-VALLEYS: an inventory of Honduran valleys, their type and use". Add `doi`, `repository-code` and the
  code `license` when you have them (commented lines in the file).
- **Version from `VERSION`**: "How to cite" now gives the release that ran, so it cannot go stale.
- Without a CITATION.cff, the title falls back to `project.id` from the config, not to the engine.
- The signature's default text also comes from CITATION.cff ("Map: Yanira A Rivera · ORCID …"), so
  `render.signature.text` becomes optional.
- Test: `python tests/smoke_citation.py`.

## Files in this update (over v0.12.15)
New: `CITATION.cff`, `tests/smoke_citation.py`, `docs/release_notes/RELEASE_NOTES_v0.12.16.md`
Changed: `scripts/tanaka_pipeline/report.py`, `scripts/tanaka_pipeline/web.py`, `CHANGELOG.md`, `VERSION`
