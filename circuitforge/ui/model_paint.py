"""Draws the physical-model pictures from circuitforge.models with QPainter."""

from __future__ import annotations

import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient

from .. import models as M


def qcolor(value: str | None) -> QColor | None:
    """#RRGGBB or #RRGGBBAA (CSS order; Qt reads 8 digits as #AARRGGBB)."""
    if not value:
        return None
    if len(value) == 9:
        c = QColor(value[:7])
        c.setAlpha(int(value[7:], 16))
        return c
    return QColor(value)


def paint_art(p: QPainter, items: list[dict], status: str, vals: dict, now: float | None = None) -> None:
    """Paint a drawing into its 100 x 80 box. The caller sets up the transform."""
    now = time.monotonic() if now is None else now
    on = status in M.ON_STATES
    for it in items:
        _draw(p, it, on, status, vals, now)


def _draw(p: QPainter, it: dict, on: bool, status: str, vals: dict, now: float) -> None:
    if not M.check(it.get("when"), status, vals):
        return
    t = it["t"]
    if t == "group":
        p.save()
        if it.get("spin") and on:
            cx, cy = it["cx"], it["cy"]
            p.translate(cx, cy)
            p.rotate((now * it["spin"]) % 360)
            p.translate(-cx, -cy)
        for sub in it["items"]:
            _draw(p, sub, on, status, vals, now)
        p.restore()
        return
    if t == "glow":
        g = QRadialGradient(QPointF(it["cx"], it["cy"]), it["rad"])
        c = qcolor(it["color"])
        c0 = QColor(c)
        c0.setAlpha(120)
        c1 = QColor(c)
        c1.setAlpha(0)
        g.setColorAt(0, c0)
        g.setColorAt(1, c1)
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(it["cx"], it["cy"]), it["rad"], it["rad"])
        return
    if t == "text":
        color = it.get("on_color") if on and it.get("on_color") else it.get("color")
        f = QFont()
        f.setPointSizeF(it.get("size", 8) * 0.75)
        f.setBold(bool(it.get("bold", True)))
        p.setFont(f)
        p.setPen(qcolor(color))
        text = M.fill_text(it["text"], vals)
        r = QRectF(it["x"] - 60, it["y"] - it.get("size", 8), 120, it.get("size", 8) * 1.4)
        align = {"center": Qt.AlignHCenter, "left": Qt.AlignLeft, "right": Qt.AlignRight}[it.get("align", "center")]
        if it.get("align") == "left":
            r.moveLeft(it["x"])
        p.drawText(r, align | Qt.AlignVCenter, text)
        return

    fill = it.get("on_fill") if on and it.get("on_fill") else it.get("fill")
    stroke = it.get("on_stroke") if on and it.get("on_stroke") else it.get("stroke")
    pen = QPen(qcolor(stroke), it.get("sw", 1.5), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin) if stroke else Qt.NoPen
    p.setPen(pen)
    p.setBrush(qcolor(fill) if fill else Qt.NoBrush)
    if t == "rect":
        w = it["w"]
        if it.get("level") == "charge":
            w = w * max(0.0, min(1.0, float(vals.get("_level", 0))))
            if w <= 0.2:
                return
        r = QRectF(it["x"], it["y"], w, it["h"])
        rad = it.get("r", 0)
        if rad:
            p.drawRoundedRect(r, rad, rad)
        else:
            p.drawRect(r)
    elif t == "circle":
        p.drawEllipse(QPointF(it["cx"], it["cy"]), it["rad"], it["rad"])
    elif t == "ellipse":
        p.drawEllipse(QPointF(it["cx"], it["cy"]), it["rx"], it["ry"])
    elif t == "line":
        (x1, y1), (x2, y2) = it["pts"]
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    elif t == "poly":
        poly = QPolygonF([QPointF(x, y) for x, y in it["pts"]])
        if it.get("closed", True):
            p.drawPolygon(poly)
        else:
            p.setBrush(Qt.NoBrush)
            p.drawPolyline(poly)
