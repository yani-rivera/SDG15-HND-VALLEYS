"""Signature on the chart posters:  MPLBACKEND=Agg python tests/smoke_signature.py

Draws the rain poster twice from synthetic data, without and with render.signature
(one-colour logo + text). Checks that the signed poster is taller (strip added at the
bottom), that the logo and text are drawn, that show: false leaves it unsigned, and that a
missing logo file stops with a clear message.
"""
import sys
import tempfile
from pathlib import Path

import numpy as np
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
from rain import rainfall  # noqa: E402
from common import poster_sign  # noqa: E402
from tanaka_pipeline import signature  # noqa: E402
from smoke_rainfall import fake_reader  # noqa: E402


def make_logo(path):
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((60, 40, 340, 160), outline=(0, 0, 0, 255), width=14)     # an eye
    d.ellipse((165, 65, 235, 135), fill=(0, 0, 0, 255))
    d.polygon([(40, 280), (140, 200), (200, 260), (270, 190), (360, 280)], outline=(0, 0, 0, 255), width=10)
    im.save(path)


def poster(tmp, sig):
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:4326", "EPSG:32616", always_xy=True).transform
    x0, y0 = t(-86.1, 14.75)
    cfg = {"_project_root": str(tmp), "area_id": "TEST", "valley_uid": "V",
           "workflow": {"rainfall": True, "valley_delineation": True},
           "rainfall": {"years": [2015, 2024], "baseline": [2015, 2024]},
           "render": {"background": "#F3ECDF", "title_color": "#2B261F", "formats": ["png"], "dpi": 100,
                      "signature": sig}}
    signature.CURRENT = None
    poster_sign.configure(cfg)
    rainfall.configure(cfg)
    out = tmp / ("signed" if sig.get("show", True) else "unsigned")
    out.mkdir()
    paths, _ = rainfall.run(cfg, {"title": "Test Valley"}, {"polygons": [box(x0, y0, x0 + 8000, y0 + 4000)]},
                            "EPSG:32616", out, reader=fake_reader)
    png = next(p for p in paths if str(p).endswith(".png"))
    from PIL import Image
    return Image.open(png).size, png


def main():
    tmp = Path(tempfile.mkdtemp())
    (tmp / "assets").mkdir()
    make_logo(tmp / "assets" / "logo_mono.png")
    base = {"logo": "assets/logo_mono.png", "logo_tint": "auto", "logo_height_in": 0.3,
            "corner": "bottom-right", "text": "Map: Test Author · ORCID 0000-0000-0000-0000"}
    (w0, h0), _ = poster(tmp, {**base, "show": False})
    (w1, h1), png = poster(tmp, base)
    assert w1 == w0 and h1 > h0, ((w0, h0), (w1, h1))
    # the strip at the bottom right holds dark pixels (logo + text); the unsigned poster has none there
    from PIL import Image
    a = np.asarray(Image.open(png).convert("L"))
    strip = a[-(h1 - h0):, int(w1 * .6):]
    assert (strip < 120).sum() > 50, "signature not drawn"
    # a missing logo is an error, not a silent unsigned poster
    try:
        signature.configure({"_project_root": str(tmp), "render": {"signature": {"logo": "assets/nope.png"}}})
        raise AssertionError("missing logo accepted")
    except ValueError as e:
        assert "nope.png" in str(e)
    print("ok signature", png)


if __name__ == "__main__":
    main()
