"""Shared poster settings with safe defaults (v0.12.12).

The chart posters (vegetation, rain, land-use change, calendars, change maps) read
render.background, render.title_color, render.formats and render.dpi. A short config (e.g. a
series-only config) may leave them out: the posters then use the project's cream paper and ink
instead of stopping at the last step.
"""

DEFAULTS = {"background": "#f3ecdd", "title_color": "#2b2620", "formats": ["png"], "dpi": 200}


def style(cfg):
    """render settings merged over the defaults; 'auto' colours fall back to the defaults here
    (they are resolved by the Tanaka theme only in full runs)."""
    r = dict(cfg.get("render") or {})
    out = {**DEFAULTS, **r}
    for k in ("background", "title_color"):
        if str(out.get(k, "")).lower().startswith("auto") or not out.get(k):
            out[k] = DEFAULTS[k]
    if isinstance(out["formats"], str):
        out["formats"] = [out["formats"]]
    return out


def save(fig, base, r):
    """Save the figure in every configured format; returns the paths."""
    from pathlib import Path
    paths = []
    for fmt in r["formats"]:
        p = Path(f"{base}.{fmt}")
        fig.savefig(p, dpi=r["dpi"], facecolor=fig.get_facecolor())
        paths.append(p)
    return paths
