"""The all-options template loads and passes every config check:  python tests/smoke_config_template.py

Copies config/config_template_all_options.yaml into a temporary project, fills only the REQUIRED lines
(area_id, valley_uid) and runs `run.py --check` (all checks, no download). Then switches on the series
workflows (vegetation, rainfall, profiles with one item, seeded floor) and checks again. Also checks that
the template has every top-level block and no "..." placeholder.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "config" / "config_template_all_options.yaml"
BLOCKS = {"project", "workflow", "execution", "area_id", "areas_catalog", "valley_uid", "catalogs", "events", "dem",
          "preprocess", "contours", "tanaka", "shadow", "render", "labels", "export", "viewer", "roads", "locator",
          "report", "palettes", "output", "valley_bottom", "geomorphometry", "land_use", "land_use_change",
          "valley_profile", "vegetation", "rainfall"}


def project():
    tmp = Path(tempfile.mkdtemp())
    for d in ("config", "catalogs/areas", "catalogs/valley_measures", "catalogs/political_geography"):
        (tmp / d).mkdir(parents=True)
    (tmp / "catalogs/areas/areas.csv").write_text(
        "area_id,title,subtitle,west,south,east,north,utm_epsg,interval_m\n"
        "TEST,Test Valley,Olancho · Honduras,-86.2,14.5,-85.9,14.8,32616,\n", encoding="utf-8-sig")
    (tmp / "catalogs/valley_measures/valleys.csv").write_text("valley_uid,area_id\nV,TEST\n", encoding="utf-8-sig")
    return tmp


def check(cfg, tmp, name):
    path = tmp / "config" / name
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "run.py"), "--config", str(path), "--check"],
                       capture_output=True, text=True, env={"MPLBACKEND": "Agg", "PATH": "/usr/bin:/bin"})
    assert r.returncode == 0 and "config OK" in r.stdout, r.stdout + r.stderr
    return r.stdout


def main():
    text = TEMPLATE.read_text(encoding="utf-8")
    bad = [ln for ln in text.splitlines() if "..." in ln]
    assert not bad, f"template has '...' placeholders: {bad}"
    cfg = yaml.safe_load(text)
    assert BLOCKS <= set(cfg), f"template misses blocks: {sorted(BLOCKS - set(cfg))}"
    assert cfg["area_id"] is None and cfg["valley_uid"] is None          # REQUIRED lines left empty
    tmp = project()
    cfg["area_id"], cfg["valley_uid"] = "TEST", "V"
    check(cfg, tmp, "basic.yaml")
    cfg["workflow"].update(vegetation_indicators=True, rainfall=True, valley_profile=False)
    cfg["valley_bottom"]["selection"].update(mode="seeded", seeds=[{"lon": -86.02, "lat": 14.72}])
    cfg["render"]["elevation_graph"]["profiles"]["items"] = [
        {"id": "A", "name": "Test transverse profile", "name_es": "Perfil transversal", "type": "transverse",
         "enabled": True, "line": {"from": [-86.1, 14.55], "to": [-86.0, 14.75]}, "samples": 200}]
    cfg["events"] = [{"label": "Eta & Iota", "label_es": "Eta e Iota", "start": "2020-11", "end": "2020-11",
                      "kind": "storm", "source": "NHC"}]
    out = check(cfg, tmp, "series.yaml")
    assert "vegetation_indicators" in out and "rainfall" in out
    cfg["workflow"]["methane"] = True                                   # moved out in v0.13.0: clear stop
    path = tmp / "config" / "methane.yaml"
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "run.py"), "--config", str(path), "--check"],
                       capture_output=True, text=True, env={"MPLBACKEND": "Agg", "PATH": "/usr/bin:/bin"})
    assert r.returncode != 0 and "methane moved out" in r.stderr, r.stdout + r.stderr
    print("ok config template:", TEMPLATE.name)


if __name__ == "__main__":
    main()
