# SDG15-HND-VALLEYS v0.14.4: packing large files

**Type: partial UPDATE.** Merge these files into v0.14.3:
- `scripts/pack_release.py`: compressed sizes for text files; `oversize: alone`; plain error messages
- `config/release_pack_example.yaml`, `config/release_pack_analysis_example.yaml`: `oversize: alone`
- `tests/smoke_pack_oversize.py` (new)
- `README.md`, `CHANGELOG.md`, `VERSION`, this file

## Why
The first dry-run of the analysis record left out 8 files over 50 MB, in three kinds:
- **the hexagon CSVs (58–170 MB):** plain text that compresses to a fraction. They now fit in normal parts.
- **the GeoPackage (504 MB):** one file you want whole. With `oversize: alone` it gets a zip of its own.
- **the two Tanaka SVGs (368 MB each):** editing copies. Leave them out with an exclude pattern; the PNGs carry the map.

All 23 smoke tests pass.
