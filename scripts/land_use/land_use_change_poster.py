"""Poster for the harmonized land-cover comparison: one small map per year, the
first-to-last key-transition map and group areas per year."""
import math
from pathlib import Path

import numpy as np

VERSION_FILE = Path(__file__).resolve().parents[2] / "VERSION"


def _version():
    try:
        return VERSION_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return "unknown"


def _scale_bar(ax, span, fg):
    target = span * .2
    power = 10 ** math.floor(math.log10(target))
    length = max(v * power for v in (1, 2, 5) if v * power <= target)
    frac = length / span
    ax.plot([.04, .04 + frac], [.05, .05], transform=ax.transAxes, color=fg, lw=2)
    ax.text(.04 + frac / 2, .065, f"{length / 1000:g} km" if length >= 1000 else f"{length:g} m",
            transform=ax.transAxes, ha="center", va="bottom", color=fg, fontsize=8)


def _group_names(cfg, lang, default):
    """Harmonized group names in that language (harmonized_classes.csv label_<lang>), else the English ones."""
    if lang == "en":
        return default
    import csv
    root = Path(cfg.get("_project_root") or Path(__file__).resolve().parents[2])
    d = Path((cfg.get("land_use_change") or {}).get("catalogue_dir", "catalogs/land_use"))
    path = d if d.is_absolute() else root / d
    try:
        with (path / "harmonized_classes.csv").open(encoding="utf-8-sig", newline="") as f:
            names = {r["group_id"]: (r.get(f"label_{lang}") or "").strip() for r in csv.DictReader(f)}
    except OSError:
        return default
    return {g: names.get(g) or default.get(g, g) for g in default}


def render(cfg, area, rasters, key, key_labels, key_colors, aff, res, groups, glabels, colors,
           area_tab, meta, labels, crs, base):
    """One poster per language in render.languages (see i18n.poster_path)."""
    from common.i18n import languages, poster_path
    paths = []
    for lang in languages(cfg):
        paths += render_one(cfg, area, rasters, key, key_labels, key_colors, aff, res, groups,
                            _group_names(cfg, lang, glabels), colors, area_tab, meta, labels, crs,
                            poster_path(cfg, base, lang), lang)
    return paths


def render_one(cfg, area, rasters, key, key_labels, key_colors, aff, res, groups, glabels, colors,
               area_tab, meta, labels, crs, base, lang="en"):
    import matplotlib.pyplot as plt
    from common.i18n import t, area_text, comma, num
    cm = comma(cfg, lang)
    from matplotlib.colors import ListedColormap, BoundaryNorm
    from matplotlib.patches import Patch
    from common.poster_style import style
    r = style(cfg)                                    # defaults if the config leaves them out
    bg, fg = r["background"], r["title_color"]
    years = list(rasters)
    h, w = key.shape
    extent = (aff.c, aff.c + w * res, aff.f - h * res, aff.f)
    present = [g for g in groups if any(area_tab[y][g] > 0 for y in years)]

    nk = math.ceil(len(key_labels) / 2)
    leg_h = .2 * nk + .3
    fig = plt.figure(figsize=(16, 12.5 + leg_h))
    fig.patch.set_facecolor(bg)
    gs = fig.add_gridspec(5, len(years), height_ratios=[.75, 3.2, 4.4, leg_h, .55],
                          left=.04, right=.97, bottom=.03, top=.97, hspace=.18, wspace=.06)
    title = fig.add_subplot(gs[0, :])
    title.axis("off")
    title.text(.5, .78, area_text(area, "title", lang), ha="center", va="center", fontsize=24, color=fg, weight="bold")
    title.text(.5, .42, t("luc_title", lang, a=years[0], b=years[-1]), ha="center",
               va="center", fontsize=14, color=fg)
    title.text(.5, .1, area_text(area, "subtitle", lang), ha="center", va="center", fontsize=11, color=fg)

    gcmap = ListedColormap(["#000000"] + [colors.get(g, "#999999") for g in groups])
    gnorm = BoundaryNorm(np.arange(len(groups) + 2) - .5, len(groups) + 1)
    for i, y in enumerate(years):
        ax = fig.add_subplot(gs[1, i])
        ax.set_facecolor(bg)
        ax.axis("off")
        ax.imshow(np.ma.masked_equal(rasters[y], 0), extent=extent, cmap=gcmap, norm=gnorm,
                  interpolation="nearest")
        ax.set_title(str(y), color=fg, fontsize=13, weight="bold")

    bottom = gs[2, :].subgridspec(1, 2, width_ratios=[1.5, 1], wspace=.08)
    kax = fig.add_subplot(bottom[0])
    kax.set_facecolor(bg)
    kax.axis("off")
    kcmap = ListedColormap(["#000000"] + list(key_colors[:len(key_labels)]))
    knorm = BoundaryNorm(np.arange(len(key_labels) + 2) - .5, len(key_labels) + 1)
    kax.imshow(np.ma.masked_equal(key, 0), extent=extent, cmap=kcmap, norm=knorm, interpolation="nearest")
    if labels:
        from tanaka_pipeline.labels import draw_labels
        draw_labels(kax, labels, crs, extent, fg, bg, 8)
    _scale_bar(kax, w * res, fg)
    counts = np.bincount(key.ravel(), minlength=len(key_labels) + 1)
    valid = counts[1:].sum()
    names = {g: glabels.get(g, g) for g in groups}

    def nice(lbl):
        if "->" not in lbl:
            return {"stable": t("luc_stable", lang), "other change": t("luc_other", lang)}.get(lbl, lbl.capitalize())
        a, b = lbl.split("->")
        return f"{t('luc_any', lang) if a == '*' else names.get(a, a)} → {names.get(b, b)}"
    handles = [Patch(facecolor=key_colors[i], edgecolor="#888888",
                     label=f"{nice(lbl)} · {num(100 * counts[i + 1] / valid, '.1f', cm)}%" if valid else nice(lbl))
               for i, lbl in enumerate(key_labels)]
    legs = gs[3, :].subgridspec(1, 2, width_ratios=[1.5, 1], wspace=.08)
    lk, lg = fig.add_subplot(legs[0]), fig.add_subplot(legs[1])
    for a in (lk, lg):
        a.axis("off")
    lk.legend(handles=handles, loc="upper center", ncol=2, fontsize=8.5, frameon=False, labelcolor=fg,
              title=t("luc_change", lang, a=years[0], b=years[-1]), title_fontsize=9.5)
    lk.get_legend().get_title().set_color(fg)

    bax = fig.add_subplot(bottom[1])
    bax.set_facecolor(bg)
    ypos = np.arange(len(present))
    hgt = .8 / len(years)
    for i, y in enumerate(years):
        vals = [area_tab[y][g] for g in present]
        bax.barh(ypos + i * hgt, vals, height=hgt, color=[colors.get(g, "#999999") for g in present],
                 edgecolor=fg, linewidth=.4, alpha=.45 + .55 * (i + 1) / len(years))
    bax.set_yticks(ypos + hgt * (len(years) - 1) / 2)
    bax.set_yticklabels([names[g] for g in present], color=fg, fontsize=9)
    bax.invert_yaxis()
    bax.set_xlabel(t("luc_bars", lang, years=", ".join(map(str, years))), color=fg, fontsize=9)
    from common.i18n import tick_formatter
    bax.xaxis.set_major_formatter(tick_formatter("g", cm))
    bax.tick_params(colors=fg, labelsize=8.5)
    for s in ("top", "right"):
        bax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        bax.spines[s].set_color(fg)
    gh = [Patch(facecolor=colors.get(g, "#999999"), edgecolor="#888888", label=names[g]) for g in present]
    lg.legend(handles=gh, loc="upper center", ncol=min(3, len(gh)), fontsize=8.5, frameon=False,
              labelcolor=fg, title=t("luc_groups", lang), title_fontsize=9.5)
    lg.get_legend().get_title().set_color(fg)

    foot = fig.add_subplot(gs[4, :])
    foot.axis("off")
    mmu = meta.get("mmu_ha")
    foot.text(.5, .7, t("luc_crosswalk", lang, status=", ".join(meta["crosswalk_status"]))
              + " · " + (t("luc_mmu", lang, mmu=num(mmu, "g", cm)) if mmu else t("luc_nommu", lang))
              + " · " + t("luc_flags", lang, n=meta["flag_count"], k=meta.get("flags_known", 0))
              + "".join(f" · {k.get('name_' + lang) or k['name']}: {num(k['area_km2'], '.1f', cm)} km²"
                        for k in meta.get("known_changes", [])),
              ha="center", va="center", fontsize=9, color=fg)
    foot.text(.5, .2, t("luc_foot2", lang, years=", ".join(map(str, years)), res=num(res, "g", cm),
                        version=_version()), ha="center", va="center",
              fontsize=8, color=fg)
    from common.poster_sign import sign
    sign(fig, fg)                                     # logo + name from render.signature
    paths = []
    for fmt in r["formats"]:
        p = Path(f"{base}.{fmt}")
        fig.savefig(p, dpi=r["dpi"])
        paths.append(p)
    plt.close(fig)
    return paths
