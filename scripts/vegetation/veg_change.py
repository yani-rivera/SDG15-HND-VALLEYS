"""Month-to-month (or season-to-season) change maps of greenness (v0.12.12).

Config: vegetation.change_maps: [[m08, m09]]  -> for every sensor and year where both composites
exist, NDVI(later) - NDVI(earlier) on the valley floor:
  - a GeoTIFF per year (float32, NaN off the floor) to inspect in QGIS next to the ICF land-use map;
  - one row per year in vegetation_change_valley.csv (median change, share of the floor that
    browned or greened by more than vegetation.change_threshold, default 0.1);
  - a poster with one small map per year.

Reading the maps: browning everywhere (pasture included) points to a dry spell; blocks with
straight edges in crop areas to harvest or ploughing; low ground along the rivers to standing
water; scattered patches that differ between scenes to leftover clouds.
"""
from pathlib import Path

import numpy as np

HEADER = ["valley_uid", "sensor", "year", "from_season", "to_season", "median_change", "p10_change",
          "p90_change", "share_browned", "share_greened", "threshold", "valid_fraction", "map"]


def write_one(out, area_id, sensor, year, a, b, ndvi_a, ndvi_b, floor, crs, transform, uid, threshold=0.1):
    import rasterio
    diff = np.where(floor, ndvi_b - ndvi_a, np.nan).astype("float32")
    v = diff[np.isfinite(diff)]
    n = int(floor.sum())
    path = Path(out) / f"vegetation_change_{area_id}_{sensor}_{year}_{a}_{b}.tif"
    h, w = diff.shape
    with rasterio.open(path, "w", driver="GTiff", width=w, height=h, count=1, dtype="float32", crs=crs,
                       transform=transform, nodata=float("nan"), compress="deflate", predictor=3, tiled=True,
                       blockxsize=256, blockysize=256) as dst:
        dst.write(diff, 1)
        dst.set_band_description(1, f"NDVI {b} minus NDVI {a}")
        dst.update_tags(sensor=sensor, year=str(year), from_season=a, to_season=b,
                        note="valley floor only; positive = greener, negative = browner")
    if v.size:
        row = [uid, sensor, year, a, b, float(np.median(v)), float(np.percentile(v, 10)), float(np.percentile(v, 90)),
               float((v < -threshold).mean()), float((v > threshold).mean()), threshold, v.size / n if n else 0.0,
               path.name]
    else:
        row = [uid, sensor, year, a, b, None, None, None, None, None, threshold, 0.0, path.name]
    return row, path


MONTHS = ("January February March April May June July August September October November "
          "December").split()


def season_name(name, lang="en"):
    """m08 -> August (agosto in Spanish); other season names unchanged."""
    if lang != "en":
        from common.i18n import season_text
        return season_text(name, lang)
    if len(name) == 3 and name[0] == "m" and name[1:].isdigit() and 1 <= int(name[1:]) <= 12:
        return MONTHS[int(name[1:]) - 1]
    return name


def _preview(path, max_px=900):
    """The map read at reduced resolution for the poster, plus its extent in map units."""
    import rasterio
    from rasterio.enums import Resampling
    with rasterio.open(path) as src:
        f = max(1, int(np.ceil(max(src.width, src.height) / max_px)))
        arr = src.read(1, out_shape=(max(1, src.height // f), max(1, src.width // f)),
                       resampling=Resampling.average)
        b = src.bounds
    return arr, (b.left, b.right, b.bottom, b.top)


def render(cfg, area, rows, items, valley, crs, base, limit=0.3):
    """One poster per pair of months and per language (English keeps the plain file name)."""
    from common.i18n import languages, poster_path
    paths = []
    for lang in languages(cfg):
        paths += render_one(cfg, area, rows, items, valley, crs, base, limit, lang)
    return paths


def render_one(cfg, area, rows, items, valley, crs, base, limit=0.3, lang="en"):
    import matplotlib.pyplot as plt
    from common.i18n import t, area_text, comma, num, tick_formatter
    from matplotlib.colors import LinearSegmentedColormap
    from common.poster_style import style, save
    from vegetation.veg_poster import NAMES, _version
    r = style(cfg)
    bg, fg = r["background"], r["title_color"]
    paths = []
    for a, b in sorted({(it[2], it[3]) for it in items}):
        sel = [it for it in items if it[2] == a and it[3] == b]
        n = len(sel)
        cols = min(4, n)
        nrows = int(np.ceil(n / cols))
        first = _preview(sel[0][-1])[1]
        aspect = (first[3] - first[2]) / max(1e-9, first[1] - first[0])
        panel_w = 13.6 / cols
        fig_h = 1.6 + nrows * (panel_w * aspect + .5) + 1.2
        fig = plt.figure(figsize=(14, fig_h))
        fig.patch.set_facecolor(bg)
        top = 1 - 1.4 / fig_h
        fig.text(.5, 1 - .45 / fig_h, area_text(area, "title", lang), ha="center", va="center", fontsize=22, color=fg,
                 weight="bold")
        fig.text(.5, 1 - .95 / fig_h, f"{t('veg_title_change', lang)} · {season_name(a, lang).upper()} → "
                 f"{season_name(b, lang).upper()}", ha="center",
                 va="center", fontsize=13, color=fg)
        cmap = LinearSegmentedColormap.from_list("change", ["#8C5A2B", "#D9B98A", "#F2ECDD", "#9CC48A", "#2E6B3A"])
        cmap.set_bad(bg)
        gs = fig.add_gridspec(nrows, cols, left=.03, right=.97, top=top, bottom=1.2 / fig_h + .02,
                              hspace=.25, wspace=.05)
        im = None
        stats = {(rw[1], rw[2], rw[3], rw[4]): rw for rw in rows}
        for k, (sname, year, _, _, path) in enumerate(sel):
            ax = fig.add_subplot(gs[k // cols, k % cols])
            arr, ext = _preview(path)
            im = ax.imshow(np.ma.masked_invalid(arr), extent=ext, cmap=cmap, vmin=-limit, vmax=limit,
                           interpolation="nearest")
            for poly in getattr(valley, "geoms", [valley]):
                x, y = poly.exterior.xy
                ax.plot(x, y, color=fg, lw=.4, alpha=.6)
            ax.set_xlim(ext[0], ext[1])
            ax.set_ylim(ext[2], ext[3])
            ax.set_axis_off()
            st = stats.get((sname, year, a, b))
            txt = f"{year} · {NAMES.get(sname, sname)}"
            if st and st[5] is not None:
                cm = comma(cfg, lang)
                txt += "\n" + t("change_stats", lang, median=num(st[5], "+.2f", cm),
                                browned=f"{100 * st[8]:.0f}", greened=f"{100 * st[9]:.0f}")
            ax.set_title(txt, color=fg, fontsize=8.5, loc="left")
        if im is not None:
            cax = fig.add_axes([.35, .62 / fig_h, .3, .11 / fig_h])
            cb = fig.colorbar(im, cax=cax, orientation="horizontal", format=tick_formatter(".1f", comma(cfg, lang)))
            cb.ax.tick_params(colors=fg, labelsize=7.5)
            cb.outline.set_visible(False)
            cb.ax.xaxis.set_label_position("top")
            cb.set_label(t("change_label", lang, a=season_name(a, lang), b=season_name(b, lang)),
                         color=fg, fontsize=8)
        thr = sel and stats.get((sel[0][0], sel[0][1], a, b))
        fig.text(.5, .2 / fig_h, t("change_foot", lang, thr=num(thr[10] if thr else 0.1, "g", comma(cfg, lang)),
                                   version=_version()), ha="center", va="center", fontsize=7.5, color=fg)
        from common.poster_sign import sign
        sign(fig, fg)
        from common.i18n import poster_path
        paths += save(fig, poster_path(cfg, base, lang, f"_{a}_{b}"), r)
        plt.close(fig)
    return paths
