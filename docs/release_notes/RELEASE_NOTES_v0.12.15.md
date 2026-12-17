# SDG15-HND-VALLEYS v0.12.15 — Every poster signed, roomier titles

**Type: partial UPDATE** — merge these files into your v0.12.14 project.

- **Signature everywhere:** the spatial grid, ICF land-use (one per year) and scientific-profile posters now carry
  `render.signature` (logo + name) in a strip under the poster, like the Tanaka map and the chart posters.
  Put your name in `render.signature.text`, or only the logo appears.
- **Titles:** more space between the title, the poster name and the place line on the vegetation (seasonal and
  monthly), green calendar and rain posters. The rain poster now shows the place line (e.g. Olancho · Honduras).
- No change to any number or cache. Rerun to redraw (series runs come from the cache; the full run reuses the DEM).
- Test: `MPLBACKEND=Agg python tests/smoke_signature_grid.py`.

## Files in this update (over v0.12.14)
Changed: `scripts/land_use.py`, `scripts/spatial_grid.py`, `scripts/valley_analysis.py`, `scripts/veg_poster.py`,
`scripts/rain_poster.py`, `scripts/veg_calendar.py`, `CHANGELOG.md`, `VERSION`
New: `tests/smoke_signature_grid.py`, `docs/release_notes/RELEASE_NOTES_v0.12.15.md`
