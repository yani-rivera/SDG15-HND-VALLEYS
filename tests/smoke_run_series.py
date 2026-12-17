"""Series-runner test:  MPLBACKEND=Agg python tests/smoke_run_series.py

Builds a throwaway project with an "earlier run" GeoPackage (valley_bottom +
valley_hexagons), then runs scripts/run_series.py for vegetation only, with fake
satellite scenes (no network). Checks: valley found automatically, outputs and
provenance written, no DEM or Tanaka work.
"""
import json
import math
import runpy
import sys
import tempfile
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import box, Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))


def main():
    import pyogrio
    from vegetation import veg_sources
    import smoke_vegetation as sv
    proj = Path(tempfile.mkdtemp())
    (proj / "config").mkdir()
    (proj / "catalogs" / "areas").mkdir(parents=True)
    (proj / "catalogs" / "areas" / "areas.csv").write_text(
        "area_id,title,subtitle,west,south,east,north,utm_epsg,interval_m\n"
        "TEST,Test Valley,Olancho · Honduras,-86.2,14.5,-85.9,14.8,32616,\n", encoding="utf-8")
    run = proj / "output" / "TEST_20261201T000000Z"
    run.mkdir(parents=True)
    x0, y0 = 600000, 1640000
    floor = box(x0, y0, x0 + 3000, y0 + 1200)
    hexagon = Polygon([(x0 + 500 + 125 * math.cos(math.radians(60 * k)), y0 + 600 + 125 * math.sin(math.radians(60 * k)))
                       for k in range(6)])
    gp = run / "tanaka_TEST.gpkg"
    pyogrio.raw.write(gp, geometry=np.array([shapely.to_wkb(floor)], dtype=object), field_data=[np.array([1])],
                      fields=["component_id"], layer="valley_bottom", crs="EPSG:32616", geometry_type="Polygon",
                      driver="GPKG")
    pyogrio.raw.write(gp, geometry=np.array([shapely.to_wkb(hexagon)], dtype=object),
                      field_data=[np.array(["H1"], dtype=object)], fields=["hex_uid"], layer="valley_hexagons",
                      crs="EPSG:32616", geometry_type="Polygon", driver="GPKG", append=True)
    (proj / "config" / "c.yaml").write_text("""
area_id: TEST
areas_catalog: catalogs/areas/areas.csv
valley_uid: V
output: {dir: output, run_log: output/run_log.csv}
workflow: {vegetation_indicators: true, tanaka: false, dem_acquisition: false}
vegetation: {series: [sentinel2], years: [2018, 2019], buffer_m: 100, block_px: 64}
render: {background: "#F3ECDF", title_color: "#2B261F", formats: [png], dpi: 60}
""", encoding="utf-8")
    veg_sources.search = sv.fake_search                     # no network
    from vegetation import vegetation
    vegetation.stac_search = sv.fake_search
    sys.argv = ["run_series.py", "--config", str(proj / "config" / "c.yaml")]
    runpy.run_path(str(ROOT / "scripts" / "run_series.py"), run_name="__main__")
    series = sorted((proj / "output").glob("TEST_series_*"))
    assert series, "no series run folder"
    rd = series[-1]
    # v0.14.0 layout; the valley came from an earlier run in the OLD flat layout (still found and read)
    prov = json.loads((rd / "records" / "provenance.json").read_text(encoding="utf-8"))
    assert prov["phases"] == ["vegetation"] and prov["valley_source"].endswith("tanaka_TEST.gpkg")
    v = rd / "vegetation"
    assert (v / "vegetation_indicators_valley.csv").is_file() and (v / "vegetation_indicators_hex.csv").is_file()
    assert (v / "vegetation_TEST.png").is_file()                     # one language: no language folder
    assert (rd / "records" / "data_sources.csv").is_file() and (rd / "README.md").is_file()
    assert "## vegetation/" in (rd / "README.md").read_text(encoding="utf-8")
    print("ok  series run:", rd.name, "| valley from", prov["valley_source"], "| outputs", len(prov["outputs"]))


if __name__ == "__main__":
    main()
