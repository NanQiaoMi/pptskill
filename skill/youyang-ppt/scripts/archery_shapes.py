"""Archery: one arrow is one try, and how far it sits from the middle is how far it was off.

``Range`` is a straw target on a lawn seen from the side, with the arrows and what they throw a shadow on. ``target`` is the same
target straight on, ``strips`` stands slices of it next to each other to compare numbers, ``hits`` counts what is on the target
and what lies in the grass, ``steps`` shows one target for each step. Everything is a flat polygon, so nothing needs a
gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from math import atan2, cos, pi, radians, sin, sqrt

from cyanotype_shapes import Print, _ribbon, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Shot = tuple[float, float]  # how many rings from the middle, and which way (degrees, 0 to the right, counted upwards)

RING = 0.1  # ten rings make the paper, whose radius is 1
GRASS, STRIPE, DEEP, DARK, PALE = "#A9D34E", "#9FCB45", "#6FA52E", "#4C8427", "#C6E57A"
INK, RED, WHITE = "#12331C", "#98101A", "#FFFDF4"
STRAW, STRAW_L, STRAW_D, STRAW_X = "#E0B65C", "#F0CF80", "#B98736", "#80561F"
WOOD, WOOD_L, WOOD_D = "#A9683A", "#C98A55", "#6E3E22"
VANE_RED, VANE_DARK = "#E5392C", "#B3221C"
ZONES = ((1.0, "#F8F4E8", "#C9C6B8"), (0.8, "#25282E", "#0E1013"), (0.6, "#2C8CCB", "#1B5F92"), (0.4, "#E5392C", "#A81F1A"), (0.2, "#FFD335", "#D29B17"))
BOSS, THICK = 1.2, 0.34
BACK = -THICK - 0.06
R_SHAFT, LONG = 0.020, 1.12
VANE = ((0.06, 0.0), (0.045, 0.074), (0.07, 0.086), (0.13, 0.080), (0.21, 0.060), (0.31, 0.028), (0.39, 0.0))


class ArcheryError(ValueError):
    """The arrows cannot be shot like this; the message says what to change."""


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def add(a, b, k=1.0):
    return tuple(x + y * k for x, y in zip(a, b))


def unit(a):
    return tuple(x / sqrt(dot(a, a)) for x in a)


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


SUN = (0.90, -0.62, 0.60)
LIGHT = unit(tuple(-x for x in SUN))


def disc(r: float, n: int = 72) -> list[Point]:
    return [(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n)) for i in range(n)]


def _hull(points: Sequence[Point]) -> list[Point]:
    points, out = sorted(set(points)), []
    for half in (points, points[::-1]):
        part: list[Point] = []
        for q in half:
            while len(part) > 1 and (part[-1][0] - part[-2][0]) * (q[1] - part[-2][1]) - (part[-1][1] - part[-2][1]) * (q[0] - part[-2][0]) <= 0:
                part.pop()
            part.append(q)
        out += part[:-1]
    return out


# ---------------------------------------------------------------- the target on the lawn


class Range:
    """A straw target on its stand on a mown lawn. ``shots`` are where the arrows sit; ``miss`` is how many rings off the last
    one came down in the grass, ``stuck`` are more arrows planted there; with ``holes`` they have been pulled out again."""

    def __init__(self, shots: Sequence[Shot] = (), *, miss: float | None = None, stuck: Sequence[Point] = (), holes: bool = False, mean: float | None = None,
                 focal: float = 1960, middle: Point = (930, 344), look: tuple[float, float, float] = (0.0, 1.52, 0.0), yaw: float = 36, clear: Box = (0, 0, 640, 420)) -> None:
        if any(not 0 <= r <= 10 for r, _ in shots):
            raise ArcheryError("靶上只有十环；偏得更远的用 miss 落在草里")
        if miss is not None and not 16 <= miss <= 40:
            raise ArcheryError("落在草里的那支离靶心 16–40 环")
        self.shots, self.miss, self.stuck, self.holes, self.mean, self.clear = tuple(shots), miss, tuple(stuck), holes, mean, clear
        self.C, self.EYE, self.FOCAL, self.MID = (0.0, 1.52, 0.0), (0.0, 5.0, -8.4), focal, middle
        turn, tilt = radians(yaw), radians(12)
        self.F = unit(sub(look, self.EYE))
        self.S = unit(cross((0, 1, 0), self.F))
        self.U = cross(self.F, self.S)
        self.N0 = (-sin(turn), 0.0, -cos(turn))
        self.N = add(tuple(cos(tilt) * x for x in self.N0), (0, 1, 0), sin(tilt))
        self.UP = add(tuple(-sin(tilt) * x for x in self.N0), (0, 1, 0), cos(tilt))
        self.E1 = (cos(turn), 0.0, -sin(turn))
        self.foot = -(self.C[1] + BACK * sin(tilt)) / cos(tilt)

    def face(self, pts, c=0.0):
        return [self.eye(self.at(a, b, c)) for a, b in pts]

    def crop(self, p, shapes, color):
        for shape in shapes:
            shape = overlap(shape, [(0, 0), (1280, 0), (1280, 720), (0, 720)])
            if len(shape) > 2:
                p.fill(shape, color)

    def depth(self, q): return dot(sub(q, self.EYE), self.F)


    def eye(self, q):
        v = sub(q, self.EYE); z = dot(v, self.F)
        return self.MID[0] + self.FOCAL*dot(v, self.S)/z, self.MID[1] - self.FOCAL*dot(v, self.U)/z


    def at(self, a, b, c=0.0):
        """A point of the target: a to the right, b up, c towards the archer."""
        return tuple(self.C[i] + a*self.E1[i] + b*self.UP[i] + c*self.N[i] for i in range(3))


    def ground(self, q):
        """Where the shadow of this point falls on the lawn."""
        return add(q, SUN, q[1]/-SUN[1])


    def on_face(self, q):
        """Where the shadow of this point falls on the target, in its own coordinates."""
        v = sub(q, self.C); k = dot(v, self.N)/-dot(SUN, self.N); v = add(v, SUN, k)
        return dot(v, self.E1), dot(v, self.UP)


    def beam(self, p, a, b, side, thick, w, h, tones=(WOOD_L, WOOD, WOOD_D)):
        """A squared beam from a to b; only the sides that can be seen."""
        a8 = [add(add(q, side, i*w/2), thick, j*h/2) for q in (a, b) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        mid = tuple((x+y)/2 for x, y in zip(a, b))
        for f in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 1, 2, 3), (4, 5, 6, 7)):
            q = [a8[i] for i in f]; n = unit(cross(sub(q[1], q[0]), sub(q[2], q[0]))); m = tuple(sum(x[k] for x in q)/4 for k in range(3))
            if dot(n, sub(m, mid)) < 0: n = tuple(-x for x in n)
            if dot(n, sub(self.EYE, m)) <= 0: continue
            lit = dot(n, LIGHT)
            self.crop(p, [[self.eye(x) for x in q]], tones[0] if lit > .62 else tones[1] if lit > .12 else tones[2])


    def arrows(self):
        q, out = random.Random(5), []
        for r, turn in self.shots:
            k = radians(turn)
            d = unit(add(add(add((0, 0, 0), self.N0, 1), (0, 1, 0), .17 + q.uniform(-.035, .035)), self.E1, q.uniform(-.05, .05)))
            out.append((self.at(r*RING*cos(k), r*RING*sin(k)), d, LONG + q.uniform(-.04, .03)))
        return out


    def strays(self):
        """Arrows in the grass: the one that missed, as far from the middle as it was off, and those planted there."""
        out = []
        if self.miss is not None:
            flat, k = sqrt((self.miss*RING)**2 - self.C[1]**2), radians(196)
            out.append(((self.C[0] + flat*cos(k), 0.0, self.C[2] + flat*sin(k)), unit(add(self.N0, (0, 1, 0), .92)), LONG - .06))
        for i, (x, z) in enumerate(self.stuck):
            out.append(((x, 0.0, z), unit(add(add(self.N0, (0, 1, 0), 2.6), self.E1, (-.28, .10, .30, -.08, .2)[i % 5])), LONG - .1))
        return out


    def vanes(self, root, d, long):
        p = unit(cross(d, (0, 1, 0))); q = cross(p, d); tail = add(root, d, long); out = []
        for turn in (112, 232, 352):
            r = add(tuple(cos(radians(turn))*x for x in p), q, sin(radians(turn)))
            out.append((r, unit(cross(d, r)), [add(add(tail, d, -u), r, R_SHAFT*.6 + v) for u, v in VANE], turn == 112))
        return tail, out


    def shadow_parts(self, root, d, long):
        tail, vs = self.vanes(root, d, long)
        return [root, tail], [v[2] for v in vs]


    def arrow(self, p, root, d, long):
        tail, vs = self.vanes(root, d, long); see = unit(sub(self.EYE, tail))
        behind = [v for v in vs if dot(v[0], see) < 0]; front = [v for v in vs if dot(v[0], see) >= 0]

        reds = sorted((v for v in vs if not v[3]), key=lambda v: -abs(dot(v[1], LIGHT)))

        def vane(v):
            r, n, shape, cock = v; lit = abs(dot(n, LIGHT))
            tone = ("#FFFDF4" if lit > .2 else "#E4E1D3") if cock else "#E5392C" if v is reds[0] else "#B3221C"
            p.fill([self.eye(x) for x in shape], tone)
            for u, w in ((.11, .068), (.19, .055), (.27, .032)):
                a, b = add(add(tail, d, -u), r, R_SHAFT), add(add(tail, d, -u + .03), r, R_SHAFT + w)
                p.fill(_ribbon([self.eye(a), self.eye(b)], .9), mix(tone, "#000000", .22))

        for v in sorted(behind, key=lambda v: dot(v[0], see)): vane(v)
        (x0, y0), (x1, y1) = self.eye(root), self.eye(tail)
        w0, w1 = 2*R_SHAFT*self.FOCAL/self.depth(root), 2*R_SHAFT*self.FOCAL/self.depth(tail)
        l = sqrt((x1-x0)**2+(y1-y0)**2); nx, ny = -(y1-y0)/l, (x1-x0)/l
        if ny > 0: nx, ny = -nx, -ny

        def bar(a, b, lo, hi, color):
            q = [(x0+(x1-x0)*k + nx*(w0+(w1-w0)*k)*h/2, y0+(y1-y0)*k + ny*(w0+(w1-w0)*k)*h/2) for k, h in ((a, lo), (b, lo), (b, hi), (a, hi))]
            p.fill(q, color)

        bar(0, .965, -1, 1, "#7A4A22"); bar(0, .965, -.25, 1, "#F2D59A")
        for a, b in ((.60, .625), (.64, .648)): bar(a, b, -1, 1, INK)
        bar(.945, 1.0, -1.2, 1.2, "#7E1512"); bar(.945, 1.0, -.3, 1.2, "#E5392C")
        bar(.985, 1.004, -.4, .4, "#3B0A09")
        for v in sorted(front, key=lambda v: dot(v[0], see)): vane(v)


    def legs(self):
        return [(self.at(s*.13, 1.42, BACK), self.at(s*1.04, self.foot, BACK)) for s in (-1, 1)]


    def rear(self):
        top = self.at(0, 1.34, BACK - .10); b = add((self.C[0], 0, self.C[2]), self.N0, -2.0)
        return top, (b[0], 0.0, b[2])


    def ground_shadow(self, p):
        solid = [[self.at(a, b, c) for a, b in disc(BOSS, 48) for c in (0, -THICK)]]
        for a, b in self.legs() + [self.rear()]: solid.append([add(add(q, self.E1, i*.05), self.N, j*.04) for q in (a, b) for i in (-1, 1) for j in (-1, 1)])
        solid.append([self.at(a, -BOSS-.035+b, c) for a in (-.66, .66) for b in (-.035, .035) for c in (.03, -THICK-.07)])
        for s in solid: self.crop(p, [_hull([self.eye(self.ground(q)) for q in s])], DEEP)
        for q in [b for _, b in self.legs()] + [self.rear()[1]]: x, y = self.eye(q); self.crop(p, [[(x+3+24*cos(k*pi/12), y+7*sin(k*pi/12)) for k in range(24)]], DEEP)


    def boss(self, p):
        """The straw butt: four ropes thick, coiled ring by ring in front."""
        n, ply = 96, 4
        p.fill(_hull(self.face(disc(BOSS, n)) + self.face(disc(BOSS, n), -THICK)), STRAW_D)
        facets, seams, twists = [], [], []
        for k in range(ply):
            c0, c1 = -THICK + THICK * k / ply, -THICK + THICK * (k + 1) / ply
            for i in range(n):
                a, b = 2 * pi * i / n, 2 * pi * (i + 1) / n
                m = (a + b) / 2
                out = add(tuple(cos(m) * x for x in self.E1), self.UP, sin(m))
                if dot(out, sub(self.EYE, self.at(BOSS * cos(m), BOSS * sin(m), c0))) <= 0:
                    continue
                tone = min(5, max(0, int((dot(out, LIGHT) + 0.45) * 6))) / 5
                edge = lambda u, c0=c0, c1=c1, a=a, b=b: [self.eye(self.at(BOSS * cos(v), BOSS * sin(v), c0 + (c1 - c0) * u)) for v in (a, b)]  # noqa: E731
                lo, low, hi = edge(0), edge(0.2), edge(1)
                facets.append(([lo[0], lo[1], hi[1], hi[0]], mix(STRAW_D, STRAW, tone)))
                seams.append([lo[0], lo[1], low[1], low[0]])
                twists.append(_ribbon([low[0], hi[1]], 1.3))
        for tone in dict.fromkeys(q for _, q in facets):
            for shape, q in facets:
                if q == tone:
                    p.fill(shape, tone)
        for shape in seams:
            p.fill(shape, STRAW_X)
        for shape in twists:
            p.fill(shape, mix(STRAW_D, STRAW_X, 0.45))
        p.fill(self.face(disc(BOSS, n)), STRAW)
        for r in (1.2, 1.133, 1.066):
            q = disc(r, n); s = disc(r-.012, n)
            p.fill(self.face(q), STRAW_X); p.fill(self.face(s), STRAW_L)
            s2 = [(a+.012, b-.014) for a, b in disc(r-.024, n)]; p.fill(self.face(s2), STRAW)
            m = int(r*84)
            for i in range(m):
                k = 2*pi*i/m; p.fill(_ribbon(self.face([((r-.012)*cos(k), (r-.012)*sin(k)), ((r-.064)*cos(k+.045), (r-.064)*sin(k+.045))]), 1.2), STRAW_D)


    def paper(self, p, shots):
        """The paper, from the outside in; a shadow takes the dark tone of the zone it falls on."""
        dark = []
        for root, d, long in shots:
            line, blades = self.shadow_parts(root, d, long); a, b = (self.on_face(q) for q in line)
            dark += [_ribbon([a, b], 2*R_SHAFT)] + [[self.on_face(q) for q in v] for v in blades]
        rim = [(a+.012, b-.02) for a, b in disc(1.012)]
        p.fill(self.face(rim), STRAW_D)
        for v in dark:
            cut = overlap(v, disc(BOSS-.01))
            if len(cut) > 2: p.fill(self.face(cut), STRAW_D)
        for r, tone, low in ZONES:
            p.fill(self.face(disc(r)), tone)
            for v in dark:
                cut = overlap(v, disc(r))
                if len(cut) > 2: p.fill(self.face(cut), low)
            line = "#F8F4E8" if tone == "#25282E" else "#25282E"
            ring = self.face(disc(r-RING, 90)); p.fill(_ribbon(ring + ring[:1], 1.3), line)
        ring = self.face(disc(.05, 40)); p.fill(_ribbon(ring + ring[:1], 1.1), "#25282E")
        for s in (-1, 1): p.fill(_ribbon(self.face([(-.016, s*.016), (.016, -s*.016)]), 1.3), "#25282E")
        for k in (45, 135, 225, 315):
            a, b = .955*cos(radians(k)), .955*sin(radians(k)); p.fill(self.face([(a+.008+x, b-.01+y) for x, y in disc(.02, 16)]), "#B9B6A8"); p.fill(self.face([(a+x, b+y) for x, y in disc(.018, 16)]), WOOD_D)


    def lawn(self, p):
        """The broad stripes a mower leaves, along the line of the shot."""
        e = self.E1; w = 1.15
        for k in range(-15, 13, 2):
            q = [add(add((0, 0, 0), e, a*w), self.N0, c) for a, c in ((k, -26), (k+1, -26), (k+1, 6.0), (k, 6.0))]
            self.crop(p, [[self.eye(x) for x in q]], STRIPE)


    def tuft(self, p, x, z, k, color, seed, n=6):
        q = random.Random(seed)
        for i in range(n):
            a = (i/(n-1)-.5)*1.5 + q.uniform(-.12, .12); h = k*q.uniform(.6, 1.0)*(1.1-abs(a)*.45); b = (x + (i/(n-1)-.5)*k*.5, 0, z)
            r = self.eye(b); tip = self.eye((b[0]+sin(a)*h, h*cos(a), z)); m = self.eye((b[0]+sin(a)*h*.35, h*.55, z)); w = .035*self.FOCAL/self.depth(b)*k/.2
            self.crop(p, [_ribbon([r, m, tip], lambda u: w*(1-u)+.3)], color)


    def daisy(self, p, x, z, k=.05):
        b, h = (x, 0, z), (x, .16, z)
        self.tuft(p, x, z, .07, DARK, int(x*100), 4); p.fill(_ribbon([self.eye(b), self.eye(h)], 2), DARK); cx, cy = self.eye(h); r = k*self.FOCAL/self.depth(h)
        for i in range(9):
            a = 2*pi*i/9; p.fill([(cx+r*(.62*cos(a)+.42*cos(a)*cos(v)-.2*sin(a)*sin(v)), cy+.62*r*(.62*sin(a)+.42*sin(a)*cos(v)+.2*cos(a)*sin(v))) for v in (j*pi/5 for j in range(10))], "#FFFDF4")
        p.fill([(cx+r*.3*cos(v), cy+r*.22*sin(v)) for v in (j*pi/6 for j in range(12))], "#FFD335")


    def meadow(self, p):
        q = random.Random(11)
        with p.apart():
            for i in range(150):
                x, z = q.uniform(-4.6, 2.6), q.uniform(-2.6, 5.0); sx, sy = self.eye((x, 0, z))
                if not (10 < sx < 1270 and 20 < sy < 712) or (self.clear[0] <= sx < self.clear[2] and self.clear[1] <= sy < self.clear[3]): continue
                self.tuft(p, x, z, q.uniform(.07, .12), DEEP if i % 3 else PALE, i, 4)


    def lay(self, p: Print, *, target: bool = True, flowers: bool = True) -> None:
        """Draw all of it."""
        shots, strays = self.arrows(), self.strays()
        seen = [] if self.holes else shots
        self.lawn(p)
        self.meadow(p)
        if target:
            self.ground_shadow(p)
        for lost in strays:
            line, blades = self.shadow_parts(*lost)
            self.crop(p, [_ribbon([self.eye(self.ground(x)) for x in line], 6 * self.FOCAL / 1960)] + [[self.eye(self.ground(x)) for x in v] for v in blades], DEEP)
        if target:
            self._stand(p)
            self.boss(p)
            self.paper(p, seen)
            self._ledge(p)
            if self.mean is not None:  # how far off they were on average, as a dashed ring
                turns = [2 * pi * i / 120 for i in range(121)]
                ring = self.face([(self.mean * RING * cos(a), self.mean * RING * sin(a)) for a in turns])
                for i in range(0, 120, 6):
                    p.fill(_ribbon(ring[i : i + 4], 3.6 * self.FOCAL / 1960), WHITE)
        if target:
            for root, _, _ in shots:
                a, b = self.on_face(root)
                p.fill(self.face([(a + x, b + y) for x, y in disc(0.026, 18)]), "#1A120C")
        for root, d, long in sorted(seen, key=lambda s: -self.depth(add(s[0], s[1], s[2]))):
            self.arrow(p, root, d, long)
        for root, d, long in sorted(strays, key=lambda s: -self.depth(s[0])):
            self.arrow(p, root, d, long)
            x, _, z = root
            self.tuft(p, x, z - 0.02, 0.20, DARK, 3, 7)
            self.tuft(p, x + 0.05, z - 0.05, 0.13, DEEP, 8, 5)
        if flowers:
            for x, z in ((-3.05, -0.55), (-2.86, -0.72), (-3.2, -0.80)):
                self.daisy(p, x, z)

    def _stand(self, p):
        a, b = self.rear()
        self.beam(p, a, b, self.E1, unit(cross(sub(b, a), self.E1)), 0.09, 0.07)
        for a, b in self.legs():
            along = unit(sub(b, a))
            self.beam(p, a, b, unit(cross(along, self.N)), self.N, 0.10, 0.07)
        self.beam(p, self.at(-0.62, 1.0, BACK - 0.07), self.at(0.62, 1.0, BACK - 0.07), self.UP, self.N, 0.08, 0.05)
        self.beam(p, self.at(-0.24, 1.33, BACK - 0.02), self.at(0.24, 1.33, BACK - 0.02), self.UP, self.N, 0.035, 0.035)
        q = self.rear()[1]
        self.tuft(p, q[0], q[2] - 0.05, 0.16, DARK, 21, 6)
        for (_, q), s in zip(self.legs(), (4, 9)):
            self.tuft(p, q[0], q[2] - 0.07, 0.17, DARK, s, 7)

    def _ledge(self, p):
        ledge = -BOSS - 0.035
        self.beam(p, self.at(-0.66, ledge, -THICK / 2 - 0.02), self.at(0.66, ledge, -THICK / 2 - 0.02), self.UP, self.N, 0.07, THICK + 0.10)
        top, cast = ledge + 0.035, []
        for a, b in disc(BOSS, 48):
            for c in (0, -THICK):
                k = (b - top) / -dot(SUN, self.UP)
                cast.append((a + k * dot(SUN, self.E1), c + k * dot(SUN, self.N)))
        lo, hi = -THICK / 2 - 0.02 - (THICK + 0.10) / 2, -THICK / 2 - 0.02 + (THICK + 0.10) / 2
        shape = overlap(_hull(cast), [(-0.66, lo), (0.66, lo), (0.66, hi), (-0.66, hi)])
        if len(shape) > 2:
            p.fill([self.eye(self.at(a, top, c)) for a, c in shape], WOOD_D)


# ---------------------------------------------------------------- the target straight on


def stripes(paper: Print, *, top: float = 0) -> None:
    """The mown lawn as a plain ground for a page."""
    for x in range(-600, 1500, 300):
        shape = overlap([(x + 420, 0), (x + 570, 0), (x + 150, 720), (x, 720)], [(0, top), (1280, top), (1280, 720), (0, 720)])
        if len(shape) > 2:
            paper.fill(shape, STRIPE)


def dart(paper: Print, hit: Point, size: float, *, pale: bool = False, up: bool = False) -> None:
    """An arrow that sits in the target, seen from behind the archer: it points at ``hit``, its feathers towards us, below it or
    ``up`` above it."""
    (x, y), s = hit, size
    way = -1 if up else 1
    tail = (x - 0.62 * s, y + way * 0.86 * s)
    paper.fill([(x + a, y + b) for a, b in disc(0.12 * s, 12)], "#1A120C")
    paper.fill(_ribbon([hit, tail], 0.15 * s), "#7A4A22")
    paper.fill(_ribbon([(x - 0.02 * s, y - 0.015 * s), (tail[0] - 0.02 * s, tail[1] - 0.015 * s)], 0.08 * s), "#F2D59A")
    back = (0.22 * s, -0.31 * s * way)
    tones = (("#FFFDF4", "#E4E1D3", "#CFCBBB") if pale else (VANE_RED, WHITE, VANE_DARK))
    for turn, tone in zip((200, 80, 320), tones):
        a = radians(turn)
        u, v = 0.42 * s * cos(a), -0.42 * s * sin(a) * way
        paper.fill([tail, (tail[0] + u, tail[1] + v), (tail[0] + u * 0.8 + back[0], tail[1] + v * 0.8 + back[1]), (tail[0] + back[0] * 1.5, tail[1] + back[1] * 1.5)], tone)
    paper.fill([(tail[0] + a, tail[1] + b) for a, b in disc(0.11 * s, 12)], "#7E1512" if not pale else "#8C897B")


def spot(x: float, y: float, r: float, shot: Shot) -> Point:
    """Where a shot sits on a target with its middle at (x, y) and paper of radius ``r``."""
    return x + shot[0] * RING * r * cos(radians(shot[1])), y - shot[0] * RING * r * sin(radians(shot[1]))


def target(paper: Print, x: float, y: float, r: float, shots: Sequence[Shot] = (), *, size: float | None = None, first: int = 0, mean: float | None = None, legs: float = 0, plain: bool = False, blank: bool = False) -> None:
    """The target straight on, its paper of radius ``r``. The ``first`` arrows are pale, ``mean`` is a dashed ring, ``legs`` how
    far the stand reaches below the middle; ``blank`` leaves the straw without its paper."""
    if any(not 0 <= q <= 10 for q, _ in shots):
        raise ArcheryError("靶上只有十环；偏得更远的要落在草里")
    s = min(r * 0.24, 46) if size is None else size
    circle = lambda k, dx=0.0, dy=0.0, n=0: [(x + dx + a, y + dy + b) for a, b in disc(k * r, n or max(24, min(120, int(k * r * 0.5))))]  # noqa: E731
    if legs:
        paper.fill([(x + legs * 0.22 + 0.55 * r * cos(a) * 1.9, y + legs + 0.10 * r * sin(a)) for a in (2 * pi * i / 40 for i in range(40))], DEEP)
        for side in (-1, 1):
            foot, w = (x + side * r * 0.86, y + legs), r * 0.075
            paper.fill([(x + side * r * 0.35 - w, y), (x + side * r * 0.35 + w, y), (foot[0] + w, foot[1]), (foot[0] - w, foot[1])], WOOD)
            paper.fill([(x + side * r * 0.35 + w * 0.2, y), (x + side * r * 0.35 + w, y), (foot[0] + w, foot[1]), (foot[0] + w * 0.2, foot[1])], WOOD_D)
    else:
        paper.fill(circle(BOSS, r * 0.07, r * 0.09), DEEP)
    paper.fill(circle(BOSS), STRAW_X)
    paper.fill(circle(BOSS - 0.012), STRAW)
    rings = (1.133, 1.066) if not blank else tuple(0.066 * i for i in range(17, 0, -1))
    if not plain or blank:
        for k in rings if not plain else rings[::3]:
            paper.fill(_band(circle(k), circle(k - 0.012)), STRAW_X if not plain else STRAW_D)
    if not plain:
        n = 72
        for k in (1.188, 1.121, 1.054):
            for i in range(n):
                a = 2 * pi * i / n
                paper.fill(_ribbon([(x + k * r * cos(a), y + k * r * sin(a)), (x + (k - 0.052) * r * cos(a + 0.045), y + (k - 0.052) * r * sin(a + 0.045))], max(1.0, r * 0.006)), STRAW_D)
    if blank:
        return
    dark = []
    for shot in shots:
        u, v = spot(x, y, r, shot)
        dark.append(_ribbon([(u, v), (u + 0.95 * s, v + 1.05 * s)], 0.15 * s))
        dark.append([(u + 0.70 * s, v + 0.62 * s), (u + 1.24 * s, v + 1.00 * s), (u + 0.95 * s, v + 1.30 * s), (u + 0.58 * s, v + 0.88 * s)])
    paper.fill(circle(1.012, r * 0.008, r * 0.014), STRAW_D)
    for k, tone, low in ZONES:
        disk = circle(k)
        paper.fill(disk, tone)
        for shape in dark:
            piece = overlap(shape, disk)
            if len(piece) > 2:
                paper.fill(piece, low)
        if not plain:
            line = max(0.9, r * 0.005)
            paper.fill(_band(circle(k - RING), circle(k - RING - line / r)), "#F8F4E8" if tone == "#25282E" else "#25282E")
    paper.fill(circle(0.014, n=12), "#25282E")
    if mean is not None:
        turns = [2 * pi * i / 120 for i in range(121)]
        ring = [(x + mean * RING * r * cos(a), y + mean * RING * r * sin(a)) for a in turns]
        for i in range(0, 120, 6):
            paper.fill(_ribbon(ring[i : i + 4], max(3.0, r * 0.014)), WHITE)
    for i, shot in enumerate(shots):
        dart(paper, spot(x, y, r, shot), s, pale=i < first)


def _band(outer: list[Point], inner: list[Point]) -> list[Point]:
    """What lies between two circles, as one outline that goes round and comes back."""
    return [*outer, outer[0], inner[0], *inner[:0:-1], inner[0]]


def flying(paper: Print, tip: Point, turn: float, long: float, *, ground: str = "", pale: bool = False) -> None:
    """An arrow from the side: its point at ``tip``, the feathers ``long`` behind it, ``turn`` degrees below the horizontal."""
    a = radians(turn)
    at = lambda u, v: (tip[0] - u * long * cos(a) - v * long * sin(a), tip[1] - u * long * sin(a) + v * long * cos(a))  # noqa: E731
    vane = ((0.985, 0), (1.0, 0.055), (0.975, 0.064), (0.90, 0.058), (0.82, 0.036), (0.77, 0.0))
    if ground:
        dx, dy = long * 0.03, long * 0.07
        for shape in ([at(0, -0.012), at(1, -0.012), at(1, 0.012), at(0, 0.012)], [at(u, v) for u, v in vane], [at(u, -v) for u, v in vane]):
            paper.fill([(x + dx, y + dy) for x, y in shape], ground)
    upper, lower, mid = ((WHITE, "#CFCBBB", "#E4E1D3") if pale else (VANE_RED, VANE_DARK, WHITE))
    paper.fill([at(u, v) for u, v in vane], lower)
    paper.fill([at(u, -v) for u, v in vane], upper)
    paper.fill([at(u, v) for u, v in ((0.05, -0.012), (0.99, -0.012), (0.99, 0.012), (0.05, 0.012))], "#7A4A22")
    paper.fill([at(u, v) for u, v in ((0.05, -0.012), (0.99, -0.012), (0.99, 0.003), (0.05, 0.003))], "#F2D59A")
    paper.fill([at(u, v * 0.42) for u, v in vane], mid)
    for u in (0.70, 0.735):
        paper.fill([at(u, -0.0125), at(u + 0.016, -0.0125), at(u + 0.016, 0.0125), at(u, 0.0125)], INK)
    paper.fill([at(0, 0), at(0.05, -0.017), at(0.09, -0.013), at(0.09, 0.013), at(0.05, 0.017)], "#5C6670")
    paper.fill([at(0, 0), at(0.05, -0.017), at(0.09, -0.013), at(0.09, 0)], "#AEB8C0")
    paper.fill([at(0.985, -0.016), at(1.02, -0.016), at(1.02, 0.016), at(0.985, 0.016)], "#7E1512")


def planted(paper: Print, x: float, y: float, high: float, *, lean: float = 0) -> None:
    """An arrow that came down in the grass at (x, y)."""
    paper.fill([(x, y), (x + high * 0.62, y + high * 0.10), (x + high * 0.62, y + high * 0.15), (x, y + high * 0.03)], DEEP)
    flying(paper, (x, y + high * 0.03), 90 + lean, high)
    blades = [(-0.13, 0.17), (-0.07, 0.26), (0.0, 0.18), (0.06, 0.27), (0.13, 0.15)]
    for dx, up in blades:
        paper.fill([(x + (dx * 0.5 - 0.022) * high, y + high * 0.05), (x + dx * 1.3 * high, y - (up - 0.05) * high), (x + (dx * 0.5 + 0.022) * high, y + high * 0.05)], DARK)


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


def strips(paper: Print, values: Sequence[float], box: Box, *, ring: float | None = None) -> list[Point]:
    """A slice of the target for each number, its middle at the bottom: the arrow sits as far up as the number is large, and
    one ring is ``ring``. Returns the middle of each slice and its upper edge."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) < 0 or max(values) <= 0:
        raise ArcheryError("要 2–7 个不小于 0 的数，至少一个大于 0")
    most = max(values)
    if ring is None:
        ten = 10 ** math.floor(math.log10(most / 10))
        ring = next(ten * m for m in (1, 2, 5, 10, 20) if most / (ten * m) <= 9.6)
    if most / ring > 10:
        raise ArcheryError("靶上只有十环；让一环代表更多（ring 调大）")
    step = w / len(values)
    wide, edge = min(step * 0.52, 130), min(10.0, step * 0.05)
    if wide < 34 or h < 150:
        raise ArcheryError("靶条太窄，看不清；少放几条，或者把 box 放大")
    high, foot = h - edge * 2 - 14, y + h - edge - 14
    sheets, out = [], []
    for i, v in enumerate(values):
        page, mid = Print(), x + step * (i + 0.5)
        left = mid - wide / 2
        page.rect(left - edge * 2.2, foot + edge, wide + edge * 4.4, 14, WOOD)
        page.rect(left - edge, foot - high - edge, wide + edge * 2, high + edge * 2, STRAW_X)
        page.rect(left - edge + 1.5, foot - high - edge + 1.5, wide + edge * 2 - 3, high + edge * 2 - 1.5, STRAW)
        s = min(wide * 0.42, 44)
        hit = (mid + wide * 0.10, foot - high * v / ring / 10)
        cast = [_ribbon([hit, (hit[0] + 0.62 * s, hit[1] + 0.68 * s)], 0.15 * s)]
        for k, tone, low in ZONES:
            page.rect(left, foot - high * k, wide, high * 0.2, tone)
            zone = [(left, foot - high * k), (left + wide, foot - high * k), (left + wide, foot - high * (k - 0.2)), (left, foot - high * (k - 0.2))]
            for shape in cast:
                piece = overlap(shape, zone)
                if len(piece) > 2:
                    page.fill(piece, low)
        for k in range(1, 10, 2):
            page.rect(left, foot - high * k / 10 - 0.7, wide, 1.4, "#F8F4E8" if k == 7 else "#25282E")
        dart(page, hit, s, up=foot - hit[1] < 1.1 * s)  # close to the foot it would cover what is written below
        sheets.append(page)
        out.append((mid, foot - high - edge))
    side_by_side(paper, sheets)
    return out


def scatter(count: int, reach: float = 9.2) -> list[Shot]:
    """``count`` places spread evenly over the paper, from the middle outwards."""
    return [(reach * sqrt((i + 0.5) / count), i * 137.508 % 360) for i in range(count)]


def hits(paper: Print, count: int, on: int, box: Box) -> None:
    """``on`` of ``count`` arrows on the target, the others in the grass next to it."""
    x, y, w, h = box
    if not 1 <= count <= 60 or not 0 <= on <= count:
        raise ArcheryError("一共 1–60 支箭，上靶的不能比一共的多")
    lost = count - on
    r = min(h / 2 / 1.32, w / 2.6 if not lost else w * 0.52 / 2.6)
    if r < 60:
        raise ArcheryError("靶太小，箭数不清；把 box 放大")
    middle = x + w / 2 if not lost else x + r * 1.24
    target(paper, middle, y + h / 2, r, scatter(on), size=min(r * 0.24, 46) * min(1, sqrt(10 / max(on, 1))), plain=True)
    if not lost:
        return
    left, wide = middle + r * 1.42, x + w - middle - r * 1.42
    fits = lambda rows: min(h / rows / 1.22, wide / math.ceil(lost / rows) / 0.86, 210)  # noqa: E731
    rows = max(range(1, lost + 1), key=fits)
    high, each = fits(rows), math.ceil(lost / rows)
    if high < 34:
        raise ArcheryError("落在草里的箭太多，画不下；把 box 放宽")
    sheets, gap = [], wide / each
    for i in range(lost):
        row, n = divmod(i, each)
        page = Print()
        planted(page, left + gap * (n + 0.5) - high * 0.22, y + h / 2 + (row - (rows - 1) / 2) * high * 1.22 + high * 0.42, high)
        sheets.append(page)
    side_by_side(paper, sheets)


def steps(paper: Print, count: int, box: Box, *, focus: int | None = None) -> list[Point]:
    """One target for each step: three arrows on each as far as it has got, closer together every time; then empty ones."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise ArcheryError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise ArcheryError("focus 是第几步，从 1 数起")
    cell = w / count
    r = min(cell * 0.39, h / 2.62)
    if r < 38:
        raise ArcheryError("地方太小，靶看不清；把 box 放大")
    sheets, spots, at = [], [], focus or count
    for i in range(1, count + 1):
        page, off = Print(), 7.6 - 6.4 * (i - 1) / (count - 1)
        target(page, x + cell * (i - 0.5), y + h - r * 1.31, r, [(off, 75), (off * 0.92, 200), (off * 0.86, 320)] if i <= at else (), plain=True)
        sheets.append(page)
        spots.append((x + cell * (i - 0.5), y + h - r * 1.31))
    side_by_side(paper, sheets)
    return spots
