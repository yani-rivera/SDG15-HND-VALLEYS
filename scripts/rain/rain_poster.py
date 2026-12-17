"""When the rain comes: a year x month rain calendar, onset and end of the rainy
season per year, and each year's total compared with normal."""
from pathlib import Path

import numpy as np

VERSION_FILE = Path(__file__).resolve().parents[2] / "VERSION"
MONTHS = "J F M A M J J A S O N D".split()   # English; each poster takes its language from i18n


def _version():
    try:
        return VERSION_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return "unknown"


def render(cfg, area, monthly, normals, cal, meta, base):
    """One poster per language in render.languages (English keeps the plain file name)."""
    from common.i18n import languages, poster_path
    paths = []
    for lang in languages(cfg):
        paths += render_one(cfg, area, monthly, normals, cal, meta, poster_path(cfg, base, lang), lang)
    return paths


def render_one(cfg, area, monthly, normals, cal, meta, base, lang="en"):
    import matplotlib.pyplot as plt
    from common.i18n import t, area_text, comma, num, tick_formatter, months as month_names
    MONTHS = month_names(lang, "letter")
    cm = comma(cfg, lang)
    from matplotlib.colors import LinearSegmentedColormap
    from common.poster_style import style
    r = style(cfg)                                    # defaults if the config leaves them out
    bg, fg = r["background"], r["title_color"]
    y0, y1 = meta["years"]
    years = list(range(y0, y1 + 1))
    grid = np.full((len(years), 12), np.nan)
    for (y, m), (v, _) in monthly.items():
        if v is not None:
            grid[y - y0, m - 1] = v
    cmap = LinearSegmentedColormap.from_list("rain", ["#F3E6C4", "#A9C7A0", "#4F8FA6", "#1F3F6B"])
    n_ev = len(meta.get("events", []))
    fig = plt.figure(figsize=(14, max(9, .22 * len(years) + 4) + .17 * n_ev))
    fig.patch.set_facecolor(bg)
    gs = fig.add_gridspec(3, 2, height_ratios=[.8, 5, .5 + .17 * n_ev], width_ratios=[1.1, 1], left=.07, right=.97,
                          top=.97, bottom=.04, hspace=.12, wspace=.22)
    tb = fig.add_subplot(gs[0, :])
    tb.axis("off")
    tb.text(.5, .86, area_text(area, "title", lang), ha="center", va="center", fontsize=23, color=fg, weight="bold")
    tb.text(.5, .5, f"{t('rain_title', lang)} · {y0}–{y1}", ha="center", va="center", fontsize=14, color=fg)
    tb.text(.5, .2, area_text(area, "subtitle", lang), ha="center", va="center", fontsize=11, color=fg)

    ax = fig.add_subplot(gs[1, 0])
    im = ax.imshow(grid, aspect="auto", cmap=cmap, vmin=0, vmax=np.nanpercentile(grid, 98) if np.isfinite(grid).any() else 1,
                   interpolation="nearest")
    ax.set_xticks(range(12))
    ax.set_xticklabels(MONTHS)
    step = 5 if len(years) > 20 else 1
    ax.set_yticks(range(0, len(years), step))
    ax.set_yticklabels(years[::step])
    ax.tick_params(colors=fg, labelsize=8.5)
    for s in ax.spines.values():
        s.set_visible(False)
    onset = [(cal[y]["onset_month"] - 1, y - y0) for y in years if y in cal and cal[y]["onset_month"]]
    end = [(cal[y]["end_month"] - 1, y - y0) for y in years if y in cal and cal[y]["end_month"]]
    if onset:
        ax.scatter(*zip(*onset), marker=">", color=fg, s=14, label=t("rain_starts", lang))
        ax.scatter(*zip(*end), marker="<", color="#B5853B", s=14, label=t("rain_ends", lang))
    from common.events import parse as _p, months_in, draw_years, KIND_COLORS, footer_text, n_months, localized
    from matplotlib.patches import Rectangle
    evs = localized(_p({"events": meta.get("events", [])}), lang)
    for k, e in enumerate(evs):
        c = KIND_COLORS.get(e["kind"], fg)
        if n_months(e) <= 3:                          # short events (storms): outline their months
            for yy, mm in months_in(e):
                if y0 <= yy <= y1:
                    ax.add_patch(Rectangle((mm - 1.5, yy - y0 - .5), 1, 1, fill=False, lw=1.4, edgecolor=c))
        else:                                         # long events: a bar beside the years
            a, b = max(e["start"][0], y0), min(e["end"][0], y1)
            if a <= b:
                x = 11.75 + .18 * (k % 3)
                ax.plot([x, x], [a - y0 - .45, b - y0 + .45], color=c, lw=2.5, clip_on=False,
                        solid_capstyle="butt")
    ax.set_xlim(-.5, 11.5)
    ax.set_title(t("rain_calendar", lang, mm=num(meta["onset_mm"], "g", cm)), color=fg,
                 fontsize=10.5, loc="left")
    cb = fig.colorbar(im, ax=ax, fraction=.04, pad=.07, format=tick_formatter(",.0f", cm))
    cb.ax.tick_params(colors=fg, labelsize=8)
    cb.outline.set_visible(False)
    ax.legend(loc="lower center", bbox_to_anchor=(.5, -.07), ncol=2, frameon=False, labelcolor=fg, fontsize=8.5)

    right = gs[1, 1].subgridspec(2, 1, hspace=.35)
    a1 = fig.add_subplot(right[0])
    ys = [y for y in years if y in cal]
    a1.plot(ys, [cal[y]["onset_month"] or np.nan for y in ys], color=fg, marker="o", ms=3, lw=1.2,
            label=t("rain_starts", lang))
    a1.plot(ys, [cal[y]["end_month"] or np.nan for y in ys], color="#B5853B", marker="o", ms=3, lw=1.2,
            label=t("rain_ends", lang))
    a1.set_yticks(range(1, 13))
    a1.set_yticklabels(MONTHS)
    a1.invert_yaxis()
    a1.set_title(t("rain_moved", lang), color=fg, fontsize=10.5, loc="left")
    a1.legend(frameon=False, labelcolor=fg, fontsize=8.5)
    a2 = fig.add_subplot(right[1])
    ntot = sum(n[0] for n in normals.values() if n) if all(normals.values()) else None
    if ntot:
        dev = [100 * (cal[y]["total_mm"] / ntot - 1) for y in ys]
        a2.bar(ys, dev, color=["#4F8FA6" if d >= 0 else "#C9A227" for d in dev], width=.8)
        a2.axhline(0, color=fg, lw=.6)
        a2.yaxis.set_major_formatter(tick_formatter("g", cm))
        a2.set_title(t("rain_vs_normal", lang, a=meta["baseline"][0], b=meta["baseline"][1]), color=fg,
                     fontsize=10.5, loc="left")
    for a in (a1, a2):
        if evs:
            draw_years(a, evs, y0, y1, fg, label=False)   # long axis: shading only; names in the footer
        a.set_facecolor(bg)
        a.tick_params(colors=fg, labelsize=8.5)
        for s in ("top", "right"):
            a.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            a.spines[s].set_color(fg)
    f = fig.add_subplot(gs[2, :])
    f.axis("off")
    lines = [t("rain_foot", lang, dataset=meta["dataset"], doi=meta["doi"], pixels=meta["valley_pixels"],
               version=_version()).replace("0.05°", num(0.05, ".2f", cm) + "°")]
    if evs:
        lines += [t("rain_events", lang), footer_text(evs, 150, lang)]
    f.text(.5, .9, "\n".join(lines), ha="center", va="top", fontsize=7.5, color=fg, linespacing=1.45)
    from common.poster_sign import sign
    sign(fig, fg)                                     # logo + name from render.signature
    paths = []
    for fmt in r["formats"]:
        p = Path(f"{base}.{fmt}")
        fig.savefig(p, dpi=r["dpi"])
        paths.append(p)
    plt.close(fig)
    return paths
