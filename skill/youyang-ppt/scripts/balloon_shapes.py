"""A hot-air balloon that rises when something is thrown out: one sack of sand less is one piece of rope higher.

``balloon`` is one of them, ``height`` says how high it hangs, ``sack`` is a sack of sand. ``climb`` compares numbers by how
high the baskets are, ``ballast`` counts what is still on board and what is on the ground, ``steps`` shows one balloon for
each step and ``pile`` counts with sacks. Everything is a flat polygon, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from math import cos, sin

from cyanotype_shapes import Print, _ribbon, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them

Point = tuple[float, float]
Box = tuple[float, float, float, float]

PI = math.pi
SLOTS, STEP = 6, 38  # sacks on a basket, and how much higher it hangs for each one less (at full size)
HORIZON = 572
SKY = ("#FDEBD2", "#FCE2C6", "#FAD6B6", "#F7C8A6")
TEAL, CREAM, RED, INK = "#0F7F78", "#FFF6E4", "#E2472C", "#143C3E"
ACCENT = "#B52B15"  # RED is too light to be read on the sky
WICKER, SACK, BRASS, RIM = "#C88746", "#F0DFBD", "#E9B04A", "#6B3A22"
FIELD, FIELD_L, FIELD_D = "#EDBE62", "#F3D084", "#CF9A48"
SETS = ((CREAM, TEAL, CREAM, RED), ("#F2B44C", RED, CREAM, RED), (CREAM, TEAL, "#F2B44C", TEAL))
CROWN, WAIST, MOUTH, HEM, WIDE, NECK = -568, -366, -172, -148, 216, 45  # the envelope; 0 is the bottom of the basket


class BalloonError(ValueError):
    """The balloons cannot fly like this; the message says what to change."""


def dark(c: str, k: float) -> str:
    return mix(c, "#5A2A2A" if c != TEAL else "#0A2A3C", k)


def _oval(x: float, y: float, a: float, b: float, n: int = 40) -> list[Point]:
    return [(x + a * cos(2 * PI * i / n), y + b * sin(2 * PI * i / n)) for i in range(n)]


def _rect(x: float, y: float, w: float, h: float) -> list[Point]:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def profile(n):
    """Radius and height of the envelope, from the crown to the mouth."""
    m = n // 2
    top = [(WIDE * sin(PI / 2 * i / m), WAIST - (WAIST - CROWN) * cos(PI / 2 * i / m)) for i in range(m + 1)]
    a, b, c, d = (WIDE, WAIST), (WIDE, WAIST + 92), (NECK + 62, MOUTH - 62), (NECK, MOUTH)
    f = lambda u, i: (1 - u) ** 3 * a[i] + 3 * u * (1 - u) ** 2 * b[i] + 3 * u * u * (1 - u) * c[i] + u ** 3 * d[i]
    return top + [(f(j / m, 0), f(j / m, 1)) for j in range(1, m + 1)]


def height(s: float, dropped: float) -> float:
    """How high the basket hangs: one piece of rope for each sack thrown out."""
    return dropped * STEP * s


def balloon(p: Print, cx: float, foot: float, s: float, *, dropped: int = 0, high: float | None = None, cell: float | None = None, kit: int = 0, slots: int = SLOTS, detail: int = 1, flags: bool = True) -> None:
    """A balloon above the ground at (cx, foot), ``s`` times as large as on the cover. ``dropped`` of its ``slots`` sacks are gone;
    it hangs as high as that says, or ``high`` with a rope whose pieces are ``cell`` long. ``detail`` 1 is for small ones."""
    if high is None:
        high = height(s, dropped)
    base, hero = foot - high, detail > 1
    T = lambda pts: [(cx + x * s, base + y * s) for x, y in pts]
    F = lambda pts, c: p.fill(T(pts), c)
    L = lambda pts, w, c: F(_ribbon(pts, w), c)
    P = profile(36 if hero else 16); tones = SETS[kit]
    slope = lambda y: .09 + .11 * max(0, (y - CROWN) / (MOUTH - CROWN)) ** 1.4
    at = lambda th, r, y: (r * sin(th), y - slope(y) * r * cos(th))
    N = 22; W = 2 * PI / N

    if high:  # the rope: one piece is one, counted from the ground
        x, low, c, n = 44, high / s, (cell or STEP * s) / s, 0
        while n * c < low - 1e-6:
            a, e = low - n * c, max(0.0, low - (n + 1) * c)
            L([(x + 2.2 * sin(PI * j / 8 + PI * n), a + (e - a) * j / 8) for j in range(9)], 5.4 if hero else max(8, 2.6 / s), RED if n % 2 == 0 else TEAL)
            n += 1
        if hero:
            for k in range(n):
                y = low - k * c
                if k and flags: F([(x, y - 6), (x + 21, y + 1), (x, y + 8)], INK)
                if flags: F(_oval(x, y, 4.8, 4.2, 20), INK)
            y = low; ring = lambda a, b, v, lo=0, hi=2: [(x + a + 1 + a * cos(t + PI), y + v + b * sin(t + PI)) for t in [PI * (lo + (hi - lo) * j / 40) for j in range(41)]]
            L(ring(29, 8.4, 5), 4.6, "#B97D3A")
            for a, b, v, c in ((29, 8.4, 2.4, TEAL), (25, 7.2, -.6, RED)): L(ring(a, b, v), 4.6, c); L(ring(a, b, v + 1.6, 1, 2), 1.4, dark(c, .3))

    F(_oval(0, HEM, NECK + 5, (NECK + 5) * .2, 40), "#8E2A1E")
    if hero:
        F(_oval(0, HEM - 1, 34, 6.4, 40), "#C9502C")
        for w, h, c in ((11, 62, "#F58A2B"), (6.6, 44, "#FFD45E"), (3, 24, "#FFF6E4")):
            F([(w * sin(PI * u ** .72) * (1 if e else -1) * (1 - .25 * u), -114 - h * u) for e in (0, 1) for u in ([i / 14 for i in range(15)] if e else [1 - i / 14 for i in range(15)])], c)

    def panel(a, b, i, j, c):
        """A piece of the envelope between two meridians, from ring i to ring j."""
        f = a if callable(a) else lambda r: a
        g = b if callable(b) else lambda r: b
        left = [at(f(k), *P[k]) for k in range(i, j + 1)]; right = [at(g(k), *P[k]) for k in range(i, j + 1)]
        F(left + right[::-1], c)
    last = len(P) - 1
    fall = lambda k, a, b: a - b * max(0, (P[k][1] - CROWN) / (MOUTH - CROWN) - .25) ** 1.5
    lim = PI / 2
    whole, sheets = p, []
    for k in range(-5, 6):
        p = Print()
        sheets.append(p)
        a, b = max(-lim, (k - .5) * W), min(lim, (k + .5) * W); c = tones[k % 4]
        panel(a, b, 0, last, c)
        if hero: panel(b - (b - a) * .17, b, 0, last, dark(c, .13))
        for lo, hi, m in ((.62, .75, .17), (1.12, .8, .34)):
            e = lambda q, lo=lo, hi=hi: min(b, max(a, fall(q, lo, hi) + (.05 * sin(PI * (min(q, last) % 6) / 6) if hero else 0)))
            panel(e, b, 0, last, dark(c, m))
            if hero and m == .17: panel(lambda q: max(e(q), b - (b - a) * .17), b, 0, last, dark(c, .26))
        if hero and k in (-3, -2): bow_ = lambda q: W * .22 * sin(PI * (q - 8) / 14); panel(lambda q: a + W * .42 - bow_(q), lambda q: a + W * .42 + bow_(q), 8, 22, mix(c, "#FFFFFF", .28 if c != CREAM else .75))
    p = whole
    side_by_side(p, sheets)
    if hero:
        for k in range(-5, 5): panel((k + .5) * W - .008, (k + .5) * W + .008, 1, last, dark(tones[(k + 1) % 4], .42) if tones[k % 4] == CREAM else dark(tones[k % 4], .42))
        for ring in (9, 14, 19, 24, 29):
            r, y = P[ring]
            for k in range(-4, 5):
                a, b = (k - .5) * W, (k + .5) * W; q = [at(a + (b - a) * i / 6, r, y - 2.6 * sin(PI * i / 6)) for i in range(7)]
                L(q, 1.3, dark(tones[k % 4], .3))

    cap = 4 if hero else 2
    panel(-lim, lim, 0, 1, TEAL if kit != 1 else RED)
    r, y = P[cap]; F([at(th, r, y) for th in [-lim + PI * i / 24 for i in range(25)]] + [(q[0], q[1] - 1.6) for q in P[cap::-1]] + [(-q[0], q[1] - 1.6) for q in P[:cap + 1]], TEAL if kit != 1 else RED)
    if hero: F([at(th, r, y) for th in [.62 + (lim - .62) * i / 12 for i in range(13)]] + [(q[0], q[1] - 1.6) for q in P[cap::-1]], dark(TEAL, .24)); L([at(th, r, y) for th in [-1.3 + 2.6 * i / 24 for i in range(25)]], 2.2, dark(TEAL, .42))

    rim = lambda r, y, a, b: [at(a + (b - a) * i / 24, r, y) for i in range(25)]
    F(rim(NECK, MOUTH, -lim, lim) + rim(NECK + 5, HEM, -lim, lim)[::-1], RED); F(rim(NECK, MOUTH, .5, lim) + rim(NECK + 5, HEM, .5, lim)[::-1], dark(RED, .28))
    L(rim(NECK + .6, MOUTH, -lim, lim), 3.4, CREAM if hero else RED)
    if hero:
        for k in range(-5, 5): th = (k + .5) * W; L([at(th, NECK, MOUTH), at(th, NECK + 5, HEM)], 1.4, dark(RED, .4))

    for x in (-1, 1):
        for u, v in (((NECK + 4) * x, 27 * x), ((NECK - 18) * x, 27 * x)): L([(u, HEM - (3 if abs(u) > 40 else 8.6)), (v, -108)], 1.7 if hero else 3, INK)
        L([(27 * x, -108), (68 * x, -62)], 4 if hero else 5, INK)
    L([(-31, -108), (31, -108)], 5, INK)
    if hero:
        F([(-12, -116), (12, -116), (9, -100), (-9, -100)], "#5F7C80"); F([(3, -116), (12, -116), (9, -100), (3, -100)], "#3E5B60")
        for y in (-113, -108.5, -104): L([(-12, y), (12, y)], 1.6, "#C9D6D2")
        _people(F, L)
    else:
        for x in (-24, 22): F(_oval(x, -84, 9, 10, 16), "#7A3B2E"); F(_rect(x - 13, -74, 26, 16), INK if x < 0 else RED)

    top, low = 77, 69
    wide = lambda y: low + (top - low) * -y / 62
    bow = lambda x, y: y - 5 * (1 - (x / wide(y)) ** 2) * (-y / 62 * .6 + .4)
    side = lambda a, b, y0, y1: [(wide(y0) * (a + (b - a) * i / 10), bow(wide(y0) * (a + (b - a) * i / 10), y0)) for i in range(11)] + [(wide(y1) * (b - (b - a) * i / 10), bow(wide(y1) * (b - (b - a) * i / 10), y1)) for i in range(11)]
    F(side(-1, 1, 0, -62), WICKER)
    if hero:
        rows, cols = 9, 18
        for tone, lo, hi in ((mix(WICKER, "#FFE3AE", .3), -1, .4), (dark(WICKER, .3), -1, .4), (dark(WICKER, .2), .4, 1), (dark(WICKER, .46), .4, 1)):
            if tone == dark(WICKER, .2): F(side(.4, 1, 0, -62), dark(WICKER, .32))
            for r in range(rows):
                y0 = -4 - r * 6
                for c in range(-(r % 2), cols):
                    a = -1 + 2 * (c + (.5 if r % 2 else 0)) / cols; b = a + 2 / cols * .86; a = max(a, -.985); m = (a + b) / 2
                    if not lo <= m < hi: continue
                    b = min(b, .985)
                    u = wide(y0) * a; v = wide(y0) * b
                    if tone in (dark(WICKER, .3), dark(WICKER, .46)): L([(v + .4, bow(v, y0) - 5.4), (v + .4, bow(v, y0) + .2)], 1.7, tone)
                    else: F([(u, bow(u, y0) - 1), (u + 1.6, bow(u, y0) - 4.6), (v - 1.6, bow(v, y0) - 4.6), (v, bow(v, y0) - 1), (v - 1.6, bow(v, y0) - .2), (u + 1.6, bow(u, y0) - .2)], tone)
    B = "#6B3A22"
    F(side(-1.02, 1.02, 3, -4), B); F(side(-1.05, 1.05, -56, -67), B); 
    if hero: F(side(-1.04, 1.02, -63.6, -65.4), "#A5683A")

    if slots > SLOTS:  # more than one row: only what is left, as smaller sacks
        left = slots - dropped
        for i in range(left):
            row = min(SLOTS, left - i // SLOTS * SLOTS)
            x = (i % SLOTS - (row - 1) / 2) * 24
            F(_oval(x, bow(x, -34) + i // SLOTS * 26, 10, 11.5, 14), SACK)
        return
    for i in range(slots):  # the sacks still on board; an empty hook for each one thrown out
        x = (i - (slots - 1) / 2) * 25
        y = bow(x, -58)
        if hero: L([(x, y - 3), (x, y + 4)], 3, BRASS); F(_oval(x, y + 5, 3.4, 3.4, 16), BRASS); F(_oval(x, y + 5, 1.5, 1.5, 12), B)
        if i >= dropped:
            if hero: _sack(F, L, x, y + 6, 1, 0)
            else: F(_oval(x, y + 24, 11, 17, 14), SACK)


def _sack(F, L, x, y, k=1.0, turn=0.0, body=SACK, cord=RED, loop=True):
    """A sack of sand; (x, y) is the top of its loop."""
    q = lambda pts: [(x + (u * cos(turn) - v * sin(turn)) * k, y + (u * sin(turn) + v * cos(turn)) * k) for u, v in pts]
    d = dark(body, .24 if body == SACK else .3); ink = dark(body, .5)
    if loop: L(q([(-3.6, 13), (-3, 5), (0, 0), (3, 5), (3.6, 13)]), 1.8 * k, cord)
    F(q([(-6.4, 9), (-3, 11), (0, 8.6), (3, 11), (6.4, 9), (3.6, 16), (-3.6, 16)]), d)
    B = [(-3.6, 15), (-9.4, 17.6), (-11.8, 21.6), (-11.4, 28), (-12.4, 35), (-11.4, 40.4), (-7, 42), (0, 42.4), (7, 42), (11.4, 40.4), (12.4, 35), (11.4, 28), (11.8, 21.6), (9.4, 17.6), (3.6, 15)]
    F(q(B), body); F(q([(2.4, 15), (3.6, 15), (9.4, 17.6), (11.8, 21.6), (11.4, 28), (12.4, 35), (11.4, 40.4), (7, 42), (1, 42.4), (5.4, 38), (6.4, 31), (5.2, 23)]), d)
    for a, b in (((-2.4, 17), (-6.4, 23)), ((-.4, 17), (-1, 25)), ((-11.6, 28.6), (-7, 30)), ((-3, 38.4), (3, 36.6))): L(q([a, b]), 1.1 * k, dark(body, .36))
    L(q([(-4.6, 15.4), (4.6, 15.4)]), 3 * k, cord)


def _people(F, L):
    SKIN, SK2 = "#E9A57E", "#C97F5B"

    F([(-58, -58), (-61, -76), (-57, -86), (-48, -89), (-38, -86), (-32, -74), (-30, -58)], "#F2B44C"); F([(-41, -87), (-38, -86), (-32, -74), (-30, -58), (-39, -58), (-39, -74)], "#D08F34")
    L([(-54, -82), (-72, -78), (-91, -79)], lambda u: 10 - 3 * u, "#F2B44C"); L([(-54, -78.5), (-72, -74.5), (-88, -76)], 2.6, "#D08F34")
    for a, b in ((-103, -83), (-105, -78.6), (-103, -74.6)): L([(-90, -79), (-97, (b - 79) / 2), (a, b)], 3, SKIN)
    F(_oval(-93, -79, 5, 4.4, 18), SKIN)
    L([(-48, -88), (-50, -95)], 7, SK2); F(_oval(-52, -101, 8.4, 9.4, 28), SKIN); L([(-60, -101), (-62.4, -99.4), (-60, -98)], 2.4, SKIN)
    F([(-61, -104), (-58, -112), (-49, -114), (-42, -108), (-41, -99), (-45, -94), (-47, -101), (-52, -106)], "#5A2A20")
    F([(-62, -105.5), (-57, -113), (-48, -114.5), (-42, -107.5)], RED); L([(-57, -106.6), (-69, -103.8)], 3, RED)
    F(_oval(-57, -101.4, 1.1, 1.4, 10), INK)

    F([(22, -58), (21, -76), (26, -85), (35, -88), (45, -85), (50, -75), (51, -58)], TEAL); F([(39, -87), (45, -85), (50, -75), (51, -58), (42, -58), (42, -74)], dark(TEAL, .34))
    L([(26, -81), (15, -88), (9, -99)], lambda u: 9 - 3 * u, TEAL); F(_oval(8, -101, 3.8, 4, 16), SKIN)
    L([(35, -86), (34, -94)], 7, SK2); F(_oval(34, -100, 8.2, 9.2, 28), SKIN); L([(26.4, -100), (24, -98.4), (26.4, -97)], 2.4, SKIN)
    F([(27, -104), (30, -110), (38, -111.5), (44, -106), (47, -94), (45, -86), (39, -88), (39.6, -98), (34, -105)], "#3A2320"); F(_oval(29.4, -100.6, 1.1, 1.4, 10), INK)


def sack(p: Print, x: float, y: float, k: float = 1.0, *, turn: float = 0.0, body: str = SACK, cord: str = RED, loop: bool = True) -> None:
    """A sack of sand, 25 wide and 42 high times ``k``; (x, y) is the top of its loop."""
    _sack(p.fill, lambda pts, w, c: p.fill(_ribbon(pts, w), c), x, y, k, turn, body, cord, loop)


# ---------------------------------------------------------------- the country below


def _sky(p, sun):
    for y, c in zip((300, 404, 486), SKY[1:]): p.rect(0, y, 1280, 720 - y, c)
    def pill(x, y, w, h, c): p.fill([(x + (h / 2 if cos(t) < 0 else w - h / 2) + h / 2 * cos(t), y + h / 2 + h / 2 * sin(t)) for t in (2 * PI * (i + .5) / 24 for i in range(24))], c)
    for x, y, w, h, i in ((-60, 286, 300, 28, 1), (560, 282, 200, 36, 1), (1040, 288, 340, 24, 1), (-40, 392, 180, 24, 2), (430, 388, 260, 32, 2), (1130, 390, 260, 28, 2), (150, 476, 300, 20, 3), (650, 472, 200, 28, 3), (1100, 476, 240, 20, 3), (330, 300, 150, 14, 0), (1120, 404, 110, 12, 1), (60, 404, 210, 14, 1), (560, 486, 150, 12, 2)): pill(x, y, w, h, SKY[i])
    if sun:
        p.fill(_oval(sun, 500, 62, 62, 60), CREAM)

def _ridge(p, seed, y, amp, c, floor=HORIZON + 4):
    q = random.Random(seed); w = [(q.uniform(.6, 1.8), q.uniform(0, 6)) for _ in range(4)]
    p.fill([(0, floor)] + [(x, y - amp * sum(sin(x / 1280 * 2 * PI * a * (n + 1) * .7 + b) / (n + 1) for n, (a, b) in enumerate(w))) for x in range(0, 1281, 16)] + [(1280, floor)], c)

def _land(p):
    _ridge(p, 5, 520, 22, "#EDB598"); _ridge(p, 12, 544, 13, "#D99B82"); _ridge(p, 21, 560, 6, "#8FA38C")
    p.rect(0, HORIZON, 1280, 148, "#EDBE62")
    V = 800; C = ["#EDBE62", "#F3D084", "#D99A4A", "#B9B05C", "#E7AC52", "#8DA268"]; q = random.Random(9)
    ys = [572, 580, 592, 612, 646, 720]; xs = [-5200, -3300, -2150, -1300, -640, -60, 420, 1240, 1900, 2700, 3900, 5600, 7400]
    X = lambda b, y: V + (b - V) * (y - HORIZON + 7) / 155
    prev = {}
    for r, (a, b) in enumerate(zip(ys, ys[1:])):
        for k, (u, v) in enumerate(zip(xs, xs[1:])):
            c = q.choice([z for z in C if z not in (prev.get(k), prev.get(-1))]); prev[k] = prev[-1] = c
            if u == 420 and r >= 2: c = "#F3D084"
            p.fill([(X(u, a), a), (X(v, a), a), (X(v, b), b), (X(u, b), b)], c)
            if r >= 2 and u != 420:
                for j in range(1, 9): z = u + (v - u) * j / 9; w = 3.2; p.fill([(X(z, a), a), (X(z + 16, a), a), (X(z + 16, b), b), (X(z, b), b)], dark(c, .12))
    for y0, x0, x1, h in ((580, 600, 760, 17), (580, 1100, 1280, 15), (592, -10, 130, 22)):
        x = x0
        while x < x1: g = h * q.uniform(.8, 1.15); p.fill(_oval(x, y0 - g * .5, g * .2, g * .55, 18), "#4F7F6B" if q.random() < .6 else "#3C6B5C"); x += h * .5

def _farm(p):
    x, y = 660, 596
    p.rect(x, y - 15, 34, 15, CREAM); p.rect(x + 24, y - 15, 22, 15, "#E4CDAA"); p.fill([(x - 3, y - 14), (x + 5, y - 27), (x + 42, y - 27), (x + 49, y - 14)], "#C23B24"); p.rect(x + 7, y - 10, 6, 10, INK); p.rect(x + 18, y - 10, 5, 5, INK); p.rect(x + 33, y - 32, 5, 8, "#8E2A1E")

def _bale(p, x, y, r):
    p.fill(_oval(x + r * 1.1, y, r * 1.9, r * .22, 30), "#B97D3A")
    p.fill([(x, y - 2 * r), (x + r * 1.3, y - 1.9 * r), (x + r * 1.3, y - .04 * r), (x, y)], "#C98C3E"); p.fill(_oval(x + r * 1.3, y - .97 * r, r * .72, r * .93, 30), "#C98C3E")
    p.fill(_oval(x, y - r, r * .78, r, 34), "#F1C466")
    for k in (.72, .44, .18): p.fill(_oval(x, y - r, r * .78 * k + 1.2, r * k + 1.4, 30), "#C98C3E"); p.fill(_oval(x, y - r, r * .78 * k, r * k, 30), "#F1C466")


def country(p: Print, *, sun: float | None = 556, farm: bool = True, bales: bool = True) -> None:
    """The morning sky over wheat fields."""
    _sky(p, sun)
    _land(p)
    if farm:
        _farm(p)
    if bales:
        _bale(p, 86, 704, 24)
    _bale(p, 1210, 700, 21)


FAR = ((196, 0.36, 1, 2), (404, 0.25, 4, 1), (548, 0.17, 6, 0), (1222, 0.20, 2, 1), (322, 0.15, 0, 2))  # where, how large, sacks gone, colours


def others(p: Print, which: Sequence[int] = (0, 1, 2, 3, 4)) -> None:
    """Balloons further away, each as high as the sacks it has thrown out."""
    sheets = []
    for x, s, off, kit in (FAR[i] for i in which):
        page, foot = Print(), HORIZON + 118 * s
        page.fill(_oval(x + 70 * s, foot + 1, 150 * s, 9 * s, 24), "#B98A4C")
        balloon(page, x, foot, s, dropped=off, kit=kit)
        sheets.append(page)
    side_by_side(p, sheets)


def field(p: Print, y: float) -> None:
    """The ground of a page without a landscape: a strip of wheat from ``y`` to the lower edge."""
    p.rect(0, y, 1280, 720 - y, FIELD_L)
    p.rect(0, y, 1280, 5, FIELD_D)


def hero(p: Print, cx: float = 930, *, dropped: int = 3, slots: int = SLOTS, landed: int = 2, falling: bool = True, floor: float = 690, s: float = 1.0) -> None:
    """The balloon of the cover: ``landed`` sacks already lie on the ground, one more is ``falling``."""
    p.fill(_oval(cx + 116 * s, floor + 3, 136 * s, 11 * s, 60), FIELD_D)
    balloon(p, cx, floor, s, dropped=dropped, slots=slots, detail=2)
    hand, base = cx - 104 * s, floor - height(s, dropped)
    for k in range(landed):
        x = hand - (18 + 70 * k) * s
        p.fill(_oval(x + 6, floor + 6, 36 * s, 6 * s, 30), FIELD_D)
        if k % 2 == 0:
            sack(p, x, floor - 62 * s, 1.6 * s, turn=-0.07)
        else:
            sack(p, x - 36 * s, floor - 18 * s, 1.6 * s, turn=-1.42)
    if falling:
        y = base - 52 * s
        sack(p, hand - 4 * s, y, 1.95 * s, turn=0.24, body=RED, cord=INK)
        q = random.Random(3)
        for j in range(9):
            p.fill(_oval(hand + q.uniform(-5, 5) * s, y - (3 + j * 2.4) * s, q.uniform(1.1, 2.0) * s, 1.2 * s, 8), "#B97D3A")


# ---------------------------------------------------------------- numbers


def side_by_side(paper: Print, sheets: Sequence[Print]) -> None:
    """Things that do not touch each other, laid down together so that each colour is as few shapes as possible."""
    rows = [list(sheet.layers) for sheet in sheets]
    while any(rows):
        color = max(rows, key=len)[0][0]  # whoever is furthest behind goes first, so that they stay in step
        for row in rows:
            if row and row[0][0] == color:
                for shape in row.pop(0)[1]:
                    paper.fill(shape, color)


def _cell(most: float) -> float:
    ten = 10 ** math.floor(math.log10(most / 10))
    return next(ten * m for m in (1, 2, 5, 10, 20) if most / (ten * m) <= 8)


def climb(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, cell: float | None = None) -> list[Point]:
    """A balloon for each number, its basket exactly as high above the ground as the number is large; one piece of the rope is
    ``cell``. The one that matters is red. Returns the middle of each balloon and its top."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) < 0 or max(values) <= 0:
        raise BalloonError("要 2–7 个不小于 0 的数，至少一个大于 0")
    most = max(values)
    cell = cell or _cell(most)
    if most / cell > 24:
        raise BalloonError("绳子的节数太多，数不清；让一节代表更多（cell 调大）")
    step, floor = w / len(values), y + h - 10
    s = min(step * 0.86 / (2 * WIDE), h * 0.52 / -CROWN)
    if s < 0.13:
        raise BalloonError("气球太小，看不清；少放几只，或者把 box 放大")
    reach = floor - y + CROWN * s - 2
    sheets, out = [], []
    for i, v in enumerate(values, 1):
        page, mid = Print(), x + step * (i - 0.5)
        page.fill(_oval(mid + 24 * s, floor + 3, 120 * s, 5, 24), FIELD_D)
        balloon(page, mid, floor, s, high=reach * v / most, cell=reach * cell / most, kit=1 if i == focus else 2, slots=0)
        sheets.append(page)
        out.append((mid, floor - reach * v / most + CROWN * s))
    side_by_side(paper, sheets)
    return out


def ballast(paper: Print, count: int, left: int, box: Box) -> None:
    """One balloon with ``count`` sacks of sand, ``left`` of them still on board: the others lie on the ground, and it is one
    piece of rope up in the air for each of them."""
    x, y, w, h = box
    if not 1 <= count <= 12 or not 0 <= left <= count:
        raise BalloonError("一共 1–12 袋，剩下的不能比一共的多")
    off = count - left
    s = min(h / (-CROWN + 22 + off * 30), w / 2 / (2 * WIDE), 1.0)
    if s < 0.24:
        raise BalloonError("气球太小，袋子数不清；把 box 放大")
    floor, mid = y + h - 14 * s, x + w * (0.5 if not off else 0.30)
    cell = min(STEP * 1.5, (h / s + CROWN - 22) / max(off, 1)) * s
    paper.fill(_oval(mid + 40 * s, floor + 3 * s, 150 * s, 9 * s, 30), FIELD_D)
    balloon(paper, mid, floor, s, high=off * cell, cell=cell, kit=0, slots=count, dropped=off, )
    if off:
        start = mid + 205 * s
        each = min(off, 6)
        k = min((x + w - start) / each / 29, h / 2 / 50, 2.4)
        sheets = []
        for row in range((off + 5) // 6):
            for i in range(min(6, off - row * 6)):
                page = Print()
                sack(page, start + 29 * k * (i + 0.5), floor - 41 * k - row * 47 * k, k)
                sheets.append(page)
        side_by_side(paper, sheets)


def steps(paper: Print, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One balloon for each step: every step throws out one more sack and is one piece of rope higher; those after ``focus`` are
    still on the ground with everything on board."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise BalloonError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise BalloonError("focus 是第几步，从 1 数起")
    cell, floor, done = w / count, y + h - 10, focus or count
    s = min(cell * 0.84 / (2 * WIDE), h * 0.62 / -CROWN)
    if s < 0.15:
        raise BalloonError("地方太小，气球看不清；把 box 放大")
    piece = min((floor - y + CROWN * s - 2) / count, 62 * s)
    sheets, spots = [], []
    for i in range(1, count + 1):
        page, off, mid = Print(), i if i <= done else 0, x + cell * (i - 0.5)
        page.fill(_oval(mid + 24 * s, floor + 3, 120 * s, 5, 24), FIELD_D)
        balloon(page, mid, floor, s, high=off * piece, cell=piece, kit=1 if i == focus else 2, slots=count, dropped=off)
        sheets.append(page)
        spots.append((mid, floor - off * piece))
    side_by_side(paper, sheets)
    return spots


def pile(paper: Print, count: int, box: Box, *, first: int = 0) -> int:
    """``count`` sacks in a heap, one for each; the ``first`` of them, from the bottom, are pale and the others red. Returns how
    many were drawn."""
    x, y, w, h = box
    if not 1 <= count <= 78 or not 0 <= first <= count:
        raise BalloonError("要 1–78 袋，浅色的不能比一共的多")
    base = next(n for n in range(1, 13) if n * (n + 1) // 2 >= count)
    rows, rest = [], count
    while rest:
        rows.append(min(base - len(rows), rest))
        rest -= rows[-1]
    k = min(w / base / 26, h / (44 + 33 * (len(rows) - 1)))
    if k < 0.7:
        raise BalloonError("袋子太小，数不清；把 box 放大")
    done = count
    for r in range(len(rows) - 1, -1, -1):  # from the top down: the lower ones are nearer
        done -= rows[r]
        full, sheets = base - r, []
        for i in range(rows[r]):
            page = Print()
            red = done + i >= first
            sack(page, x + w / 2 + (i - (full - 1) / 2) * 26 * k, y + h - 42.6 * k - r * 33 * k, k, body=RED if red else SACK, cord=INK if red else RED, loop=False)
            sheets.append(page)
        side_by_side(paper, sheets)
    return count
