"""The green pulse of the valley floor: yearly indicator lines, one line per sensor
(never merged), hollow markers for low-coverage years, ICF map years marked."""
from pathlib import Path

VERSION_FILE = Path(__file__).resolve().parents[2] / "VERSION"
PANELS = [("dry", "ndvi", "panel_dry_ndvi"),           # titles: keys of catalogs/labels/labels.csv
          ("wet", "ndvi", "panel_wet_ndvi"),
          ("wet-dry", "ndvi_swing", "panel_swing"),
          ("dry", "ndmi", "panel_dry_ndmi")]
NAMES = {"sentinel2": "Sentinel-2 (10 m)", "landsat": "Landsat 8/9 (30 m)"}


def _version():
    try:
        return VERSION_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return "unknown"


def _axes_format(ax, use_comma=False):
    """Y ticks with as many decimals as the range needs, so labels never repeat."""
    import math
    from matplotlib.ticker import MaxNLocator
    from common.i18n import tick_formatter
    ax.yaxis.set_major_locator(MaxNLocator(6, min_n_ticks=3))
    lo, hi = ax.get_ylim()
    span = abs(hi - lo) or 1.0
    step = span / 6
    dec = max(2, min(4, -int(math.floor(math.log10(step)))))
    ax.yaxis.set_major_formatter(tick_formatter(f".{dec}f", use_comma))


def _with_gaps(xs, ys, step=1):
    """Insert a break (NaN) wherever consecutive x values are more than `step` apart, so a line never
    bridges a missing month or year (v0.12.12)."""
    ox, oy = [], []
    for i, (x, y) in enumerate(zip(xs, ys)):
        if i and x - xs[i - 1] > step:
            ox.append(xs[i - 1] + step)
            oy.append(float("nan"))
        ox.append(x)
        oy.append(y)
    return ox, oy


def is_monthly(meta):
    """True when every season is a single month (e.g. m01..m12)."""
    seas = meta.get("seasons", {})
    return bool(seas) and all(len(v["months"]) == 1 for v in seas.values())


def render(cfg, area, rows, meta, base):
    """One poster per language in render.languages (English keeps the plain file name)."""
    from common.i18n import languages, poster_path
    one = render_monthly if is_monthly(meta) else render_seasonal
    paths = []
    for lang in languages(cfg):
        paths += one(cfg, area, rows, meta, poster_path(cfg, base, lang), lang)
    return paths


def render_seasonal(cfg, area, rows, meta, base, lang="en"):
    import matplotlib.pyplot as plt
    from common.i18n import t, area_text, comma, season_text, months as month_names
    from common.poster_style import style
    r = style(cfg)                                    # defaults if the config leaves them out
    pcfg = r.get("posters", {}).get("vegetation", {})
    bg, fg = r["background"], r["title_color"]
    colors = {"sentinel2": "#2F6B3A", "landsat": "#B5853B", **(pcfg.get("colors") or {})}
    marks = [int(y) for y in pcfg.get("mark_years", [2014, 2018, 2024])]
    from common.events import parse, draw_years, footer_text, localized
    events = localized(parse({"events": meta.get("events", [])}), lang)
    n_ev = len(meta.get("events", []))
    n_lines = 1 + min(3, len(meta.get("source_notes", []))) + (1 + n_ev if n_ev else 0)
    foot_in = .75 + .21 * n_lines                      # legend row + text lines, in inches
    fig_h = 9.7 + foot_in                              # +0.5 in: room between title lines (v0.12.15)
    fig = plt.figure(figsize=(14, fig_h))
    fig.patch.set_facecolor(bg)
    gs = fig.add_gridspec(4, 2, height_ratios=[1.5, 3, 3, foot_in * 6.7 / 8.4], left=.07, right=.97, bottom=.01,
                          top=.97, hspace=.6, wspace=.16)
    tb = fig.add_subplot(gs[0, :])
    tb.axis("off")
    y0, y1 = meta["years"]
    tb.text(.5, .86, area_text(area, "title", lang), ha="center", va="center", fontsize=23, color=fg, weight="bold")
    span_txt = f"{y0}" if y0 == y1 else f"{y0}–{y1}"
    tb.text(.5, .5, f"{t('veg_title_seasonal', lang)} · {span_txt}", ha="center", va="center",
            fontsize=14, color=fg)
    tb.text(.5, .2, area_text(area, "subtitle", lang), ha="center", va="center", fontsize=11, color=fg)
    handles = {}
    for i, (season, index, title_key) in enumerate(PANELS):
        title = t(title_key, lang)
        ax = fig.add_subplot(gs[1 + i // 2, i % 2])
        ax.set_facecolor(bg)
        for s in meta["series"]:
            pts = sorted((int(rw[2]), rw[5], rw[-2]) for rw in rows
                         if rw[1] == s and rw[3] == season and rw[4] == index and rw[5] is not None)
            if not pts:
                continue
            xs, ys = _with_gaps([p[0] for p in pts], [p[1] for p in pts], step=1)   # break at missing years
            line, = ax.plot(xs, ys, color=colors.get(s, "#666666"), lw=1.8, label=NAMES.get(s, s))
            handles[s] = line
            inc = [(x, y) for x, y, f in pts if "incomplete" in f]
            if inc:
                ax.scatter(*zip(*inc), marker="D", facecolor=bg, edgecolor=colors.get(s, "#666666"), s=30, zorder=4)
            good = [(x, y) for x, y, f in pts if "low_coverage" not in f and "incomplete" not in f]
            low = [(x, y) for x, y, f in pts if "low_coverage" in f and "incomplete" not in f]
            noted = [(x, y) for x, y, f in pts if "source_note" in f]
            if noted:
                ax.scatter(*zip(*noted), marker="x", color=fg, s=30, zorder=4, linewidths=1)
            if good:
                ax.scatter(*zip(*good), color=colors.get(s, "#666666"), s=22, zorder=3)
            if low:
                ax.scatter(*zip(*low), facecolor=bg, edgecolor=colors.get(s, "#666666"), s=26, zorder=3)
        for m in marks:
            if y0 <= m <= y1:
                ax.axvline(m, color=fg, lw=.6, ls=":", alpha=.6)
        nrows = draw_years(ax, events, y0, y1, fg, label=True) if events else 0
        ax.set_title(title, color=fg, fontsize=11, loc="left", pad=6 + 13 * nrows)
        ax.tick_params(colors=fg, labelsize=8.5)
        _axes_format(ax, comma(cfg, lang))
        ax.set_xlim(y0 - .5, y1 + .5)
        step = 1 if y1 - y0 <= 13 else 2
        ax.set_xticks(list(range(y0, y1 + 1, step)))
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(fg)
        ax.set_ylabel(t("median_floor", lang), color=fg, fontsize=8.5)
    from matplotlib.lines import Line2D
    extra = [Line2D([], [], color=fg, lw=.6, ls=":", label=t("legend_icf_years", lang)),
             Line2D([], [], marker="x", ls="", color=fg, label=t("legend_source_note", lang)),
             Line2D([], [], marker="o", ls="", markerfacecolor=bg, markeredgecolor=fg,
                    label=t("legend_low_cover", lang))]
    if any("incomplete" in str(rw[-2]) and rw[5] is not None for rw in rows):    # only if a diamond is drawn
        extra.append(Line2D([], [], marker="D", ls="", markerfacecolor=bg, markeredgecolor=fg,
                            label=t("legend_incomplete", lang)))
    legend_handles = list(handles.values()) + extra
    f = fig.add_subplot(gs[3, :])
    f.axis("off")
    mn = month_names(lang)
    seas = "; ".join(f"{season_text(k, lang)}: {t('months_word', lang)} {', '.join(mn[m - 1] for m in v['months'])}"
                     for k, v in meta["seasons"].items())
    lines = [t("veg_foot_seasonal", lang, seasons=seas, version=_version())]
    # source notes are the user's own text from the config: shown as written
    lines += [f"{t('note_word', lang)} ({n['sensor']} {n['year']} {season_text(n['season'], lang)}): {n['note']}"
              for n in meta.get("source_notes", [])[:3]]
    if events:
        lines += [t("events_word", lang) + ":", footer_text(events, 150, lang)]
    f.legend(handles=legend_handles, loc="upper center", bbox_to_anchor=(.5, 1.02), ncol=5, frameon=False,
             labelcolor=fg, fontsize=9)
    f.text(.5, 1 - .5 / foot_in, "\n".join(lines), ha="center", va="top", fontsize=7.5, color=fg, linespacing=1.45,
           transform=f.transAxes)
    from common.poster_sign import sign
    sign(fig, fg)                                     # logo + name from render.signature
    paths = []
    for fmt in r["formats"]:
        p = Path(f"{base}.{fmt}")
        fig.savefig(p, dpi=r["dpi"])
        paths.append(p)
    plt.close(fig)
    return paths


MONTH_NAMES = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()   # English; see i18n.months


def render_monthly(cfg, area, rows, meta, base, lang="en"):
    """Year-round curves: one line per year, January to December, NDVI and NDMI; one panel row per sensor."""
    import matplotlib.pyplot as plt
    from common.i18n import t, area_text, comma, tick_formatter, months as month_names
    from common.poster_style import style
    r = style(cfg)                                    # defaults if the config leaves them out
    bg, fg = r["background"], r["title_color"]
    month_of = {k: v["months"][0] for k, v in meta["seasons"].items()}
    series = [s for s in meta["series"] if any(rw[1] == s for rw in rows)]
    years = sorted({int(rw[2]) for rw in rows})
    import matplotlib
    cmap = matplotlib.colormaps[r.get("posters", {}).get("vegetation", {}).get("year_colormap", "viridis")]
    top = float(r.get("posters", {}).get("vegetation", {}).get("year_colormap_max", .8))   # avoid pale end on cream paper
    colors = {y: cmap(top * i / max(1, len(years) - 1)) for i, y in enumerate(years)}
    from common.events import parse as _p, footer_text as _ft, localized
    evs = localized(_p({"events": meta.get("events", [])}), lang)
    foot_in = .5 + (.19 * (len(evs) + 1) if evs else 0)        # credit line + "Events:" + one line per event
    fig = plt.figure(figsize=(14, 3.6 * len(series) + 2.4 + foot_in))
    fig.patch.set_facecolor(bg)
    gs = fig.add_gridspec(len(series) + 2, 2, height_ratios=[1.05] + [3] * len(series) + [foot_in * 1.25],
                          left=.07, right=.86, bottom=.02, top=.97, hspace=.45, wspace=.18)
    tb = fig.add_subplot(gs[0, :])
    tb.axis("off")
    tb.text(.55, .86, area_text(area, "title", lang), ha="center", va="center", fontsize=23, color=fg, weight="bold")
    span = f"{years[0]}–{years[-1]}" if years[-1] != years[0] else str(years[0])
    tb.text(.55, .5, f"{t('veg_title_monthly', lang)} · {span}", ha="center",
            va="center", fontsize=14, color=fg)
    tb.text(.55, .2, area_text(area, "subtitle", lang), ha="center", va="center", fontsize=11, color=fg)
    from vegetation.veg_poster import NAMES
    for i, s in enumerate(series):
        for j, (index, title) in enumerate((("ndvi", t("greenness", lang)), ("ndmi", t("moisture", lang)))):
            ax = fig.add_subplot(gs[1 + i, j])
            ax.set_facecolor(bg)
            for y in years:
                pts = sorted((month_of[rw[3]], rw[5], rw[-2]) for rw in rows
                             if rw[1] == s and int(rw[2]) == y and rw[4] == index and rw[3] in month_of
                             and rw[5] is not None)
                if not pts:
                    continue
                xs, ys = _with_gaps([p[0] for p in pts], [p[1] for p in pts], step=1)   # no line across missing months
                ax.plot(xs, ys, color=colors[y], lw=1.6, marker="o", ms=3, label=str(y))
                low = [(m, v) for m, v, f in pts if "low_coverage" in f and "incomplete" not in f]
                if low:
                    ax.scatter(*zip(*low), facecolor=bg, edgecolor=colors[y], s=28, zorder=3)
                inc = [(m, v) for m, v, f in pts if "incomplete" in f]
                if inc:
                    ax.scatter(*zip(*inc), marker="D", facecolor=bg, edgecolor=colors[y], s=34, zorder=4)
            ax.set_xticks(range(1, 13))
            ax.set_xticklabels(month_names(lang))
            ax.set_xlim(.5, 12.5)
            ax.yaxis.set_major_formatter(tick_formatter(".2f", comma(cfg, lang)))
            ax.set_title(f"{title} · {NAMES.get(s, s)}", color=fg, fontsize=11, loc="left")
            ax.tick_params(colors=fg, labelsize=8.5)
            for sp in ("top", "right"):
                ax.spines[sp].set_visible(False)
            for sp in ("left", "bottom"):
                ax.spines[sp].set_color(fg)
            ax.set_ylabel(t("median_floor", lang), color=fg, fontsize=8.5)
            if i == 0 and j == 1:
                ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1), frameon=False, labelcolor=fg, fontsize=9,
                          title=t("year", lang))
                ax.get_legend().get_title().set_color(fg)
    f = fig.add_subplot(gs[-1, :])
    f.axis("off")
    lines = [t("veg_foot_monthly", lang) + " · "
             + (t("key_diamond_month", lang) + " · "
                if any("incomplete" in str(rw[-2]) and rw[5] is not None for rw in rows) else "")
             + t("key_gap_month", lang) + " · "
             f"Planetary Computer STAC · SDG15-HND-VALLEYS v{_version()}"]
    if evs:
        lines += [t("events_word", lang) + ":", _ft(evs, 150, lang)]                  # one wrapped line per event, never cut off
    f.text(.5, .85, "\n".join(lines), ha="center", va="top", fontsize=7.5, color=fg, linespacing=1.45,
           transform=f.transAxes)
    from common.poster_sign import sign
    sign(fig, fg)                                     # logo + name from render.signature
    paths = []
    for fmt in r["formats"]:
        p = Path(f"{base}.{fmt}")
        fig.savefig(p, dpi=r["dpi"])
        paths.append(p)
    plt.close(fig)
    return paths
