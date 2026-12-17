"""Land-use posters in Spanish, in language folders (v0.13.0):  MPLBACKEND=Agg python tests/smoke_landuse_es.py

- the ICF land-use poster (land_use.run) on a synthetic ICF 2024 raster: one poster per language in en/ and
  es/, data (CSV, GeoTIFF) in the run folder; ICF class names stay as ICF published them;
- the land-use change poster and the spatial grid poster, both languages, in en/ and es/;
- harmonized groups carry Spanish names in the catalogue.
No network.
"""
import csv
import sys
import tempfile
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box, Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
from land_use import land_use  # noqa: E402
from valley import spatial_grid  # noqa: E402
import smoke_land_use_change as luct  # noqa: E402

X0, Y0, RES, N = 600000.0, 1640000.0, 10.0, 300
TEXTS = []


def spy():
    import matplotlib.axes as ma
    import matplotlib.figure as mf
    for cls in (mf.Figure, ma.Axes):
        orig = cls.text

        def f(self, x, y, s, *a, _o=orig, **k):
            TEXTS.append(str(s))
            return _o(self, x, y, s, *a, **k)
        cls.text = f


def icf_poster(tmp):
    a = np.full((N, N), 1, "uint8")
    a[:, 150:] = 2
    with rasterio.open(tmp / "icf2024.tif", "w", driver="GTiff", width=N, height=N, count=1, dtype="uint8",
                       crs="EPSG:32616", transform=from_origin(X0, Y0, RES, RES), nodata=0) as d:
        d.write(a, 1)
    cfg = {"_project_root": str(tmp), "valley_uid": "V",
           "land_use": {"sources": {2024: str(tmp / "icf2024.tif")}, "resolution_m": 10},
           "valley_bottom": {"hexagons": {"min_coverage_fraction": .5}},
           "render": {"background": "#f3ecdd", "title_color": "#2b2620", "formats": ["png"], "dpi": 50,
                      "languages": ["en", "es"]}}
    run = tmp / "run_icf"
    run.mkdir()
    TEXTS.clear()
    paths = land_use.run(cfg, {"title": "Test Valley", "subtitle": "Synthetic"},
                         {"polygons": [box(X0 + 100, Y0 - 2900, X0 + 2900, Y0 - 100)], "cells": []},
                         "EPSG:32616", [], run)
    rel = {Path(p).relative_to(run).as_posix() for p in paths}
    assert {"en/land_use_2024.png", "es/land_use_2024.png", "land_use_2024.tif",
            "land_use_2024_valley.csv"} <= rel, sorted(rel)
    assert any(s.startswith("USO Y COBERTURA DE LA TIERRA · 2024") for s in TEXTS)
    assert any(s.startswith("LAND USE & LAND COVER · 2024") for s in TEXTS)
    assert any(s.startswith("Área clasificada:") for s in TEXTS)


def change_poster():
    import matplotlib.pyplot as plt
    TEXTS.clear()
    tmp = luct.main(languages=["en", "es"])               # the change test, with two languages
    assert (tmp / "en" / "land_use_change_TEST.png").is_file() and (tmp / "es" / "land_use_change_TEST.png").is_file()
    assert any(s.startswith("CÓMO CAMBIÓ EL FONDO DEL VALLE") for s in TEXTS), TEXTS[:5]
    plt.close("all")


def grid_poster(tmp):
    cfg = {"_project_root": str(tmp), "valley_uid": "V",
           "valley_bottom": {"hexagons": {"diameter_m": 250, "min_coverage_fraction": .5}, "thresholds": {}},
           "render": {"background": "#f3ecdd", "title_color": "#2b2620", "formats": ["png"], "dpi": 50,
                      "figure_width_in": 10, "font_family": "DejaVu Sans", "languages": ["en", "es"]}}
    hexes = [(Polygon([(X0 + i * 220 + 125 * np.cos(a), Y0 + j * 190 + 125 * np.sin(a))
                       for a in np.radians(range(0, 360, 60))]), {"hex_uid": f"h{i}{j}"})
             for i in range(6) for j in range(3)]
    TEXTS.clear()
    out = tmp / "grid"
    out.mkdir()
    paths = spatial_grid.render(cfg, {"title": "Test Valley"}, {"cells": hexes, "polygons": [box(X0, Y0, X0 + 1300, Y0 + 500)]},
                                "EPSG:32616", [], str(out / "spatial_grid_TEST"))
    rel = {Path(p).relative_to(out).as_posix() for p in paths}
    assert rel == {"en/spatial_grid_TEST.png", "es/spatial_grid_TEST.png"}, rel
    assert "CUADRÍCULA DE ANÁLISIS ESPACIAL" in TEXTS and "SPATIAL ANALYSIS GRID" in TEXTS


def catalogue():
    with (ROOT / "catalogs" / "land_use" / "harmonized_classes.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert all(r["label_es"].strip() for r in rows)
    with (ROOT / "catalogs" / "land_use" / "use_classes.csv").open(encoding="utf-8-sig") as f:
        assert all(r["label_es"].strip() for r in csv.DictReader(f))


def main():
    spy()
    tmp = Path(tempfile.mkdtemp())
    catalogue()
    icf_poster(tmp)
    grid_poster(tmp)
    change_poster()
    print("ok land-use posters in en/ and es/:", tmp)


if __name__ == "__main__":
    main()
