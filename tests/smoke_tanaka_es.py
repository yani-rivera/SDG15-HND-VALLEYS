"""Map poster in Spanish (v0.13.0):  MPLBACKEND=Agg python tests/smoke_tanaka_es.py

Draws the Tanaka map poster from a synthetic DEM (a valley between two ridges) with two profiles and
the summary panel, once per language. Checks: English keeps its file name and its words; the Spanish
poster takes name_es for profile titles, the catalogue for axes and the colour scale, and the summary
panel in Spanish. No network.
"""
import copy
import sys
import tempfile
from pathlib import Path

import numpy as np
import yaml
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from tanaka_pipeline.contours import contour_levels, contour_lines  # noqa: E402
from tanaka_pipeline.tanaka import segment_facing, pixel_to_map, style_segments  # noqa: E402
from tanaka_pipeline.render import render_map  # noqa: E402
from common.tanaka_poster_lang import localize  # noqa: E402
from common.i18n import languages, poster_path  # noqa: E402

TEXTS = []


def dem():
    y, x = np.mgrid[0:200, 0:300]
    z = 300 + 0.004 * (y - 100) ** 2 * 10 + 40 * np.sin(x / 25) + 3 * x / 30
    return z.astype("float64"), from_origin(600000, 1650000, 30, 30)


def graph(z, tr):
    d = np.linspace(0, 6000, 200)
    items = []
    for pid, name, name_es in (("A", "Juticalpa transverse profile", "Perfil transversal de Juticalpa"),
                               ("B", "Central transverse profile", None)):
        items.append({"kind": "profile", "id": pid, "dist_m": d, "elev_m": z[:, 150 if pid == "A" else 80].copy(),
                      "lon": np.zeros(200), "lat": np.zeros(200), "show_on_map": False, "colors": "map",
                      "labels": {"profile_title": name}, "valley_uid": "V", "profile_type": "transverse"})
    cfg_items = [{"id": "A", "name": "Juticalpa transverse profile", "name_es": "Perfil transversal de Juticalpa"},
                 {"id": "B", "name": "Central transverse profile"}]
    return {"kind": "profiles", "items": items}, cfg_items


def summary():
    return {"items": [("FLOOR_AREA", "727.19 km²"), ("FLOOR_ELONGATION_CL", "11.1 : 1"), ("FLOOR_SLOPE_MEAN", "1.8°")],
            "columns": 3, "classes": [], "show_classification": True, "type_text": None,
            "suggested": {"kind": "partly enclosed valley", "shape": ["elongated", "branched"], "window_check": False},
            "note_tail": "V"}


def main():
    tmp = Path(tempfile.mkdtemp())
    fx = yaml.safe_load((ROOT / "tests" / "fixtures" / "poster_jcat_blocks.yaml").read_text(encoding="utf-8"))
    z, tr = dem()
    lines = contour_lines(z, 25, 6)
    segs_px, facing = segment_facing(z, lines, 315)
    colors, widths = style_segments(facing, fx["tanaka"])
    g, items = graph(z, tr)
    cfg = {"render": {"languages": ["en", "es"], "elevation_graph": {"profiles": {"items": items}}}}
    rcfg = {**fx["render"], "dpi": 60, "formats": ["png"], "figure_width_in": 6, "poster_check": False}
    area = {"title": "TEST VALLEY", "subtitle": "Olancho · Honduras", "area_id": "TEST"}
    import matplotlib.figure as mf
    orig = mf.Figure.text

    def spy(self, x, y, s, *a, **k):
        TEXTS.append(str(s))
        return orig(self, x, y, s, *a, **k)
    mf.Figure.text = spy
    import matplotlib.axes as ma
    orig_ax = ma.Axes.text

    def spy_ax(self, x, y, s, *a, **k):
        TEXTS.append(str(s))
        return orig_ax(self, x, y, s, *a, **k)
    ma.Axes.text = spy_ax
    out = {}
    for lang in languages(cfg):
        TEXTS.clear()
        a, r, gg = localize(cfg, area, rcfg, g, lang)
        try:
            paths = render_map(z, tr, pixel_to_map(segs_px, tr), colors, widths, facing, contour_levels(z, 25), a, r,
                               None, 315, poster_path(cfg, tmp / "tanaka_TEST_terrain", lang), graph=gg, graph_h=2.4,
                               summary=summary())
        except KeyError as e:
            print("render needs config key:", e)
            raise
        out[lang] = (paths, list(TEXTS))
    en, es = out["en"][1], out["es"][1]
    assert Path(out["en"][0][0]).relative_to(tmp).as_posix() == "en/tanaka_TEST_terrain.png"
    assert Path(out["es"][0][0]).relative_to(tmp).as_posix() == "es/tanaka_TEST_terrain.png"
    assert "Juticalpa transverse profile" in en and "Perfil transversal de Juticalpa" in es, es
    assert "Central transverse profile" in es                       # no name_es: English name kept
    assert any(s.startswith("Exageración vertical") for s in es) and any(s.startswith("Vertical exaggeration") for s in en)
    assert "RESUMEN GEOMORFOLÓGICO" in es and "GEOMORPHOLOGICAL SUMMARY" in en
    assert any(s.startswith("Tipo: valle parcialmente cerrado (alargado, ramificado)") for s in es), es
    assert g["items"][0]["labels"]["profile_title"] == "Juticalpa transverse profile"   # input not changed
    print("ok tanaka es:", out["es"][0][0])


if __name__ == "__main__":
    main()
