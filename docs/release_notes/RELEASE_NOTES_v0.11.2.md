# SDG15-HND-VALLEYS v0.11.2 — Faster, safer satellite downloads

- Each scene's band files are opened once and read block by block (previously reopened for every block: thousands of connections per composite, which looked like a stall).
- HTTP timeouts and retries for every read; download links re-signed per scene so long runs do not fail on expired tokens.
- Progress line per scene (`scene 3/8 ok (42 s)` or `FAILED, skipped`).
- Values for the valley pixels are stacked on disk (temporary file in the cache folder) before the median, so memory stays small.
- Same method and the same cache keys: composites finished with v0.11.1 are reused, not downloaded again.

## Files in this update (over v0.11.1)
Changed: `scripts/veg_sources.py`, `scripts/veg_composite.py`, `scripts/vegetation.py`, `tests/smoke_vegetation.py`, `CHANGELOG.md`, `VERSION`
New: `RELEASE_NOTES_v0.11.2.md`

## How to switch mid-run
Stop the current run (Ctrl+C), merge these files, run again. Finished composites are kept and reused; only the one that was in progress starts over.
