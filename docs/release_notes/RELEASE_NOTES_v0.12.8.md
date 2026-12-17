# SDG15-HND-VALLEYS v0.12.8 — Known events on the posters

- Top-level `events:` list (label, start, end as YYYY or YYYY-MM, kind storm/climate/human, **source required**). Shared by the vegetation and rainfall posters and recorded in their metadata.
- Vegetation (seasonal): events shaded across their years with a label; monthly poster and footers list them with sources.
- Rainfall: event months outlined on the year × month calendar; years shaded on the season and vs-normal panels.
- Example entries (Eta & Iota Nov 2020, El Niño 2015–16 and 2023–24, Patuca III filling) in `config/vegetation_example.yaml`; check dates against the sources before publishing.
- Test: `tests/smoke_events.py`.

## Files in this update (over v0.12.7)
New: `scripts/events.py`, `tests/smoke_events.py`, `RELEASE_NOTES_v0.12.8.md`
Changed: `scripts/vegetation.py`, `scripts/veg_poster.py`, `scripts/rainfall.py`, `scripts/rain_poster.py`, `config/vegetation_example.yaml`, `CHANGELOG.md`, `VERSION`
