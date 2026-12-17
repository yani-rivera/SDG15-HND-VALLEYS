# SDG15-HND-VALLEYS v0.12.12 — Green calendar, change maps, honest gaps

**Type: partial UPDATE** — merge these files into your current v0.12.11 project.
Merge **after** the running Landsat download has finished.

## New
- **Green calendar** (`scripts/veg_calendar.py`): for monthly runs, a years × months grid of the
  valley-floor median (greenness and moisture, one row of panels per sensor), laid out like the rain
  calendar so the two can be read square by square. Empty = no clear view that month; dot = low
  clear-sky coverage; diamond = month not finished yet. Storms are outlined, longer events are bars,
  as on the rain calendar. Output: `vegetation_calendar_<area>.png`.
- **Change maps** (`scripts/veg_change.py`), switched on with `vegetation.change_maps: [[m08, m09]]`:
  for every year where both months exist, greenness of the later month minus the earlier one, on the
  valley floor only:
  - one GeoTIFF per year (`vegetation_change_<area>_<sensor>_<year>_m08_m09.tif`) to open in QGIS next
    to the ICF land-use map;
  - `vegetation_change_valley.csv`: median change and the share of the floor that browned or greened by
    more than `vegetation.change_threshold` (default 0.1);
  - a poster, one small map per year (`vegetation_change_<area>_m08_m09.png`).
  Reading them: browning everywhere → dry spell; straight-edged blocks in crop areas → harvest or
  ploughing; low ground along rivers → standing water; scattered patches → leftover clouds.
  At 10 m each GeoTIFF can be tens of MB.
- **Year lists:** `vegetation.years: [first, last]` is still a range; three or more values (or one
  year) are exactly those years, e.g. `[2019, 2020, 2026]`.

## Fixed
- **Lines no longer bridge missing months or years** on the vegetation posters (monthly and seasonal):
  a month with no clear view is a gap.
- **Months not finished yet** (like December 2026 today) are flagged `incomplete` in the CSV and drawn as
  a diamond. Their cached composite was made from part of the month, so it is **rebuilt automatically**
  the first time you run after the month ends. `vegetation.incomplete_seasons: skip` leaves them out instead.
- **Short configs no longer crash at the poster step:** if `render.background`, `title_color`, `formats`
  or `dpi` are missing, the posters use the cream paper (#f3ecdd), ink (#2b2620), png and 200 dpi
  (new `scripts/poster_style.py`).
- **`project:` written as plain text** (e.g. `project: SDG15-HND-VALLEYS`) no longer stops the run at
  provenance; the project version is then recorded as "unknown" (the release version still comes from VERSION).
- Memory: a monthly run now keeps in memory only the seasons it needs for the swing and change maps.

## Files in this update (over v0.12.11)
New: `scripts/veg_calendar.py`, `scripts/veg_change.py`, `scripts/poster_style.py`,
`tests/smoke_v0_12_12.py`, `RELEASE_NOTES_v0.12.12.md`
Changed: `scripts/vegetation.py`, `scripts/veg_poster.py`, `scripts/rain_poster.py`,
`scripts/land_use_change_poster.py`, `scripts/methane_poster.py`, `scripts/run_series.py`, `scripts/run.py`,
`scripts/tanaka_pipeline/provenance.py`, `config/vegetation_example.yaml`, `VERSION`
Not shipped (so your full files are kept): `CHANGELOG.md`, `README.md` — paste the sections below.

Test: `MPLBACKEND=Agg python tests/smoke_v0_12_12.py` (all 12 smoke tests pass).

## To draw the ten-year calendar and the August → September maps (no download)
In `config_JCAT_monthly.yaml`:
```yaml
vegetation:
  series: [sentinel2]
  years: [2017, 2026]
  change_maps: [[m08, m09]]
```
Then the usual monthly command. Every month comes from the cache.
(Don't put `landsat` in `series` with 2017–2026: Landsat monthly for 2017–2022 is not cached and would download.)

## Changelog entry (paste at the top of CHANGELOG.md)
```
# v0.12.12 — Green calendar, change maps, honest gaps

- Green calendar: years × months grid of the floor median (NDVI, NDMI) for monthly runs, laid out like the rain calendar.
- Change maps (vegetation.change_maps, e.g. [[m08, m09]]): GeoTIFF per year, vegetation_change_valley.csv, poster.
- vegetation.years accepts an explicit list of three or more years.
- Lines break at missing months/years; unfinished months are flagged and their composites rebuilt once the month ends.
- Posters fall back to default colours, formats and dpi; project as plain text no longer stops provenance.
```

## README section (paste under the vegetation section)
```
### Monthly series: green calendar and change maps (v0.12.12)
A monthly run (every season one month, m01–m12) draws the year-round curves and a green calendar
(years × months, like the rain calendar). Add `change_maps: [[m08, m09]]` to get one greenness-change map
per year (GeoTIFF + CSV + poster). `years` takes a range [first, last] or an explicit list of three or more
years. Months not finished yet are flagged and rebuilt automatically once they end.
```
