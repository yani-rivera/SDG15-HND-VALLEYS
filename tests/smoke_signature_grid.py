"""Signature on the spatial grid poster:  MPLBACKEND=Agg python tests/smoke_signature_grid.py

Synthetic floor and hexagons; checks the poster is drawn with the logo and name in a strip under it
(v0.12.15: the spatial grid, ICF land-use and scientific-profile posters are signed too).
"""
import sys
import tempfile
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon, box

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
from valley import spatial_grid  # noqa: E402
from common import poster_sign  # noqa: E402
from smoke_signature import make_logo  # noqa: E402


def hexagon(cx, cy, d=250):
    r = d / 2
    return Polygon([(cx + r * np.cos(a), cy + r * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 7)[:-1]])


def main():
    tmp = Path(tempfile.mkdtemp())
    (tmp / "assets").mkdir()
    make_logo(tmp / "assets" / "logo.png")
    cfg = {"_project_root": str(tmp), "valley_uid": "V",
           "valley_bottom": {"hexagons": {"diameter_m": 250, "min_coverage_fraction": .5}, "thresholds": {}},
           "render": {"background": "#f3ecdd", "title_color": "#2b2620", "formats": ["png"], "dpi": 80,
                      "figure_width_in": 10, "font_family": "DejaVu Sans",
                      "signature": {"text": "Map: Test Author", "logo": "assets/logo.png", "logo_tint": "auto"}}}
    poster_sign.configure(cfg)
    x0, y0 = 600000, 1640000
    cells = [(hexagon(x0 + i * 220, y0 + j * 190), {"hex_uid": f"h{i}{j}"}) for i in range(20) for j in range(8)]
    bottom = {"cells": cells, "polygons": [box(x0, y0, x0 + 4400, y0 + 1500)]}
    paths = spatial_grid.render(cfg, {"title": "Test Valley", "subtitle": "Synthetic"}, bottom, "EPSG:32616", [],
                                str(tmp / "spatial_grid_TEST"))
    from PIL import Image
    a = np.asarray(Image.open(paths[0]).convert("L"))
    h, w = a.shape
    strip = a[int(h * .95):, int(w * .55):]
    assert (strip < 120).sum() > 30, "no signature in the bottom-right strip"
    print("ok signature on the spatial grid poster", paths[0])


if __name__ == "__main__":
    main()
