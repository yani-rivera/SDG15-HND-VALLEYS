# SDG15-HND-VALLEYS v0.12.3 — Parallel satellite reads

- `vegetation.workers` (default 4): scenes of a season are read at the same time. Results are identical to one-by-one reading (tested) and the cache key is unchanged, so composites already downloaded are reused.
- Keep `max_items` and `max_cloud` as they are mid-series: they are part of the cache key and of the method, so changing them re-downloads finished years and mixes settings between years.

## Files in this update (over v0.12.2)
Changed: `scripts/veg_composite.py`, `scripts/vegetation.py`, `config/vegetation_example.yaml`, `CHANGELOG.md`, `VERSION`
New: `RELEASE_NOTES_v0.12.3.md`

If your connection struggles with 4, set `workers: 2`.
