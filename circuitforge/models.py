"""Physical-model drawings for every part.

Each part is drawn from simple vector primitives in a 100 x 80 box. The same data drives the
desktop canvas (Qt) and the Android app (HTML canvas), so both look the same. These are
original illustrations of the kind of object each part is, not copies of the game's art.

A primitive is a dict with "t" (type) and its geometry. Optional keys:
  fill, stroke, sw (stroke width), r (corner radius)
  when      only draw when the condition holds (see below)
  on_fill / on_stroke   colors to use while the part is on
  level     "charge": a rect whose width follows the battery's charge
  text      for "text" primitives; {tokens} are filled from live values
  spin      for "group": degrees per second it turns while the part is on

Conditions: "on", "off", "under", "charging", "open", "closed", "p:<param>" (param is truthy),
"!p:<param>", "has:<param>" (int param > 0). A list means all of them.
"""

from __future__ import annotations

import math

OUT = "#15171b"
METAL = "#8a929c"
METAL_D = "#5a616b"
METAL_DD = "#3a3f47"
PLASTIC = "#2e3239"
WHITE = "#e4e6ea"
OFFWHITE = "#c9ccd1"
WOOD = "#8a643f"
GLASS = "#355f93"
RED = "#d9534f"
GREEN = "#3ecf8e"
YELLOW = "#f2c14e"
ORANGE = "#ff9f43"
LIGHT = "#fff1b8"
SCREEN = "#0f2219"
SCREEN_ON = "#5dff9b"
COPPER = "#b87333"
BLUE = "#4aa8ff"
LED_OFF = "#4a4f57"


# ---------------------------------------------------------------- primitive helpers
def R(x, y, w, h, fill=None, stroke=OUT, r=0, sw=1.5, **kw):
    return {"t": "rect", "x": x, "y": y, "w": w, "h": h, "fill": fill, "stroke": stroke, "r": r, "sw": sw, **kw}


def C(cx, cy, r, fill=None, stroke=OUT, sw=1.5, **kw):
    return {"t": "circle", "cx": cx, "cy": cy, "rad": r, "fill": fill, "stroke": stroke, "sw": sw, **kw}


def E(cx, cy, rx, ry, fill=None, stroke=OUT, sw=1.5, **kw):
    return {"t": "ellipse", "cx": cx, "cy": cy, "rx": rx, "ry": ry, "fill": fill, "stroke": stroke, "sw": sw, **kw}


def L(x1, y1, x2, y2, stroke=OUT, sw=2, **kw):
    return {"t": "line", "pts": [[x1, y1], [x2, y2]], "stroke": stroke, "sw": sw, **kw}


def P(pts, fill=None, stroke=OUT, sw=1.5, closed=True, **kw):
    return {"t": "poly", "pts": [[round(x, 2), round(y, 2)] for x, y in pts], "fill": fill, "stroke": stroke,
            "sw": sw, "closed": closed, **kw}


def A(cx, cy, r, start, sweep, stroke=OUT, sw=2, **kw):
    """Arc. Angles in degrees, 0 = east, counter-clockwise positive (screen y down is handled by renderers)."""
    pts = []
    n = max(6, int(abs(sweep) / 8))
    for i in range(n + 1):
        a = math.radians(start + sweep * i / n)
        pts.append((cx + r * math.cos(a), cy - r * math.sin(a)))
    return P(pts, None, stroke, sw, closed=False, **kw)


def T(x, y, text, size=8, color=WHITE, bold=True, align="center", **kw):
    return {"t": "text", "x": x, "y": y, "text": text, "size": size, "color": color, "bold": bold, "align": align, **kw}


def G(cx, cy, r, color=YELLOW, when="on"):
    """A soft glow, drawn behind the part while the condition holds."""
    return {"t": "glow", "cx": cx, "cy": cy, "rad": r, "color": color, "when": when}


def group(items, cx=50, cy=40, spin=0, **kw):
    return {"t": "group", "items": items, "cx": cx, "cy": cy, "spin": spin, **kw}


def rot(pts, cx, cy, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


def semicircle(cx, cy, r, up=True, n=14):
    pts = [(cx + r * math.cos(math.pi * i / n), cy - (r if up else -r) * math.sin(math.pi * i / n)) for i in range(n + 1)]
    return pts


def box(x=26, y=22, w=48, h=40, fill=PLASTIC, r=5):
    return R(x, y, w, h, fill, r=r)


def led(cx, cy, cond="on", on=GREEN, r=3):
    return C(cx, cy, r, LED_OFF, OUT, 1, on_fill=on) if cond == "on" else C(cx, cy, r, LED_OFF, OUT, 1)


def waves(cx, cy, color=YELLOW, n=3, start=-40, sweep=80, gap=6, r0=6, when="on"):
    return [A(cx, cy, r0 + i * gap, start, sweep, color, 1.8, when=when) for i in range(n)]


# ---------------------------------------------------------------- drawings
def _solar():
    quad = [(12, 22), (84, 12), (90, 50), (8, 58)]
    items = [G(84, 14, 16, YELLOW, "on"),
             R(46, 52, 8, 20, METAL_D), R(32, 70, 36, 6, METAL_DD, r=2),
             P(quad, GLASS)]
    (ax, ay), (bx, by), (cx_, cy_), (dx, dy) = quad
    for f in (0.25, 0.5, 0.75):
        items.append(L(ax + (bx - ax) * f, ay + (by - ay) * f, dx + (cx_ - dx) * f, dy + (cy_ - dy) * f, "#24456e", 1.2))
    for f in (1 / 3, 2 / 3):
        items.append(L(ax + (dx - ax) * f, ay + (dy - ay) * f, bx + (cx_ - bx) * f, by + (cy_ - by) * f, "#24456e", 1.2))
    items.append(L(20, 26, 40, 23, "#9cc3f2", 1.2, when="on"))
    return items


def _wind():
    blade = [(50, 26), (47, 22), (50, 2), (53, 22)]
    blades = [P(rot(blade, 50, 26, a), WHITE) for a in (0, 120, 240)]
    return [P([(46, 78), (54, 78), (52, 28), (48, 28)], OFFWHITE), R(40, 74, 20, 5, METAL_D, r=2),
            group(blades + [C(50, 26, 4, METAL)], 50, 26, spin=240)]


def _generator():
    return [R(14, 34, 72, 34, "#b5462f", r=5), R(22, 22, 40, 14, METAL_DD, r=4), C(54, 22, 3.2, METAL),
            R(70, 24, 8, 12, METAL_D, r=2), R(22, 42, 34, 18, "#8c3423", r=3),
            *[L(26 + i * 6, 44, 26 + i * 6, 58, "#6f281a", 1.5) for i in range(5)],
            C(24, 72, 6, METAL_DD), C(76, 72, 6, METAL_DD),
            C(72, 48, 4, LED_OFF, OUT, 1, on_fill=GREEN),
            *[P([(74, 22 - i * 7), (78, 18 - i * 7), (74, 14 - i * 7)], None, "#9aa0a8", 1.2, closed=False, when="on") for i in range(2)]]


def _waterwheel():
    spokes = [L(50 + 26 * math.cos(math.radians(a)), 40 + 26 * math.sin(math.radians(a)),
                50 - 26 * math.cos(math.radians(a)), 40 - 26 * math.sin(math.radians(a)), WOOD, 3) for a in (0, 45, 90, 135)]
    paddles = [P(rot([(46, 9), (54, 9), (54, 15), (46, 15)], 50, 40, a), WOOD) for a in range(0, 360, 45)]
    return [E(50, 74, 46, 6, "#2d5f8f", None), group([C(50, 40, 28, None, WOOD, 4), *spokes, *paddles, C(50, 40, 5, METAL_D)],
                                                    50, 40, spin=90),
            R(46, 40, 8, 36, METAL_DD)]


def _testgen():
    return [R(20, 18, 60, 52, PLASTIC, r=6), R(26, 24, 48, 40, "#1d2025", r=4),
            P([(54, 28), (40, 46), (49, 46), (44, 60), (60, 40), (51, 40), (56, 28)], YELLOW, OUT, 1, on_fill="#ffe08a"),
            T(50, 76, "TEST", 7, "#8f96a3")]


def _battery(x, y, w, h, label):
    t = max(5, w // 7)
    return [G(x + w / 2, y + h / 2, w * 0.6, GREEN, "charging"),
            R(x + w * 0.18, y - 5, t, 6, METAL_D, r=1), R(x + w * 0.82 - t, y - 5, t, 6, METAL_D, r=1),
            R(x, y, w, h, "#2b3a2f", r=5), R(x + 4, y + 4, w - 8, 8, "#22302a", r=2),
            R(x + 6, y + h - 16, w - 12, 9, "#14191c", r=2),
            R(x + 7, y + h - 15, w - 14, 7, GREEN, None, r=1.5, level="charge"),
            T(x + w / 2, y + h / 2 - 3, label, 9, "#a9e6c3"),
            T(x + w / 2, y + 10.5, "{charge}%", 6.5, "#a9e6c3"),
            P([(x + w - 10, y + 15), (x + w - 14, y + 21), (x + w - 11, y + 21), (x + w - 13, y + 27), (x + w - 7, y + 19),
               (x + w - 10, y + 19), (x + w - 8, y + 15)], YELLOW, None, when="charging")]


def _combiner():
    s = dict(stroke=METAL, on_stroke=YELLOW)
    return [box(24, 22, 52, 40), L(28, 32, 48, 42, sw=3, **s), L(28, 52, 48, 42, sw=3, **s), L(48, 42, 72, 42, sw=3, **s),
            C(48, 42, 3, METAL, None, on_fill=YELLOW)]


def _splitter():
    s = dict(stroke=METAL, on_stroke=YELLOW)
    return [box(24, 18, 52, 48), L(28, 42, 46, 42, sw=3, **s), L(46, 42, 72, 28, sw=3, **s), L(46, 42, 72, 42, sw=3, **s),
            L(46, 42, 72, 56, sw=3, **s), C(46, 42, 3, METAL, None, on_fill=YELLOW)]


def _branch():
    s = dict(stroke=METAL, on_stroke=YELLOW)
    return [box(24, 20, 52, 44), L(28, 34, 72, 34, sw=3, **s), L(46, 34, 60, 52, sw=3, **s), L(60, 52, 72, 52, sw=3, **s),
            T(56, 61, "{amount}", 6.5, "#8f96a3")]


def _switch(fill=OFFWHITE, smart=False):
    items = [R(32, 12, 36, 58, fill, r=5), R(45, 26, 10, 30, "#1b1d21", r=3),
             R(43, 22, 14, 16, WHITE, r=3, when="p:on"), R(43, 44, 14, 16, "#9aa0a8", r=3, when="!p:on"),
             T(50, 68 if not smart else 67, "ON", 6, GREEN, when="p:on"), T(50, 67, "OFF", 6, "#8f96a3", when="!p:on")]
    if smart:
        items += waves(50, 12, BLUE, 2, 50, 80, 5, 3, when=None)
    return items


def _blocker():
    return [box(24, 20, 52, 44), C(50, 42, 13, None, GREEN, 3, when="on"), C(50, 42, 13, None, RED, 3, when="!on"),
            L(41, 51, 59, 33, RED, 3, when="!on"), L(30, 42, 37, 42, METAL, 2.5), L(63, 42, 70, 42, METAL, 2.5)]


def _gate(kind):
    s = dict(stroke=METAL, on_stroke=YELLOW)
    if kind == "and":
        shape = [(36, 28), (50, 28)] + [(50 + 14 * math.cos(math.radians(a)), 42 - 14 * math.sin(math.radians(a))) for a in range(90, -91, -15)] + [(36, 56)]
    else:
        back = [(36 + 6 * math.sin(math.pi * i / 10), 28 + 28 * i / 10) for i in range(11)]
        shape = [(36, 28), (52, 28), (66, 42), (52, 56), (36, 56)] + list(reversed(back))
    items = [box(20, 18, 60, 48), P(shape, "#454b55", **s), L(28, 34, 38, 34, **s), L(28, 50, 38, 50, **s),
             L(64, 42, 74, 42, **s)]
    if kind == "xor":
        items.append(P([(31 + 6 * math.sin(math.pi * i / 10), 28 + 28 * i / 10) for i in range(11)], None, closed=False, **s))
    items.append(T(50, 74, kind.upper(), 7, "#a07bff"))
    return items


def _timer():
    return [box(20, 18, 60, 48), R(26, 24, 48, 20, SCREEN, r=3), T(50, 38, "{remaining}", 10, "#2f5a44", on_color=SCREEN_ON),
            C(50, 55, 7, None, METAL, 1.8), L(50, 55, 50, 50, METAL, 1.5), L(50, 55, 54, 57, METAL, 1.5)]


def _memory():
    pins = []
    for i in range(4):
        pins += [L(22, 28 + i * 8, 30, 28 + i * 8, METAL, 2), L(70, 28 + i * 8, 78, 28 + i * 8, METAL, 2)]
    return pins + [R(30, 20, 40, 40, "#1c1f24", r=3), C(36, 26, 2, "#3a3f47", None),
                   C(50, 40, 6, LED_OFF, OUT, 1, when="!p:stored"), C(50, 40, 6, GREEN, OUT, 1, when="p:stored"),
                   G(50, 40, 12, GREEN, "p:stored"), T(50, 70, "{stored}", 7, "#8f96a3")]


def _rand():
    pips = [(40, 32), (60, 32), (50, 42), (40, 52), (60, 52)]
    return [R(28, 20, 44, 44, WHITE, r=7)] + [C(x, y, 3.2, "#1b1d21", None) for x, y in pips] + [G(50, 42, 26, YELLOW, "on")]


def _counter():
    return [R(16, 14, 68, 52, "#b9b3a1", r=7), R(23, 20, 54, 34, SCREEN, r=5),
            T(50, 43, "{count}", 14, "#2f5a44", on_color=SCREEN_ON), C(72, 60, 2.5, "#6b675c", None),
            T(36, 61, "/{target}", 6, "#5b574d"), R(34, 66, 32, 6, "#8f8a7c", r=2)]


def _button():
    return [R(30, 18, 40, 44, OFFWHITE, r=7), C(50, 40, 12, "#7c2a28"), C(50, 39, 10, RED, None, on_fill="#ff7a72"),
            G(50, 40, 20, RED, "on")]


def _pressure_pad():
    plate = [(14, 62), (86, 62), (76, 44), (24, 44)]
    items = [P([(14, 66), (86, 66), (86, 62), (14, 62)], METAL_DD), P(plate, METAL, on_fill="#b5bcc5")]
    for i in range(1, 5):
        f = i / 5
        items.append(L(24 + (14 - 24) * 0 + (76 - 24) * f, 44, 14 + 72 * f, 62, METAL_D, 1))
    items.append(G(50, 54, 30, YELLOW, "on"))
    return items


def _hbhf():
    return [R(28, 46, 44, 22, METAL_DD, r=4), P(semicircle(50, 46, 17), "#1f3b4f"), C(50, 40, 3, LED_OFF, None, on_fill=RED),
            *waves(50, 40, YELLOW, 3, 20, 140, 6, 20, when="has:people"), T(50, 62, "HBHF", 6, "#8f96a3")]


def _laser():
    return [R(14, 30, 34, 26, PLASTIC, r=4), C(48, 43, 4.5, "#5a1e1e", OUT, 1, on_fill=RED),
            L(52, 43, 92, 43, RED, 1.6, when=["on", "!p:tripped"]),
            L(52, 43, 68, 43, RED, 1.6, when=["on", "p:tripped"]), L(76, 43, 92, 43, RED, 1.6, when=["on", "p:tripped"]),
            R(68, 32, 8, 22, "#c0a58a", None, r=3, when="p:tripped")]


def _seismic():
    return [P([(44, 76), (56, 76), (50, 46)], METAL_D), R(36, 22, 28, 24, PLASTIC, r=4), C(50, 34, 4, LED_OFF, None, on_fill=ORANGE),
            *[P([(20 + i * 4, 70), (22 + i * 4, 64 - (i % 2) * 6)], None, ORANGE, 1.5, closed=False, when="has:level") for i in range(4)],
            *[P([(66 + i * 4, 70), (68 + i * 4, 64 - (i % 2) * 6)], None, ORANGE, 1.5, closed=False, when="has:level") for i in range(4)]]


def _storage_monitor():
    return [R(28, 22, 44, 34, PLASTIC, r=5), R(33, 27, 34, 22, SCREEN, r=3),
            *[R(37 + i * 8, 44 - h, 5, h, "#2f5a44", None, on_fill=BLUE) for i, h in enumerate((8, 14, 10, 6))],
            G(50, 38, 22, BLUE, "p:_pulse"),
            L(50, 56, 50, 66, METAL_D, 3), R(40, 64, 20, 6, METAL_DD, r=2)]


def _clock():
    return [R(14, 24, 72, 32, "#1b1d21", r=6), R(19, 29, 62, 22, "#200c0c", r=3),
            T(50, 45, "{alarm}", 12, "#6b2a2a", on_color="#ff5b5b"), G(50, 40, 34, RED, "p:_ringing"),
            T(50, 66, "ALARM", 6, "#8f96a3")]


def _rf_broadcaster():
    return [R(28, 46, 44, 26, PLASTIC, r=4), L(50, 46, 50, 12, METAL, 2.5), C(50, 12, 3, LED_OFF, None, on_fill=RED),
            *waves(50, 12, YELLOW, 3, 20, 140, 6, 8), T(50, 64, "{frequency}", 7, "#e57cd8")]


def _rf_receiver():
    return [R(24, 36, 52, 30, PLASTIC, r=4), L(66, 36, 78, 10, METAL, 2.5), C(36, 46, 3, LED_OFF, None, on_fill=GREEN),
            T(55, 58, "{frequency}", 7, "#e57cd8")]


def _rf_transmitter():
    return [L(44, 16, 38, 4, METAL, 2), R(36, 14, 28, 56, "#1b1d21", r=9), C(50, 32, 8, "#7c2a28"),
            C(50, 31, 6.5, RED, None, on_fill="#ff7a72"), R(42, 48, 16, 10, "#26292f", r=2),
            T(50, 66, "{frequency}", 6, "#e57cd8"), *waves(50, 32, YELLOW, 2, 30, 120, 6, 12, when="p:sending")]


def _turret():
    return [P([(28, 76), (72, 76), (64, 62), (36, 62)], METAL_DD), R(46, 54, 8, 10, METAL_D),
            R(30, 36, 34, 22, "#565d66", r=5), R(62, 42, 30, 6, "#2a2e33", r=1), R(88, 41, 4, 8, "#2a2e33", r=1),
            R(34, 40, 16, 8, "#1b1d21", r=2), C(42, 44, 2.6, LED_OFF, None, on_fill=GREEN),
            C(42, 44, 2.6, RED, None, when="p:has_target"), R(36, 58, 22, 6, "#6b4d2e", r=2)]


def _sam():
    tube = [(30, 54), (70, 30), (78, 42), (38, 66)]
    return [R(22, 66, 56, 10, METAL_DD, r=2), R(44, 56, 12, 12, METAL_D), P(tube, "#5b6b4f"),
            C(72, 34, 4, "#2a2e33", None), C(76, 40, 4, "#2a2e33", None), L(36, 58, 72, 36, "#3d4935", 1.2),
            C(40, 70, 2.5, LED_OFF, None, on_fill=GREEN), C(40, 70, 2.5, RED, None, when="p:has_target")]


def _search_light():
    return [P([(56, 30), (98, 12), (98, 60), (56, 46)], "#fff4c450", None, when="on"),
            L(40, 74, 50, 52, METAL_DD, 3), L(60, 74, 50, 52, METAL_DD, 3), L(50, 52, 50, 46, METAL_D, 3),
            C(46, 36, 16, "#5c636d"), C(48, 36, 11, "#3a3f47", None, on_fill=LIGHT)]


def _tesla():
    bolts = []
    for sx in (-1, 1):
        bolts.append(P([(50 + sx * 14, 20), (50 + sx * 22, 26), (50 + sx * 18, 32), (50 + sx * 28, 40)], None, "#c9a5ff", 1.6,
                       closed=False, when="on"))
    return [R(38, 62, 24, 12, METAL_DD, r=2), R(44, 24, 12, 40, COPPER, r=3),
            *[L(44, 28 + i * 5, 56, 28 + i * 5, "#8a5426", 1) for i in range(7)], E(50, 21, 16, 6, METAL), *bolts]


def _cctv(ptz=False):
    if ptz:
        return [R(34, 16, 32, 8, OFFWHITE, r=2), P(semicircle(50, 24, 16, up=False), "#1f2a36"),
                C(50, 32, 4, "#0b0d10", None), C(58, 28, 1.8, LED_OFF, None, on_fill=RED)]
    return [R(20, 58, 18, 8, OFFWHITE, r=2), L(29, 58, 34, 44, OFFWHITE, 3),
            P([(24, 30), (66, 22), (70, 38), (28, 46)], WHITE), C(68, 30, 5, "#1b1d21"), C(36, 34, 1.8, LED_OFF, None, on_fill=RED)]


def _smart_alarm():
    return [G(50, 42, 26, BLUE, "on"), R(30, 20, 40, 46, WHITE, r=9), *[L(38, 30 + i * 5, 62, 30 + i * 5, "#9aa0a8", 1.4) for i in range(4)],
            R(42, 54, 16, 6, BLUE, None, r=2, on_fill="#9fd0ff")]


def _audio_alarm():
    return [R(18, 36, 12, 14, METAL_DD, r=2), P([(30, 36), (62, 22), (62, 64), (30, 50)], "#c94a3f"),
            E(62, 43, 4, 21, "#7c2a28"), *waves(66, 43, YELLOW, 3, -50, 100, 6, 6)]


def _door():
    return [R(14, 8, 48, 70, "#3a2a1c", r=2),
            R(18, 12, 40, 66, "#6d7680", r=1, when="!open"), C(52, 46, 2.5, "#2a2e33", None, when="!open"),
            R(18, 12, 40, 66, "#0d0e10", None, when="open"), P([(18, 12), (30, 18), (30, 74), (18, 78)], "#6d7680", when="open"),
            R(68, 34, 20, 22, PLASTIC, r=3), C(78, 45, 3, LED_OFF, None, on_fill=GREEN),
            L(62, 45, 68, 45, METAL_D, 1.5)]


def _ceiling_light():
    return [G(50, 52, 24, LIGHT, "on"), R(44, 10, 12, 6, METAL_DD, r=1), L(50, 16, 50, 28, METAL_DD, 1.5),
            P([(38, 28), (62, 28), (72, 44), (28, 44)], METAL), E(50, 46, 9, 5, "#6b6b5c", None, on_fill=LIGHT)]


def _bulb(color, name):
    return [G(50, 36, 26, color, "on"), C(50, 36, 14, "#6b6b5c", OUT, 1.5, on_fill=color), R(43, 48, 14, 12, METAL_D, r=2),
            *[L(43, 52 + i * 3, 57, 52 + i * 3, METAL_DD, 1) for i in range(3)]]


def _dome(color, dark):
    return [G(50, 44, 28, color, "on"), R(30, 56, 40, 12, METAL_DD, r=3), P(semicircle(50, 56, 18), dark, OUT, on_fill=color),
            L(50, 56, 50, 40, "#00000040", 1.5)]


def _fluorescent():
    return [G(50, 42, 34, LIGHT, "on"), R(12, 36, 8, 12, METAL_DD, r=2), R(80, 36, 8, 12, METAL_DD, r=2),
            R(18, 37, 64, 10, "#7a7b70", r=5, on_fill="#f6f2d8")]


def _wall_light():
    return [G(50, 42, 24, LIGHT, "on"), R(40, 18, 20, 8, METAL_DD, r=2), C(50, 42, 11, "#6b6b5c", None, on_fill=LIGHT),
            R(38, 26, 24, 32, None, METAL_D, r=10, sw=2), L(50, 26, 50, 58, METAL_D, 1.5), L(38, 42, 62, 42, METAL_D, 1.5)]


def _table_lamp():
    return [G(50, 30, 24, LIGHT, "on"), P([(36, 16), (64, 16), (72, 36), (28, 36)], "#c9a26b", on_fill="#ffe2a8"),
            L(50, 36, 50, 64, METAL_D, 2.5), E(50, 66, 14, 4, METAL_DD)]


def _spot_light():
    return [P([(58, 32), (96, 20), (96, 52), (58, 40)], "#fff4c440", None, when="on"), L(40, 74, 46, 44, METAL_DD, 3),
            L(52, 74, 46, 44, METAL_DD, 3), C(46, 36, 12, METAL_D), C(50, 36, 7, "#3a3f47", None, on_fill=LIGHT)]


def _string_lights():
    pts = [(10 + i * 4, 30 + 10 * math.sin(i / 3.0)) for i in range(21)]
    bulbs = [C(x, y + 5, 3.5, LED_OFF, None, on_fill=c) for (x, y), c in
             zip(pts[1::3], [RED, YELLOW, GREEN, BLUE, ORANGE, "#e57cd8", RED])]
    return [P(pts, None, "#2a2e33", 1.5, closed=False), *bulbs, G(50, 38, 36, LIGHT, "on")]


def _chandelier():
    return [G(50, 44, 30, LIGHT, "on"), L(50, 8, 50, 30, METAL_DD, 2), P([(24, 40), (50, 30), (76, 40)], None, "#b08d57", 2.5, closed=False),
            *[R(x - 3, 30, 6, 10, WHITE, r=1) for x in (24, 50, 76)], *[C(x, 27, 3, "#6b6b5c", None, on_fill=LIGHT) for x in (24, 50, 76)]]


def _heater():
    fins = [R(24 + i * 9, 26, 6, 38, "#a2a8b0", None, r=3, on_fill="#ff8a4d") for i in range(6)]
    return [G(50, 46, 32, ORANGE, "on"), R(18, 22, 64, 46, METAL_DD, r=4), *fins, R(22, 68, 6, 6, METAL_DD), R(72, 68, 6, 6, METAL_DD)]


def _furnace():
    return [R(26, 12, 48, 62, METAL_DD, r=4), R(34, 40, 32, 22, "#0d0e10", r=2),
            P([(38, 62), (44, 46), (48, 54), (52, 42), (56, 52), (62, 62)], ORANGE, None, when="on"),
            P([(44, 62), (48, 54), (52, 58), (56, 62)], YELLOW, None, when="on"), L(32, 22, 68, 22, METAL_D, 2), L(32, 28, 68, 28, METAL_D, 2)]


def _igniter():
    return [R(34, 42, 32, 24, PLASTIC, r=4), L(50, 42, 50, 30, METAL, 2.5),
            *[L(50, 30, 50 + dx, 30 + dy, YELLOW, 1.6, when="on") for dx, dy in ((-9, -6), (0, -11), (9, -6), (-6, 4), (6, 4))]]


def _pump():
    return [R(36, 20, 22, 48, "#3f6b8a", r=4), E(47, 20, 11, 4, "#2f5068"), L(58, 60, 90, 60, "#2d5f8f", 6),
            L(36, 34, 22, 26, METAL_D, 3), C(22, 26, 3, METAL_DD), R(30, 66, 34, 8, METAL_DD, r=2),
            *[C(84 - i * 7, 54 - i * 3, 2, BLUE, None, when="on") for i in range(3)]]


def _purifier():
    return [R(30, 14, 40, 58, "#4d6b80", r=7), R(36, 22, 28, 22, "#2a4152", r=4),
            P([(50, 26), (44, 36), (50, 41), (56, 36)], BLUE, None, on_fill="#9fd0ff"), C(50, 56, 5, METAL_D)]


def _fridge(mini=False):
    if mini:
        return [R(32, 28, 36, 44, WHITE, r=5), L(32, 42, 68, 42, "#9aa0a8", 1.5), L(62, 32, 62, 38, "#9aa0a8", 2.5),
                L(62, 48, 62, 62, "#9aa0a8", 2.5), C(38, 34, 1.8, LED_OFF, None, on_fill=BLUE)]
    return [R(30, 6, 40, 70, WHITE, r=5), L(30, 30, 70, 30, "#9aa0a8", 1.5), L(63, 12, 63, 24, "#9aa0a8", 2.5),
            L(63, 38, 63, 60, "#9aa0a8", 2.5), C(37, 12, 1.8, LED_OFF, None, on_fill=BLUE)]


def _hopper():
    return [P([(18, 18), (82, 18), (60, 50), (40, 50)], METAL_D), R(44, 50, 12, 16, METAL_DD), L(18, 18, 82, 18, METAL, 3),
            *[C(42 + i * 8, 28, 3, "#a37a4a", None, when="on") for i in range(3)]]


def _elevator():
    return [R(26, 6, 48, 70, None, METAL_DD, r=2, sw=3), R(30, 40, 40, 8, METAL, r=1),
            P([(50, 14), (44, 22), (56, 22)], "#8f96a3", None, on_fill=GREEN), P([(50, 34), (44, 26), (56, 26)], "#8f96a3", None)]


def _car_lift():
    return [R(14, 20, 8, 56, METAL_DD), R(78, 20, 8, 56, METAL_DD), R(14, 44, 72, 6, "#d9a520", r=1),
            P([(24, 44), (28, 34), (40, 30), (60, 30), (70, 36), (76, 44)], "#4a6d8c"), C(32, 44, 4, "#1b1d21"), C(68, 44, 4, "#1b1d21")]


def _vending():
    return [R(28, 6, 44, 70, "#b33a35", r=4), R(32, 12, 26, 44, "#20262e", r=2),
            *[R(34, 15 + i * 10, 22, 6, "#3a4450", None, r=1, on_fill="#5d7189") for i in range(4)],
            R(61, 16, 8, 20, "#2a2e33", r=2), R(34, 60, 22, 10, "#1b1d21", r=2)]


def _computer():
    return [R(20, 14, 60, 38, "#1b1d21", r=3), R(24, 18, 52, 30, "#0f1215", None, r=2, on_fill="#13311f"),
            *[L(28, 24 + i * 5, 28 + w, 24 + i * 5, SCREEN_ON, 1.4, when="on") for i, w in enumerate((30, 20, 36, 14))],
            R(46, 52, 8, 8, METAL_DD), R(26, 62, 48, 8, METAL_D, r=2)]


def _boombox():
    return [A(50, 32, 22, 20, 140, METAL_DD, 3), R(14, 30, 72, 38, "#26292f", r=7), C(32, 50, 11, "#121417"), C(68, 50, 11, "#121417"),
            C(32, 50, 4, METAL_D), C(68, 50, 4, METAL_D), R(44, 36, 12, 8, SCREEN, None, r=1, on_fill=GREEN),
            *[A(50, 50, 30 + i * 6, 20, 140, YELLOW, 1.4, when="on") for i in range(1)]]


def _conveyor():
    return [R(8, 46, 84, 14, "#26292f", r=7), *[C(16 + i * 17, 53, 4, METAL_D) for i in range(5)],
            R(36, 30, 18, 16, WOOD, r=2), *[P([(66 + i * 8, 36), (70 + i * 8, 40), (66 + i * 8, 44)], None, YELLOW, 1.6, closed=False, when="on")
                                             for i in range(2)]]


def _crafter():
    teeth = []
    for k in range(8):
        a = math.radians(k * 45)
        teeth.append(R(50 + 13 * math.cos(a) - 3, 42 + 13 * math.sin(a) - 3, 6, 6, METAL, None))
    return [R(20, 16, 60, 54, METAL_DD, r=5), group([*teeth, C(50, 42, 11, METAL), C(50, 42, 4, METAL_DD)], 50, 42, spin=120)]


def _telephone():
    return [R(28, 42, 44, 26, "#2a2e33", r=5), P([(26, 36), (32, 26), (68, 26), (74, 36), (64, 38), (60, 32), (40, 32), (36, 38)], "#3a3f47"),
            *[C(42 + (i % 3) * 8, 50 + (i // 3) * 7, 2, METAL_D, None) for i in range(6)]]


def _tripod_spot():
    return [P([(56, 26), (96, 14), (96, 46), (56, 36)], "#fff4c440", None, when="on"), L(48, 40, 30, 76, METAL_DD, 2.5),
            L(48, 40, 50, 76, METAL_DD, 2.5), L(48, 40, 66, 76, METAL_DD, 2.5), R(36, 22, 22, 18, "#3a3f47", r=4),
            C(56, 31, 6, METAL_D, None, on_fill=LIGHT)]


def _fairy():
    pts = [(8 + i * 4.2, 34 + 8 * math.sin(i / 2.5)) for i in range(21)]
    return [P(pts, None, "#2a2e33", 1.2, closed=False), *[C(x, y + 3, 2, LED_OFF, None, on_fill="#fff1b8") for x, y in pts[::2]],
            G(50, 38, 36, LIGHT, "on")]


def _christmas():
    pts = [(8 + i * 4.2, 30 + 10 * math.sin(i / 3.2)) for i in range(21)]
    cols = [RED, GREEN, BLUE, YELLOW, "#e57cd8"]
    return [P(pts, None, "#1f4d2a", 1.6, closed=False),
            *[E(x, y + 5, 2.6, 4, LED_OFF, None, on_fill=cols[i % 5]) for i, (x, y) in enumerate(pts[::2])],
            G(50, 38, 36, "#ff8fb1", "on")]


def _neon(text, w, size, color="#ff4fd8", frames=0):
    x0 = 50 - w / 2
    items = [G(50, 40, w * 0.7, color, "on"), R(x0, 22, w, 36, "#15171b", "#2a2e36", r=6),
             T(50, 46, text, size, "#4a3446", on_color=color)]
    for i in range(frames):
        items.append(C(50 - (frames - 1) * 5 + i * 10, 54, 2, LED_OFF, None, on_fill=color))
    return items


def _reactive_target():
    return [L(50, 62, 50, 76, METAL_DD, 3), R(38, 72, 24, 5, METAL_DD, r=2),
            C(50, 34, 22, WHITE, when="!p:down"), C(50, 34, 15, RED, None, when="!p:down"),
            C(50, 34, 8, WHITE, None, when="!p:down"), C(50, 34, 3, RED, None, when="!p:down"),
            E(50, 62, 24, 5, WHITE, when="p:down"), E(50, 62, 16, 3, RED, None, when="p:down"),
            C(76, 22, 3, LED_OFF, None, on_fill=GREEN)]


def _storage_adaptor():
    return [R(30, 30, 40, 26, "#4d5560", r=4), R(36, 36, 28, 14, "#2a2e33", r=2), L(50, 56, 50, 72, "#7a6a3a", 6),
            C(62, 34, 2, LED_OFF, None, on_fill=GREEN), L(30, 43, 20, 43, "#7a6a3a", 6)]


def _fluid_switch():
    return [L(8, 48, 92, 48, "#2d5f8f", 8), R(36, 36, 28, 24, METAL_D, r=4), L(50, 36, 50, 22, METAL_DD, 3),
            C(50, 20, 9, None, RED, 2.5), L(41, 20, 59, 20, RED, 2), L(50, 11, 50, 29, RED, 2),
            *[C(70 + i * 7, 48, 2, "#9fd0ff", None, when="p:open") for i in range(3)]]


def _generic(text):
    return [R(24, 20, 52, 44, PLASTIC, r=6), T(50, 47, text, 9, "#8f96a3")]


MODELS: dict[str, list[dict]] = {
    "solar_panel": _solar(),
    "wind_turbine": _wind(),
    "small_generator": _generator(),
    "water_wheel": _waterwheel(),
    "test_generator": _testgen(),
    "battery_small": _battery(32, 30, 36, 42, "S"),
    "battery_medium": _battery(24, 24, 52, 50, "M"),
    "battery_large": _battery(12, 18, 76, 58, "L"),
    "root_combiner": _combiner(),
    "splitter": _splitter(),
    "branch": _branch(),
    "switch": _switch(),
    "smart_switch": _switch("#9fb3c8", smart=True),
    "blocker": _blocker(),
    "and_switch": _gate("and"),
    "or_switch": _gate("or"),
    "xor_switch": _gate("xor"),
    "timer": _timer(),
    "memory_cell": _memory(),
    "rand_switch": _rand(),
    "counter": _counter(),
    "button": _button(),
    "pressure_pad": _pressure_pad(),
    "hbhf_sensor": _hbhf(),
    "laser_detector": _laser(),
    "seismic_sensor": _seismic(),
    "storage_monitor": _storage_monitor(),
    "digital_clock": _clock(),
    "rf_broadcaster": _rf_broadcaster(),
    "rf_receiver": _rf_receiver(),
    "rf_transmitter": _rf_transmitter(),
    "auto_turret": _turret(),
    "sam_site": _sam(),
    "search_light": _search_light(),
    "tesla_coil": _tesla(),
    "cctv_camera": _cctv(),
    "ptz_camera": _cctv(ptz=True),
    "smart_alarm": _smart_alarm(),
    "audio_alarm": _audio_alarm(),
    "door_controller": _door(),
    "ceiling_light": _ceiling_light(),
    "simple_light": _bulb(LIGHT, "simple"),
    "siren_light": _dome("#ff4d4d", "#6a2222"),
    "flasher_light": _dome(ORANGE, "#6b4320"),
    "fluorescent_light": _fluorescent(),
    "industrial_wall_light": _wall_light(),
    "table_lamp": _table_lamp(),
    "spot_light": _spot_light(),
    "string_lights": _string_lights(),
    "chandelier": _chandelier(),
    "electric_heater": _heater(),
    "electric_furnace": _furnace(),
    "igniter": _igniter(),
    "water_pump": _pump(),
    "water_purifier": _purifier(),
    "fridge": _fridge(),
    "mini_fridge": _fridge(mini=True),
    "hopper": _hopper(),
    "elevator": _elevator(),
    "car_lift": _car_lift(),
    "vending_machine": _vending(),
    "computer_station": _computer(),
    "boom_box": _boombox(),
    "industrial_conveyor": _conveyor(),
    "industrial_crafter": _crafter(),
    "telephone": _telephone(),
    "tripod_spot_light": _tripod_spot(),
    "fairy_lights": _fairy(),
    "christmas_lights": _christmas(),
    "neon_small": _neon("OPEN", 50, 11),
    "neon_medium": _neon("OPEN 24/7", 64, 10, "#4ff0ff"),
    "neon_large": _neon("BAR & GRILL", 84, 10, "#ffb84d"),
    "neon_medium_animated": _neon(">>>", 64, 14, "#7dff6b", frames=3),
    "neon_large_animated": _neon("> > > > >", 84, 12, "#ff6b6b", frames=5),
    "reactive_target": _reactive_target(),
    "storage_adaptor": _storage_adaptor(),
    "fluid_switch": _fluid_switch(),
}

# Short slot names for the model view, where there's less room.
SHORT_PORTS = {
    "Power In": "In", "Power Out": "Out", "Passthrough": "Pass", "Branch Out": "Branch", "Power In A": "In A",
    "Power In B": "In B", "Power Out 1": "Out 1", "Power Out 2": "Out 2", "Power Out 3": "Out 3", "Switch On": "On",
    "Switch Off": "Off", "Block Passthrough": "Block", "Input A": "A", "Input B": "B", "Output": "Out",
    "Toggle On": "Toggle", "Inverted Output": "Inv", "Increment": "+1", "Decrement": "-1", "Has Target": "Target",
    "Low Ammo": "Low", "No Ammo": "Empty", "Roll": "Roll", "Reset": "Reset", "Set": "Set", "Toggle": "Toggle",
    "Open": "Open", "Close": "Close",
    "Electric Output": "Out", "Power Output": "Out", "Fully Charged": "Full", "Root Power 1": "In 1",
    "Root Power 2": "In 2", "Combined Power Out": "Out", "Power Output 1": "Out 1", "Power Output 2": "Out 2",
    "Power Output 3": "Out 3", "Increment Counter": "+1", "Decrement Counter": "-1", "Reset Counter": "Reset",
    "Force Start": "Start", "Force Stop": "Stop", "Invert Mode": "Invert", "Lower": "Lower", "Frame 1": "F1",
    "Frame 2": "F2", "Frame 3": "F3", "Frame 4": "F4", "Frame 5": "F5", "Call Elevator": "Call", "Toggle Play": "Play",
    "Turn On": "On", "Turn Off": "Off", "Filter Fail": "Fail", "Filter Pass": "Pass", "Pump Power": "Pump",
    "Call Passthrough": "Pass",
}


def model(part_id: str) -> list[dict]:
    return MODELS.get(part_id) or _generic(part_id[:3].upper())


ON_STATES = ("on", "open", "charging")


def check(cond, status: str, vals: dict) -> bool:
    """Does a drawing condition hold for a part in this state?"""
    if cond is None:
        return True
    if isinstance(cond, list):
        return all(check(c, status, vals) for c in cond)
    if cond == "on":
        return status in ON_STATES
    if cond == "!on":
        return status not in ON_STATES
    if cond in ("off", "under", "charging", "open", "closed"):
        return status == cond if cond != "off" else status in ("off", "under")
    if cond.startswith("!p:"):
        return not bool(vals.get(cond[3:]))
    if cond.startswith("p:"):
        return bool(vals.get(cond[2:]))
    if cond.startswith("has:"):
        try:
            return int(vals.get(cond[4:]) or 0) > 0
        except (TypeError, ValueError):
            return False
    return True


def live_values(node, state) -> dict:
    """Params plus the live numbers drawings can show ({charge}, {remaining}...)."""
    vals = dict(node.params)
    d = node.defn
    if state is not None:
        if d.kind == "battery" and d.capacity:
            vals["charge"] = int(round(100 * state.charge / d.capacity))
            vals["_level"] = state.charge / d.capacity
        if d.kind == "timer":
            vals["remaining"] = f"{state.remaining:.0f}" if state.remaining > 0 else "--"
        if d.kind == "clock":
            vals["_ringing"] = state.remaining > 0 and state.status == "on"
        if d.kind == "monitor":
            vals["_pulse"] = state.remaining > 0 and state.status == "on"
    if d.kind == "memory":
        vals["stored"] = "ON" if vals.get("stored") else "OFF"
    return vals


def fill_text(text: str, vals: dict) -> str:
    out = text
    for k, v in vals.items():
        token = "{" + k + "}"
        if token in out:
            out = out.replace(token, str(v))
    return out


def has_spin(items) -> bool:
    return any(i.get("t") == "group" and i.get("spin") for i in items)
