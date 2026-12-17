# SDG15-HND-VALLEYS v0.12.11 — Signature on the chart posters

**Type: partial UPDATE** — merge these files into your current v0.12.10 project.

The `render.signature` block (logo + name) was read only by the Tanaka map, so the vegetation, rain,
land-use change and methane posters were unsigned. They now carry it too.

- New `scripts/poster_sign.py`: adds a thin strip at the bottom of each chart poster and draws the
  logo with the signature line beside it. The panels move up by the strip's height, so the signature
  never covers a chart or the footer text. The logo is sized in inches, so it is the same size at any dpi.
- Same settings as the Tanaka map (`render.signature`): `text`, `logo`, `logo_height_in`,
  `logo_tint` (`auto` = the poster's text colour, for a one-colour logo), `opacity`, `show`.
  `corner: bottom-left` puts it on the left; any other corner puts it on the right.
- `text`: if not given, it comes from `CITATION.cff` in the project root ("Map: <author> · ORCID <id>").
  Without either, only the logo is drawn. Example:
  `text: "Yanira A Rivera · ORCID 0000-0003-3309-5256"`
- Monthly vegetation poster: the events list is wrapped, one line per event, and the footer grows to fit (it was one long line, cut off at both edges).
- `run_series.py` now loads the signature settings too, and stops with a clear message if the logo
  file is missing or is not a PNG.

## Files in this update (over v0.12.10)
Changed: `scripts/veg_poster.py`, `scripts/rain_poster.py`, `scripts/land_use_change_poster.py`,
`scripts/methane_poster.py`, `scripts/run_series.py`, `VERSION`
Changelog: paste the v0.12.11 entry below at the top of your `CHANGELOG.md` (not shipped, so your full history is kept).
New: `scripts/poster_sign.py`, `tests/smoke_signature.py`, `RELEASE_NOTES_v0.12.11.md`

No change to any number. Merge after the running download has finished, then rerun `run_series.py`
(everything comes from the cache) to redraw the signed posters.
Test: `MPLBACKEND=Agg python tests/smoke_signature.py`

## Changelog entry (paste at the top of CHANGELOG.md)
```
# v0.12.11 — Signature on the chart posters

- `render.signature` (logo + name) now also signs the vegetation, rain, land-use change and methane posters, in a strip added under each poster so it never covers a chart or the footer (new `scripts/poster_sign.py`). Same settings as the Tanaka map; `run_series.py` loads them too.
- Monthly vegetation poster: events listed one per line in a footer sized to fit (the single line was cut off).
```
