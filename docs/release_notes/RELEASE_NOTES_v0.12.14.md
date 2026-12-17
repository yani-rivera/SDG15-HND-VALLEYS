# SDG15-HND-VALLEYS v0.12.14 — Release packer

**Type: partial UPDATE** — merge these files into your v0.12.13 project.

`scripts/pack_release.py` packs run outputs into zip parts for a Zenodo record:
- each part at most `limit_mb` (default 50 MB; checked on file sizes before compression, so it can never be passed);
- one source (run folder) per part, so people can download only what they need; inside each zip the files keep
  their folders under the name you give the source (`as:`), e.g. `rainfall/rainfall_calendar.csv`;
- a file larger than the limit is never split: it is listed on screen and in the manifest as too large, and the
  run ends with exit code 1 so it cannot go unnoticed;
- `<name>_manifest.csv` (utf-8-sig) and `<name>_manifest.json`: every file with its part, size and SHA-256; every
  part with its SHA-256; the release version and settings;
- it stops **before writing** if the record would pass Zenodo's limits: 100 files (parts + 2 manifests) or 50 GB;
- it never overwrites: a folder that already holds parts of the same name stops the run.

```
cp config/release_pack_example.yaml config/release_pack_JCAT.yaml     # fill in your run folders
python scripts/pack_release.py --config config/release_pack_JCAT.yaml --dry-run
python scripts/pack_release.py --config config/release_pack_JCAT.yaml
```
Test: `python tests/smoke_pack_release.py`.

## Files in this update (over v0.12.13)
New: `scripts/pack_release.py`, `config/release_pack_example.yaml`, `tests/smoke_pack_release.py`,
`docs/release_notes/RELEASE_NOTES_v0.12.14.md`
Changed: `README.md`, `CHANGELOG.md`, `VERSION`
