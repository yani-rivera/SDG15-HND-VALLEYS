"""Signature (logo + text line) on the chart posters: vegetation, rainfall, land-use change.

Uses the same `render.signature` settings as the Tanaka map (tanaka_pipeline/signature.py):
text (default from CITATION.cff), logo, logo_height_in, logo_tint, corner, opacity, show.

The poster is made taller by a thin strip at the bottom and every panel is moved up, so the
signature never covers the charts or the footer text. corner: bottom-left puts it on the
left; any other corner puts it on the right; show: false leaves the poster unsigned.
"""
from tanaka_pipeline import signature


def _reserve(fig, pad_in):
    """Add pad_in inches at the bottom of the figure, keeping every panel where it was."""
    w, h = fig.get_size_inches()
    new_h = h + pad_in
    # lock the layout first: gridspec positions would otherwise be recomputed for the new size
    boxes = [(ax, ax.get_position()) for ax in fig.axes]
    texts = [(t, t.get_position()) for t in fig.texts]
    fig.set_size_inches(w, new_h, forward=True)
    for ax, b in boxes:
        ax.set_position([b.x0, (b.y0 * h + pad_in) / new_h, b.width, b.height * h / new_h])
    for t, (x, y) in texts:
        t.set_position((x, (y * h + pad_in) / new_h))
    return new_h


def sign(fig, fg):
    """Draw the configured signature in a strip under the poster. Returns True if drawn."""
    sc = signature.CURRENT
    if not sc or not sc.get("show") or not (sc.get("text") or sc.get("_logo")):
        return False
    logo_h = float(sc.get("logo_height_in", 0.3)) if sc.get("_logo") else 0.0
    pad = max(logo_h, sc["size_pt"] / 72) + 0.25
    fig_h = _reserve(fig, pad)
    fig_w = fig.get_figwidth()
    left = sc.get("corner") == "bottom-left"
    margin_in, gap_in = 0.35, 0.08
    y = (pad / 2) / fig_h
    x_in = margin_in if left else fig_w - margin_in
    if sc.get("_logo"):
        img = signature._logo_image(sc, fg)
        logo_w_in = logo_h * img.shape[1] / img.shape[0]
        x0_in = x_in if left else x_in - logo_w_in        # a small axes sized in inches: exact at any dpi
        lax = fig.add_axes([x0_in / fig_w, (pad - logo_h) / 2 / fig_h, logo_w_in / fig_w, logo_h / fig_h])
        lax.imshow(img, alpha=min(1.0, sc["opacity"] + .3), interpolation="antialiased")
        lax.set_axis_off()
        lax.set_gid("signature_logo")
        x_in = x_in + logo_w_in + gap_in if left else x_in - logo_w_in - gap_in
    if sc.get("text"):
        fig.text(x_in / fig_w, y, sc["text"], ha="left" if left else "right", va="center", color=fg,
                 fontsize=sc["size_pt"] + 1, alpha=min(1.0, sc["opacity"] + .3), gid="signature")
    return True


def configure(cfg):
    """Load render.signature for runs that do not go through run.py (run_series)."""
    return signature.configure(cfg)
