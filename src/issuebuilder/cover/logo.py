"""Helpers for placing a project logo on a generated cover page."""
from __future__ import annotations

import io
from pathlib import Path

from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from ..pdfops.compose import Layer, overlay_page


def add_logo(page: Path, logo: Path, target: Path, width_pt: float, height_pt: float,
             position: str) -> Path:
    """Overlay a proportionally scaled logo and return the resulting PDF path."""
    if not logo.is_file():
        return page
    reader = ImageReader(str(logo))
    image_w, image_h = reader.getSize()
    if position == "watermark":
        max_w, max_h = width_pt * .42, height_pt * .42
    elif position in ("top_left", "top_right"):
        max_w, max_h = width_pt * .16, height_pt * .10
    else:
        max_w, max_h = width_pt * .24, height_pt * .16
    scale = min(max_w / image_w, max_h / image_h)
    draw_w, draw_h = image_w * scale, image_h * scale
    if position == "top_left":
        x, y = width_pt * .06, height_pt - draw_h - height_pt * .045
    elif position == "middle":
        x, y = (width_pt - draw_w) / 2, (height_pt - draw_h) / 2
    elif position == "watermark":
        x, y = (width_pt - draw_w) / 2, (height_pt - draw_h) / 2
    else:
        x, y = width_pt - draw_w - width_pt * .06, height_pt - draw_h - height_pt * .045
    data = io.BytesIO()
    c = canvas.Canvas(data, pagesize=(width_pt, height_pt))
    if position == "watermark":
        c.saveState()
        c.setFillAlpha(.18)
        c.setStrokeAlpha(.18)
    c.drawImage(reader, x, y, draw_w, draw_h, mask="auto", preserveAspectRatio=True)
    if position == "watermark":
        c.restoreState()
    c.showPage()
    c.save()
    overlay_page(page, [Layer(data.getvalue())], target)
    return target
