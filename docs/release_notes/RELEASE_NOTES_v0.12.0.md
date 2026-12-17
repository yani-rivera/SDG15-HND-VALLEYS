# SDG15-HND-VALLEYS v0.12.0 — When the rain comes

`workflow.rainfall: true` (see `config/rainfall_example.yaml`). For every month from 1981, the valley-floor rainfall from CHIRPS v3.0 (0.05°, gauges + satellite, public domain, doi:10.15780/G2JQ0P). Only the few pixels over the valley are read from each monthly global file, and each is cached with its source URL.

- `rainfall_monthly_valley.csv`: mm per month (overlap-area-weighted mean of the pixels touching the floor).
- `rainfall_normals.csv`: monthly normals over the baseline (default 1991–2020), with p10 and p90.
- `rainfall_calendar.csv`, one row per complete year: total and % vs normal, **rains start / rains end** (first/last month from March with ≥ `onset_mm`), wettest and driest three months, and the **canícula dip** (mean of Jun and Sep minus mean of Jul and Aug).
- Poster `rainfall_<area>.png`: a year × month rain calendar with start and end markers, "Has the rainy season moved?", and each year vs normal.
- Purpose: choose (or later, vary by year) the vegetation season months from evidence, and separate rain-driven dry seasons from land change.
- Limits: CHIRPS is satellite rainfall corrected with gauges, and Honduras has few gauges. Valley values come from a handful of 5 km pixels. CHIRPS v2.0 ends after 12/2026, so v3.0 is used.
- Test: `tests/smoke_rainfall.py` (synthetic rains whose start moves May → June → July; detected).

## Files in this update (over v0.11.2)
New: `scripts/rainfall.py`, `scripts/rain_poster.py`, `tests/smoke_rainfall.py`, `config/rainfall_example.yaml`, `RELEASE_NOTES_v0.12.0.md`
Changed: `scripts/run.py`, `README.md`, `CHANGELOG.md`, `VERSION`

## Tip
To look at the rain without repeating vegetation downloads, set `vegetation_indicators: false` for that run; everything is cached either way.
