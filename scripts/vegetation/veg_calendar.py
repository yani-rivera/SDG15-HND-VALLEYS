"""Green calendar (v0.12.12): years x months grid of the valley-floor median, one panel per index
(NDVI greenness, NDMI moisture) and one row of panels per sensor. Laid out like the rain calendar
(rain_poster.py) so the two can be read square by square.

Only for monthly runs (every season is one month). Empty squares = no clear view that month;
a dot = low clear-sky coverage; a diamond = month not finished yet. Storm events (<= 3 months)
are outlined, longer events are bars at the right edge, as on the rain calendar.
"""
import numpy as np

from vegetation.veg_poster import NAMES, _version

PANELS = (("ndvi", "greenness", ["#B9925A", "#D8C88E", "#9DBF7E", "#4F8C4A", "#1E5531"]),
          ("ndmi", "moisture", ["#B9925A", "#E2D3A3", "#9CC3B8", "#4F8FA6", "#1F3F6B"]))


def is_monthly(meta):
    seasons = meta.get("seasons") or {}
    return bool(seasons) and all(len(v["months"]) == 1 for v in seasons.values())


def grid(rows, sensor, index, years, month_of):
    """(values, flags) arrays of shape (len(years), 12) for one sensor and index."""
    vals = np.full((len(years), 12), np.nan)
    flags = np.full((len(years), 12), "", dtype=object)
    pos = {y: i for i, y in enumerate(years)}
    for rw in rows:
        if rw[1] != sensor or rw[4] != index or rw[3] not in month_of or rw[5] is None:
            continue
        y = int(rw[2])
        if y in pos:
            vals[pos[y], month_of[rw[3]] - 1] = rw[5]
            flags[pos[y], month_of[rw[3]] - 1] = str(rw[-2])
    return vals, flags


def render(cfg, area, rows, meta, base):
    """One calendar per language in render.languages (English keeps the plain file name)."""
    from common.i18n import languages, poster_path
    paths = []
    for lang in languages(cfg):
        paths += render_one(cfg, area, rows, meta, poster_path(cfg, base, lang), lang)
    return paths


def render_one(cfg, area, rows, meta, base, lang="en"):
    import matplotlib.pyplot as plt
    from common.i18n import t, area_text, comma, tick_formatter, months as month_names
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import Rectangle
    from common.poster_style import style, save
    from common.events import parse as parse_events, months_in, n_months, KIND_COLORS, footer_text, localized
    r = style(cfg)
    bg, fg = r["background"], r["title_color"]
    month_of = {k: v["months"][0] for k, v in meta["seasons"].items()}
    series = [s for s in meta["series"] if any(rw[1] == s for rw in rows)]
    years = sorted({int(rw[2]) for rw in rows if rw[1] in series})
    if not series or not years:
        return []
    evs = localized(parse_events({"events": meta.get("events", [])}), lang)
    row_h = max(2.6, .32 * len(years) + 1.2)
    foot_in = .55 + (.19 * (len(evs) + 1) if evs else 0)
    fig_h = 1.5 + row_h * len(series) + foot_in
    fig = plt.figure(figsize=(14, fig_h))
    fig.patch.set_facecolor(bg)
    gs = fig.add_gridspec(len(series) + 2, 2, height_ratios=[1.5] + [row_h] * len(series) + [foot_in],
                          left=.07, right=.95, top=.98, bottom=.01, hspace=.35, wspace=.25)
    tb = fig.add_subplot(gs[0, :])
    tb.axis("off")
    tb.text(.5, .84, area_text(area, "title", lang), ha="center", va="center", fontsize=23, color=fg, weight="bold")
    span = f"{years[0]}–{years[-1]}" if years[-1] != years[0] else str(years[0])
    tb.text(.5, .5, f"{t('veg_title_calendar', lang)} · {span}", ha="center", va="center",
            fontsize=14, color=fg)
    tb.text(.5, .2, area_text(area, "subtitle", lang), ha="center", va="center", fontsize=11, color=fg)
    any_low = any_inc = False
    for i, s in enumerate(series):
        for j, (index, title_key, cols) in enumerate(PANELS):
            title = t(title_key, lang)
            ax = fig.add_subplot(gs[1 + i, j])
            ax.set_facecolor(bg)
            vals, flags = grid(rows, s, index, years, month_of)
            fin = vals[np.isfinite(vals)]
            vmin, vmax = (np.percentile(fin, 2), np.percentile(fin, 98)) if fin.size else (0, 1)
            cmap = LinearSegmentedColormap.from_list(index, cols)
            cmap.set_bad(bg)
            im = ax.imshow(np.ma.masked_invalid(vals), aspect="auto", cmap=cmap, vmin=vmin, vmax=vmax,
                           interpolation="nearest")
            for (yi, mi), f in np.ndenumerate(flags):
                if not np.isfinite(vals[yi, mi]):
                    continue
                if "incomplete" in f:
                    ax.scatter(mi, yi, marker="D", s=26, facecolor="none", edgecolor=fg, lw=1, zorder=4)
                    any_inc = True
                elif "low_coverage" in f:
                    ax.scatter(mi, yi, marker="o", s=10, color=fg, zorder=4)
                    any_low = True
            for k, e in enumerate(evs):                      # same event marks as the rain calendar
                c = KIND_COLORS.get(e["kind"], fg)
                if n_months(e) <= 3:
                    for yy, mm in months_in(e):
                        if yy in years:
                            ax.add_patch(Rectangle((mm - 1.5, years.index(yy) - .5), 1, 1, fill=False, lw=1.4,
                                                   edgecolor=c, zorder=5))
                else:
                    inside = [y for y in years if e["start"][0] <= y <= e["end"][0]]
                    if inside:
                        x = 11.75 + .18 * (k % 3)
                        ax.plot([x, x], [years.index(inside[0]) - .45, years.index(inside[-1]) + .45], color=c,
                                lw=2.5, clip_on=False, solid_capstyle="butt")
            ax.set_xlim(-.5, 11.5)
            ax.set_xticks(range(12))
            ax.set_xticklabels(month_names(lang))
            ax.set_yticks(range(len(years)))
            ax.set_yticklabels(years)
            ax.tick_params(colors=fg, labelsize=8.5)
            for sp in ax.spines.values():
                sp.set_visible(False)
            ax.set_title(f"{title} · {NAMES.get(s, s)}", color=fg, fontsize=11, loc="left")
            cb = fig.colorbar(im, ax=ax, fraction=.035, pad=.06, format=tick_formatter(".2f", comma(cfg, lang)))
            cb.ax.tick_params(colors=fg, labelsize=8)
            cb.outline.set_visible(False)
            cb.set_label(t("median_floor", lang), color=fg, fontsize=8)
    f = fig.add_subplot(gs[-1, :])
    f.axis("off")
    keys = [t("key_empty_month", lang)]
    if any_low:
        keys.append(t("key_dot_low", lang))
    if any_inc:
        keys.append(t("key_diamond_month", lang))
    lines = [" · ".join([t("cal_foot", lang)] + keys + [t("cal_scale", lang), t("never_merged", lang),
                                                       f"Planetary Computer STAC · SDG15-HND-VALLEYS v{_version()}"])]
    if evs:
        lines += [t("cal_events", lang), footer_text(evs, 150, lang)]
    f.text(.5, .95, "\n".join(lines), ha="center", va="top", fontsize=7.5, color=fg, linespacing=1.45,
           transform=f.transAxes)
    from common.poster_sign import sign
    sign(fig, fg)
    paths = save(fig, base, r)
    plt.close(fig)
    return paths
