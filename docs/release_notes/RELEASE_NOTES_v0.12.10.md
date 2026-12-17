# SDG15-HND-VALLEYS v0.12.10 — Event layout on the posters

- Vegetation poster: event labels stacked in rows so they never overlap each other or the panel titles; more space between panel rows; the footer (legend, notes, one line per event with its source) is sized to its content and never cut off.
- Rain poster: storms (≤ 3 months) outlined on the calendar; longer events (El Niño, Patuca III filling) drawn as coloured bars beside the calendar instead of outlining every month; the long-axis panels are shaded without labels, and the events are listed in the footer.

## Files in this update (over v0.12.9)
Changed: `scripts/events.py`, `scripts/veg_poster.py`, `scripts/rain_poster.py`, `CHANGELOG.md`, `VERSION`
New: `RELEASE_NOTES_v0.12.10.md`

No change to any number. Rerun `run_series.py` (everything comes from the cache) to redraw the posters.
