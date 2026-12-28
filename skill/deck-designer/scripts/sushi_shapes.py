"""A sushi conveyor belt: one plate is one, and where a plate has been taken an empty ring stays on the belt.

``belt`` lays the band along a ``Path``, seen through a ``Camera`` or straight on from a ``Spot``; ``plate`` and ``food`` put
something on it and ``stack`` piles up the empties. ``seats`` counts up to a hundred places, ``bars`` compares numbers by the
height of stacks and ``steps`` walks along the belt. ``roe``, ``tea``, ``chopsticks``, ``cloche`` and ``tag`` make the rest.
Everything is a flat polygon, so nothing needs a gradient, a filter or a clip path.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Sequence
from random import Random

from cyanotype_shapes import Print, _ribbon, mix
from garden_shapes import tidy  # noqa: F401 - pages tidy up with it
from honeycomb_shapes import Trimmed, Turned  # noqa: F401 - pages cut and turn with them
from texture_kit import overlap

Point = tuple[float, float]
Box = tuple[float, float, float, float]
pi, cos, sin, sqrt = math.pi, math.cos, math.sin, math.sqrt

BG, DEEP, CREAM, SALMON, INK = "#1B322B", "#11221D", "#F6EEDC", "#FF8F5E", "#1D2B25"
LINK, LINK2, GAP = "#E9E2CC", "#DAD2BA", "#A09A82"
RICE, RICE2, NORI, NORI2 = "#FFFDF4", "#E0DAC6", "#1D2B25", "#35483F"
PLATE = {"red": "#D93A26", "yellow": "#F3B72F", "blue": "#3C97CF"}
STEP, NEST, COUNTER, HALF, RAIL = 2.2, 0.29, -0.62, 1.20, 0.17  # a plate is 1 across the middle: place to place, plate on plate, the counter under the belt, the belt
TILT = math.asin(12.3 / math.hypot(0.2, 12.3, 15.9))  # how steeply we look down


class SushiError(ValueError):
    """The belt cannot be laid like this; the message says what to change."""


# ---------------------------------------------------------------- where things are


class Spot:
    """A place on the page: ``k`` pixels are one unit, x runs to the right, y up and z away from the reader."""

    def __init__(self, x: float, y: float, k: float) -> None:
        self.x, self.y, self.k = x, y, k

    def __call__(self, x: float, y: float, z: float) -> Point:
        return self.x + x * self.k, self.y - (y * cos(TILT) + z * sin(TILT)) * self.k

    def spot(self, x: float, z: float, y: float = 0) -> Spot:
        return Spot(*self(x, y, z), self.k)


class Camera:
    """The same view with perspective, for a belt that comes towards the reader."""

    def __init__(self, eye: tuple[float, float, float] = (0.2, 12.3, -15.9), focal: float = 1550, middle: Point = (640, 372)) -> None:
        long = math.hypot(*eye[1:])
        self.eye, self.focal, self.middle, self.u, self.f = eye, focal, middle, -eye[2] / long, eye[1] / long

    def _far(self, y: float, z: float) -> float:
        return (z - self.eye[2]) * self.u - (y - self.eye[1]) * self.f

    def __call__(self, x: float, y: float, z: float) -> Point:
        d = self._far(y, z)
        return self.middle[0] + self.focal * (x - self.eye[0]) / d, self.middle[1] - self.focal * ((y - self.eye[1]) * self.u + (z - self.eye[2]) * self.f) / d

    def spot(self, x: float, z: float, y: float = 0) -> Spot:
        return Spot(*self(x, y, z), self.focal / self._far(0, z))


class Path:
    """The middle of the belt, smooth through the points it is given; read by its length."""

    def __init__(self, way: Sequence[Point]) -> None:
        ends = [tuple(2 * a - b for a, b in zip(way[0], way[1])), *way, tuple(2 * a - b for a, b in zip(way[-1], way[-2]))]
        self.p: list[Point] = []
        for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:]):
            for i in range(60):
                u = i / 60
                self.p.append(tuple(0.5 * (2 * q + (r - p) * u + (2 * p - 5 * q + 4 * r - s) * u * u + (3 * q - p - 3 * r + s) * u**3) for p, q, r, s in zip(a, b, c, d)))  # type: ignore[arg-type]
        self.p.append(tuple(way[-1]))  # type: ignore[arg-type]
        self.s = [0.0]
        for a, b in zip(self.p, self.p[1:]):
            self.s.append(self.s[-1] + math.dist(a, b))
        self.long = self.s[-1]

    def on(self, s: float, v: float = 0) -> Point:
        """``s`` along the belt and ``v`` to its outer side."""
        i = max(0, min(len(self.p) - 2, bisect_right(self.s, s) - 1))
        (x, z), (c, d), n = self.p[i], self.p[i + 1], self.s[i + 1] - self.s[i]
        k, e, f = (s - self.s[i]) / n, (c - x) / n, (d - z) / n
        return x + (c - x) * k + f * v, z + (d - z) * k - e * v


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


def ring(at: Spot, y: float, r: float, *, x: float = 0, z: float = 0) -> list[Point]:
    n = max(20, min(96, int(at.k * r * 0.62)))
    return [at(x + r * cos(2 * pi * i / n), y, z + r * sin(2 * pi * i / n)) for i in range(n)]


# ---------------------------------------------------------------- belt


def belt(paper: Print, eye: Spot | Camera, path: Path, *, ground: str = DEEP) -> None:
    """The band with its rails and the wall under it; it runs off wherever the path ends."""
    end, out = path.long, HALF + RAIL
    n = max(24, min(200, int(end * 6)))
    along = [end * i / n for i in range(n + 1)] if len(path.p) > 130 else [0, end]
    for v in (out, -out):
        edge = [path.on(s, v) for s in along]
        wall = lambda a, b: [eye(x, a, z) for x, z in edge] + [eye(x, b, z) for x, z in edge[::-1]]  # noqa: B023, E731
        cast = [path.on(s, v + (0.32 if v > 0 else -0.02)) for s in along]
        if ground:
            paper.fill([eye(x + 0.22, COUNTER, z - 0.20) for x, z in cast] + [eye(x, COUNTER, z) for x, z in edge[::-1]], ground)
        paper.fill(wall(0.05, COUNTER), "#4C6B5D")
        paper.fill(wall(-0.42, COUNTER), "#37524A")
        paper.fill(wall(0.05, -0.10), "#A9AD9C")
    strip = lambda a, b, y=0.05: [eye(x, y, z) for x, z in (path.on(s, a) for s in along)] + [eye(x, y, z) for x, z in (path.on(s, b) for s in along[::-1])]  # noqa: E731
    paper.fill(strip(-HALF - 0.03, HALF + 0.03), GAP)
    pitch, m = 0.605, HALF + 0.06
    tones: dict[str, list] = {LINK: [], LINK2: []}
    straight = len(along) == 2
    if eye_small := straight and isinstance(eye, Spot) and eye.k < 32:
        pitch = STEP / 2
    for i in range(int(end / pitch) + 2):  # crescents, none lying on the next, so that all of one tone are one shape
        front = [(i * pitch - 0.62 * sqrt(max(0, 1 - (v / 1.36) ** 2)) + 0.3, v) for v in (m * (k / 12 - 1) for k in range(0, 25, 4 if eye_small else 1))]
        shape = [(max(0, min(end, a + 0.07)), v) for a, v in front] + [(max(0, min(end, a + pitch)), v) for a, v in front[::-1]]
        tones[LINK if i % 2 else LINK2].append([eye(x, 0, z) for x, z in (path.on(a, v) for a, v in shape)])
    for tone, shapes in tones.items():
        for shape in shapes:
            paper.fill(shape, tone)
    for v in (-1, 1):
        paper.fill(strip(v * (HALF - 0.03), v * HALF + 0.03 * v, 0), "#6E7567")
    for v in (-1, 1):
        paper.fill(strip(v * HALF, v * out), CREAM)


def lane(paper: Print, x: float, y: float, w: float, k: float, *, ground: str = DEEP) -> Spot:
    """A straight stretch of belt across the page; ``y`` is its middle. Returns the spot its left end lies on."""
    at = Spot(x, y, k)
    path = Path([(0, 0), (w / k, 0)])
    belt(paper, at, path, ground=ground)
    return at


def mark(paper: Print, at: Spot, color: str, *, on: str = LINK) -> None:
    """The ring a taken plate leaves on the belt."""
    paper.fill(ring(at, 0, 0.74), PLATE[color])
    paper.fill(ring(at, 0, 0.655), on)


# ---------------------------------------------------------------- plates


def shade(paper: Print, at: Spot, color: str = GAP, slip: float = 0.20) -> None:
    paper.fill(_hull(ring(at, 0, 0.62) + ring(at, 0, 1.0, x=slip, z=-slip * 0.7)), color)


def _tones(color: str) -> tuple[str, str, str, str]:
    c = PLATE[color]
    return c, mix(c, {"red": "#3A0E14", "yellow": "#6B3A08", "blue": "#0C2E50"}[color], 0.52), mix(c, "#0C2E50" if color == "blue" else "#2A1410", 0.22), mix(c, "#FFFFFF", 0.30)


def plate(paper: Print, at: Spot, color: str, y: float = 0) -> None:
    c, dark, mid, light = _tones(color)
    up = lambda h, r, x=0.0, z=0.0: ring(at, y + h, r, x=x, z=z)  # noqa: E731
    paper.fill(_hull(up(0, 0.56) + up(0.24, 0.99)), dark)
    if at.k > 40:
        paper.fill(_hull(up(0, 0.56) + up(0.05, 0.60)), mix(dark, "#000000", 0.25))
    paper.fill(_hull(up(0.24, 1.0) + up(0.31, 1.0)), mid)
    paper.fill(up(0.31, 1.0), light)
    paper.fill(up(0.30, 0.955), c)
    paper.fill(up(0.29, 0.90), CREAM)
    paper.fill(up(0.285, 0.865), c)
    paper.fill(up(0.20, 0.70), mid)
    paper.fill(_hull(up(0.17, 0.68, 0.02, -0.035)), c)
    if at.k > 26:
        turn = [pi * (0.72 + 0.40 * i / 18) for i in range(19)]
        paper.fill(_ribbon([at(0.79 * cos(a), y + 0.27, 0.79 * sin(a)) for a in turn], lambda u: at.k * 0.045 * sin(pi * min(0.98, max(0.02, u))) ** 0.6), light)


TOPS = {"salmon": ("#FA8350", "#FFD9BE"), "tuna": ("#C9243A", "#E4576A"), "saba": ("#C9D6DC", "#4E7488"), "ebi": ("#FFE9DA", "#F47A45"), "tamago": ("#FFD55C", "#35483F"), "ikura": ("#FF6F2C", "#C93A12"), "maki": ("#FFFDF4", "#C9243A")}


def tiny(paper: Print, at: Spot, color: str, kind: str | None = None) -> None:
    """The same plate and pair, for places so small that grains and rims would only blur."""
    c, dark, _, light = _tones(color)
    round_ = lambda y, r, x=0.0, z=0.0: [at(x + r * cos(pi * i / 9), y, z + r * sin(pi * i / 9)) for i in range(18)]  # noqa: E731
    paper.fill(round_(0, 1.0, 0.16, -0.12), GAP)
    paper.fill(_hull(round_(0, 0.6) + round_(0.26, 1.0)), dark)
    paper.fill(round_(0.30, 1.0), light)
    paper.fill(round_(0.28, 0.88), c)
    if not kind:
        return
    top, line = TOPS[kind]
    c2, s2 = cos(0.42), sin(0.42)
    put = lambda a, b, h: at(a * c2 - b * s2, h, a * s2 + b * c2)  # noqa: E731
    for b in (0.36, -0.36):
        block = lambda a, w, lo, hi: _hull([put(i * a * p, b + j * w * q, h) for h in (lo, hi) for i in (-1, 1) for j in (-1, 1) for p, q in ((1, 0.55), (0.82, 1))])  # noqa: B023, E731
        paper.fill(block(0.66, 0.30, 0.2, 0.55), RICE)
        paper.fill(block(0.80, 0.34, 0.62, 0.70), mix(top, "#5A1408", 0.30))
        paper.fill(block(0.80, 0.34, 0.70, 0.76), top)
        for a in (-0.42, 0, 0.42):
            paper.fill([put(a - 0.10, b - 0.33, 0.76), put(a - 0.02, b - 0.33, 0.76), put(a + 0.12, b + 0.33, 0.76), put(a + 0.04, b + 0.33, 0.76)], line)


def stack(paper: Print, at: Spot, colors: Sequence[str], *, nest: float = NEST, ground: str = DEEP) -> None:
    """Empty plates on each other, the first at the bottom."""
    n = len(colors)
    if ground:
        paper.fill(_hull(ring(at, 0, 0.62) + ring(at, 0, 1.0, x=0.24 + 0.13 * min(n, 6), z=-0.16 - 0.05 * min(n, 6))), ground)
    if n > 1:
        dark = _tones(colors[0])[1]
        paper.fill(_hull(ring(at, 0, 0.56) + ring(at, 0.2, 0.96) + ring(at, nest * (n - 1) + 0.24, 0.96)), mix(dark, "#000000", 0.16))
    turn = [math.pi * (1 + i / 40) for i in range(41)]
    front = lambda h, r: [at(r * cos(t), h, r * sin(t)) for t in turn]  # noqa: E731
    band = lambda h0, r0, h1, r1: front(h0, r0) + front(h1, r1)[::-1]  # noqa: E731
    rows = list(enumerate(colors[:-1]))
    for color in dict.fromkeys(colors[:-1]):  # only the front of a covered rim shows, and no two of them touch
        c, _, mid, light = _tones(color)
        mine = [nest * i for i, q in rows if q == color]
        for shape, tone in ((lambda h: band(h + 0.24, 1.0, h + 0.31, 1.0), mid), (lambda h: band(h + 0.31, 1.0, h + 0.30, 0.955), light), (lambda h: band(h + 0.30, 0.955, h + 0.24, 0.80), c), (lambda h: band(h + 0.29, 0.90, h + 0.285, 0.865), CREAM)):
            for h in mine:
                paper.fill(shape(h), tone)
    if n > 1:
        paper.fill(_hull(ring(at, nest * (n - 1), 0.56) + ring(at, nest * (n - 1) + 0.2, 0.93)), mix(_tones(colors[-1])[1], "#000000", 0.25))
    if n:
        plate(paper, at, colors[-1], nest * (n - 1))


# ---------------------------------------------------------------- food


class Seat:
    """Where one piece lies: a runs along it, b across, h up. ``px`` is how big it comes out."""

    def __init__(self, at: Spot, x: float, y: float, z: float, turn: float, k: float = 1.0, plain: bool = False) -> None:
        self.plain = plain  # fewer grains, in one tone
        self.o, self.x, self.y, self.z, self.turn, self.c, self.s, self.k = at, x, y, z, turn, cos(turn), sin(turn), k
        self.px = at.k * k

    def __call__(self, a: float, b: float, h: float) -> Point:
        a, b, h = a * self.k, b * self.k, h * self.k
        return self.o(self.x + a * self.c - b * self.s, self.y + h, self.z + a * self.s + b * self.c)

    def slide(self, a: float, b: float) -> Seat:
        return Seat(self.o, self.x + self.k * (a * self.c - b * self.s), self.y, self.z + self.k * (a * self.s + b * self.c), self.turn, self.k, self.plain)


sg = lambda v, e: (abs(v)**e) * (1 if v >= 0 else -1)


def grain(at, a, b, h, turn, k=1.0):
    q = []
    for i in range(8):
        u = 2*pi*i/8; m, n = .056*k*cos(u), .030*k*sin(u)
        x, y = at(a, b, h); s = at.px
        q.append((x + s*(m*cos(turn) - n*sin(turn)), y + s*.8*(m*sin(turn) + n*cos(turn))))
    return q


def _rice(p, at, A=.62, B=.295, H=.46, seed=1):
    F = lambda q, c: p.fill(q, c)
    wide = lambda w: 1 - .07*(1 - min(1, w/.18))**2 - .30*max(0, (w - .6)/.4)**2
    side = lambda v, w, k=1.0: (A*k*wide(w)*sg(cos(v), .72), B*k*wide(w)*sg(sin(v), .72), H*w)
    skin = lambda k, lo, hi: _hull([at(*side(2*pi*i/32, lo + (hi - lo)*j/6, k)) for j in range(7) for i in range(32)])
    R = Random(seed)
    F(skin(1.0, 0, 1), RICE2)
    for i in range(34 if at.px > 72 and not at.plain else 0):
        v = 2*pi*(i + R.random()*.5)/34; F(grain(at, *side(v, (.10, .42, .24, .60)[i % 4], .985), R.uniform(-.9, .9), 1.1), RICE2)
    F(skin(.985, .17, 1), RICE)
    if at.px > 240:
        for i in range(150):
            v, w = 2*pi*i*.618, .10 + .62*R.random(); a, b, h = side(v, w, .99)
            if a*at.s + b*at.c < -.03: F(grain(at, a, b, h, R.uniform(-1.1, 1.1), .80), "#EFE8D4" if i % 3 else RICE2)
        return
    for i in range(42 if at.px > 72 else 26 if at.px > 34 else 0):
        v = 2*pi*i/(42 if at.px > 72 else 26); w = (.14, .52, .32, .70)[i % 4]; a, b, h = side(v, w, .99)
        if a*at.s + b*at.c < -.03: F(grain(at, a, b, h, R.uniform(-.8, .8), .92), "#E9E2CF" if w > .2 or at.plain else RICE)


class Slab:
    """The slice on top of the rice: it hangs at both ends and bends a little across."""
    def __init__(self, at, A, B, H, thick, drop=.20, side=.09, taper=lambda u: 1.0, lift=.0):
        self.at, self.A, self.B, self.H, self.thick, self.drop, self.side, self.taper, self.lift = at, A, B, H, thick, drop, side, taper, lift

    def __call__(self, u, v, down=0.0):
        return self.at(self.A*u*(1 - .05*abs(u)**4), self.B*self.taper(u)*v, self.H + self.lift*u - self.drop*abs(u)**2.6 - self.side*abs(v)**2.4 - down)

    def edge(self, k=1.0, n=34, e=.46):
        n = 88 if self.at.px > 240 else n
        return [(k*sg(cos(2*pi*i/n), e), k*sg(sin(2*pi*i/n), e)) for i in range(n)]

    def face(self, k=1.0, down=0.0):
        if self.taper(1) == self.taper(-1): return _hull([self(u*q, v*q, down) for q in (k, k*.8, k*.5) for u, v in self.edge()])
        return [self(u, v, down) for u, v in self.edge(k, 44)]

    def lay(self, p, top, side, lite=None):
        F = lambda q, c: p.fill(q, c)
        F(_hull(self.face(.99, self.thick + .03) + self.face(.9, .05)), "#CDBFA4")
        F(_hull(self.face(1.0, self.thick) + self.face()), side)
        F(self.face(), top)
        if lite: F(self.band([(-.72 + 1.0*i/12, .60) for i in range(13)], .05), lite)

    def band(self, uv, wide):
        k = self.at.px * wide
        return _ribbon([self(u, v) for u, v in uv], lambda s: k * (.35 + .65*sin(pi*s)))

    def patch(self, a, b, lean=0.0, n=10, r=1.0):
        V = [r*(2*i/n - 1) for i in range(n+1)]
        return [self(a + lean*(1-v*v), v) for v in V] + [self(b + lean*(1-v*v), v) for v in V[::-1]]




def _salmon(p, at, seed=3):
    _rice(p, at, seed=seed); s = Slab(at, .76, .33, .62, .085)
    s.lay(p, "#FA8350", "#D45A2B")
    for i in range(8):
        u = -1.02 + .27*i; q = [(u + .20*v + .17*(1 - v*v), v) for v in (k/7 - 1 for k in range(15))]
        q = [w for w in q if abs(w[0]) < .955 and abs(w[1]) < .97]
        if len(q) > 3: p.fill(s.band(q, .034), "#FFD9BE")
    p.fill(s.band([(-.55 + .5*i/10, .70) for i in range(11)], .05), "#FFB48C")


def _tuna(p, at, seed=5):
    _rice(p, at, seed=seed); s = Slab(at, .75, .33, .62, .09)
    s.lay(p, "#C9243A", "#8E1329")
    for i in range(6):
        u = -.85 + .30*i; q = [(u + .34*v, v) for v in (k/6 - 1 for k in range(13))]
        p.fill(s.band([w for w in q if abs(w[0]) < .94 and abs(w[1]) < .93], .022), "#E4576A")
    p.fill(s.band([(-.60 + .55*i/10, .66) for i in range(11)], .055), "#EF8290")


def _saba(p, at, seed=7):
    _rice(p, at, seed=seed); s = Slab(at, .76, .33, .62, .085)
    s.lay(p, "#C9D6DC", "#B5626A")
    p.fill(s.band([(-.94 + 1.88*i/14, .52) for i in range(15)], .20), "#4E7488")
    for i in range(9):
        u = -.80 + .20*i; p.fill(s.band([(u + .06*sin(k), .10 + .74*k/6) for k in range(7)], .042), "#24435A")
    p.fill(s.band([(-.9 + 1.8*i/14, -.22) for i in range(15)], .035), "#F2F7F8")


def _ebi(p, at, seed=9):
    _rice(p, at, seed=seed); s = Slab(at, .72, .33, .62, .08, taper=lambda u: 1 - .16*(u+1)**1.4*.75, lift=.02)
    for k in (1, -1):
        leaf = [at(a, k*b, h) for a, b, h in ((.60, .10, .42), (.80, .19, .47), (1.0, .33, .56), (1.10, .30, .58), (1.10, .14, .55), (1.0, .03, .51), (.80, -.01, .46), (.60, -.06, .42))]
        p.fill(leaf, "#D9441B" if k < 0 else "#B93312")
        p.fill(_ribbon([at(.72, k*.08, .45), at(.90, k*.14, .515), at(1.07, k*.22, .57)], at.px*.03), "#FF8A55")
    s.lay(p, "#FFE9DA", "#E8A588")
    for i in range(6):
        u = -.88 + .32*i; p.fill(s.patch(u, u + .15 - .008*i, .05, r=.985), "#F47A45")
    p.fill(s.band([(-.93 + 1.8*i/14, 0) for i in range(15)], .028), "#C9502A")


def _tamago(p, at, seed=11):
    _rice(p, at, seed=seed); s = Slab(at, .72, .32, .68, .20, .05, .02)
    s.lay(p, "#FFD55C", "#E39F2A")
    for d in (.07, .13): p.fill(s.band([(-.97 + 1.94*i/12, -1) for i in range(13)], .0), "#C98517")
    low = [(.17*k, v) for k, v in ((-1, -1.02), (1, -1.02))]
    q = [s(-.16, v) for v in (k/6 - 1 for k in range(13))] + [s(.16, v) for v in (1 - k/6 for k in range(13))]
    wall = [s(-.16, -1.0), s(.16, -1.0), at(.115, -.30, .03), at(-.115, -.30, .03)]
    p.fill(wall, NORI); p.fill(q, NORI2)


def _ikura(p, at, seed=13):
    A, B, H = .50, .30, .50; R = Random(seed)
    loop = lambda k, h, n=32: [at(A*k*sg(cos(2*pi*i/n), .72), B*k*sg(sin(2*pi*i/n), .72), h) for i in range(n)]
    p.fill(_hull(loop(1, 0) + loop(1, H)), NORI)
    seam = [at(-.18, -B*.99, .02), at(-.14, -B*.99, .02), at(-.14, -B*.99, H), at(-.18, -B*.99, H)]
    p.fill(seam, "#4A6055"); p.fill(loop(1, H), "#4A6055"); p.fill(loop(.90, H), RICE2)
    eggs = [(a, b) for b in (.17, .07, -.03, -.13, -.23) for a in (-.36, -.24, -.12, 0, .12, .24, .36) if (a/.42)**4 + ((b + .03)/.24)**4 < 1.12]
    k = at.px * .078
    for row in dict.fromkeys(b for _, b in eggs):  # row by row, so that a row is three shapes
        spots = [at(a + (.05 if round(b*100) % 2 else 0) + R.uniform(-.008, .008), b, H + .04 + .11*(1 - (a/.45)**2 - (b/.27)**2)) for a, b in eggs if b == row]
        for r, u, w, color in ((1, 0, 0, "#C93A12"), (.76, -.04, -.08, "#FF6F2C"), (.26, -.30, -.36, "#FFE2C4")):
            for x, y in spots:
                p.fill([(x + k*(u + r*cos(2*pi*j/10)), y + k*(w + r*sin(2*pi*j/10))) for j in range(10)], color)


def _roll(p, at, core="#C9243A"):
    r, H = .275, .40
    loop = lambda k, h, n=30: [at(r*k*cos(2*pi*i/n), r*k*sin(2*pi*i/n), h) for i in range(n)]
    p.fill(_hull(loop(1, 0) + loop(1, H)), NORI); p.fill(loop(1, H), NORI2); p.fill(loop(.88, H), RICE)
    R = Random(int(at.px + at.x * 10))
    for i in range(9):
        v = 2*pi*i/9 + .2; p.fill(grain(at, r*.66*cos(v), r*.66*sin(v), H, R.uniform(0, pi), .8), RICE2)
    p.fill(loop(.42, H, 18), core); p.fill([at(-.09, .05, H), at(.05, .08, H), at(.03, .045, H), at(-.07, .015, H)], mix(core, "#FFFFFF", .4))


KINDS = {"salmon": _salmon, "tuna": _tuna, "saba": _saba, "ebi": _ebi, "tamago": _tamago, "ikura": _ikura, "maki": _roll}


def piece(paper: Print, kind: str, at: Spot, *, y: float = 0, turn: float = 0.42, k: float = 1.08, x: float = 0, z: float = 0) -> None:
    """One piece by itself."""
    KINDS[kind](paper, Seat(at, x, y, z, turn, k))


def food(paper: Print, kind: str, at: Spot, color: str, *, turn: float = 0.42, plain: bool = False) -> None:
    """What lies on a plate of ``color``: a pair, or three rolls."""
    if kind not in KINDS:
        raise SushiError(f"没有这种寿司；可以用 {'、'.join(KINDS)}")
    base = Seat(at, 0, 0.17, 0, turn, 1.08, plain)
    if kind == "maki":
        for a, b in ((-0.02, 0.36), (-0.36, -0.18), (0.30, -0.24)):
            _roll(paper, base.slide(a, b))
        return
    dark = mix(PLATE[color], "#20100C", 0.38)
    for q in sorted((base.slide(0, b) for b in (0.33, -0.33)), key=lambda q: -q.z):
        cast = _hull([q(0.06 + 0.72 * sg(cos(j * pi / 16), 0.6), 0.33 * sg(sin(j * pi / 16), 0.6) - 0.06, 0) for j in range(32)])
        paper.fill(overlap(cast, ring(at, 0.29, 0.90)), dark)
        KINDS[kind](paper, q)


def dish(paper: Print, at: Spot, color: str, kind: str | None = None, *, ground: str = GAP, plain: bool = False) -> None:
    """A plate with its shadow and what is on it."""
    shade(paper, at, ground)
    plate(paper, at, color)
    if kind:
        food(paper, kind, at, color, plain=plain)


def roe(paper: Print, at: Spot, count: int, *, first: int = 0, pale: str = "#FFD9A8") -> int:
    """A big gunkan with exactly ``count`` eggs that can all be seen; the ``first`` ones are paler."""
    if not 1 <= count <= 80 or not 0 <= first <= count:
        raise SushiError("鱼籽 1–80 粒，颜色浅的不能比总数多")
    a, b, h = 1.0, 0.80, 0.62
    loop = lambda k, y, n=64: [at(a * k * sg(cos(2 * pi * i / n), 0.72), y, b * k * sg(sin(2 * pi * i / n), 0.72)) for i in range(n)]  # noqa: E731
    paper.fill(_hull(loop(1, 0) + loop(1, h)), NORI)
    paper.fill([at(-0.34, 0.02, -b * 0.995), at(-0.30, 0.02, -b * 0.995), at(-0.30, h, -b * 0.995), at(-0.34, h, -b * 0.995)], "#4A6055")
    paper.fill(loop(1, h), "#4A6055")
    paper.fill(loop(0.93, h), RICE2)
    rows = max(1, round(sqrt(count * 0.72)))
    shares = [1 - 0.30 * abs((i + 0.5) / rows * 2 - 1) ** 3 for i in range(rows)]
    counts = [int(count * s / sum(shares)) for s in shares]
    for i in sorted(range(rows), key=lambda i: abs(i - (rows - 1) / 2))[: count - sum(counts)]:
        counts[i] += 1
    while sum(counts) < count:
        counts[rows // 2] += 1
    wide = max(n / s for n, s in zip(counts, shares))
    r, q, seen = min(0.86 * a / wide, 0.86 * b / rows * 1.0), Random(6), 0
    for i, n in enumerate(counts):
        z = b * 0.80 * (1 - 2 * (i + 0.5) / rows)
        for j in range(n):
            x = a * 0.86 * shares[i] * (2 * (j + 0.5) / n - 1)
            u, v = at(x + q.uniform(-0.05, 0.05) * r, h + 0.03 + 0.10 * (1 - (x / a) ** 2 - (z / b) ** 2), z)
            size = r * at.k
            ball = lambda s, du=0.0, dv=0.0: [(u + size * (du + s * cos(2 * pi * t / 20)), v + size * (dv + s * sin(2 * pi * t / 20))) for t in range(20)]  # noqa: B023, E731
            body = pale if seen < first else "#FF6F2C"
            paper.fill(ball(1), mix(body, "#7A1C08", 0.45))
            paper.fill(ball(0.88, -0.06, -0.08), body)
            paper.fill(ball(0.24, -0.34, -0.38), "#FFF1DC")
            seen += 1
    return seen


# ---------------------------------------------------------------- on the counter


def tea(paper: Print, at: Spot, *, ground: str = DEEP) -> None:
    """A tall cup of green tea."""
    paper.fill(_hull(ring(at, 0, 0.52) + ring(at, 0, 0.60, x=0.75, z=-0.35)), ground)
    side = lambda lo, hi: _hull(ring(at, lo, 0.50 + 0.10 * lo / 1.35) + ring(at, hi, 0.50 + 0.10 * hi / 1.35))  # noqa: E731
    paper.fill(side(0, 1.35), "#E3DAC0")
    paper.fill([p for p in overlap(side(0, 1.35), [at(0.18, 1.7, -1), at(0.9, 1.7, -1), at(0.9, -0.6, -1), at(0.18, -0.6, -1)])], "#C9BE9F")
    paper.fill(side(0.25, 0.52), "#2F6E8F")
    paper.fill(side(0, 0.08), "#2F6E8F")
    paper.fill(ring(at, 1.35, 0.60), "#F6EEDC")
    paper.fill(ring(at, 1.33, 0.535), "#B9AD8B")
    paper.fill(ring(at, 1.22, 0.50, z=-0.03), "#8FAE4B")
    for dx in (-0.16, 0.14):
        x, y = at(dx, 1.5, 0)
        paper.fill(_ribbon([(x + at.k * 0.07 * sin(i / 3.2 + dx * 9), y - at.k * i / 22) for i in range(23)], lambda u: at.k * 0.055 * sin(pi * min(0.97, max(0.03, u)))), mix(ground, "#FFFFFF", 0.24))


def chopsticks(paper: Print, a: Point, b: Point, width: float = 15, *, gap: float = 30, ground: str = DEEP, wood: str = "#C98B4E") -> None:
    """A pair lying side by side, thick at ``a`` and thin at ``b``."""
    d = math.dist(a, b)
    nx, ny = -(b[1] - a[1]) / d, (b[0] - a[0]) / d
    line = lambda k, dx=0.0, dy=0.0, t=1.0: [(a[0] + nx * k + dx, a[1] + ny * k + dy), (a[0] + (b[0] - a[0]) * t + nx * k * (1 - 0.55 * t) + dx, a[1] + (b[1] - a[1]) * t + ny * k * (1 - 0.55 * t) + dy)]  # noqa: E731
    thin = lambda u: width * (1 - 0.62 * u)  # noqa: E731
    for k in (0, gap):
        paper.fill(_ribbon(line(k, 7, 12), thin), ground)
    for k in (0, gap):
        paper.fill(_ribbon(line(k), thin), mix(wood, "#3A1608", 0.30))
        paper.fill(_ribbon(line(k - width * 0.14), lambda u: thin(u) * 0.62), wood)
        paper.fill(_ribbon(line(k - width * 0.26), lambda u: thin(u) * 0.20), mix(wood, "#FFFFFF", 0.35))
        paper.fill(_ribbon(line(k, t=0.13), thin), "#D93A26")


def cloche(paper: Print, at: Spot, y: float = 0.29) -> None:
    """A steel cover: nobody can see what is under it."""
    dome = lambda k, dx=0.0: _hull([q for i in range(13) for q in ring(at, y + 0.95 * k * sin(pi / 2 * i / 12), max(0.02, 0.84 * k * cos(pi / 2 * i / 12)), x=dx)])  # noqa: E731
    paper.fill(_hull(ring(at, y, 0.90) + ring(at, y + 0.05, 0.90)), "#7F8C93")
    paper.fill(dome(1), "#A9B6BC")
    paper.fill(overlap(dome(0.94, -0.03), [at(-1, 2, 0), at(0.28, 2, 0), at(0.28, -1, 0), at(-1, -1, 0)]), "#D3DCDF")
    paper.fill(_ribbon([at(-0.56 * cos(t) - 0.02, y + 0.12 + 0.72 * sin(t), -0.3) for t in (0.25 + 0.95 * i / 14 for i in range(15))], lambda u: at.k * 0.09 * sin(pi * min(0.97, max(0.03, u)))), "#FFFFFF")
    paper.fill(_hull(ring(at, y + 0.95, 0.07) + ring(at, y + 1.05, 0.12)), "#7F8C93")
    paper.fill(ring(at, y + 1.08, 0.13), "#C4CFD3")


def tag(paper: Print, x: float, y: float, w: float, h: float, *, color: str = CREAM, stick: float = 0) -> None:
    """A card with its middle at (x, y); ``stick`` is the pin that holds it up."""
    if stick:
        paper.rect(x - 3, y, 6, h / 2 + stick, "#8A5A2E")
    paper.rect(x - w / 2 + 5, y - h / 2 + 7, w, h, DEEP)
    paper.rect(x - w / 2, y - h / 2, w, h, color)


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


def seats(paper: Print, count: int, full: int, box: Box, *, color: str = "blue", kind: str = "salmon", ground: str = DEEP) -> list[Spot]:
    """``count`` places on one or more belts, plates on the first ``full`` of them and a ring on every other."""
    x, y, w, h = box
    if not 1 <= count <= 100 or not 0 <= full <= count:
        raise SushiError("一共 1–100 个位子，有碟的不能比位子多")
    fits = lambda rows: min(w / (math.ceil(count / rows) * STEP + 0.7), h / rows / 3.05, 110)  # noqa: E731
    rows = max(range(1, min(count, 12) + 1), key=fits)
    k, each = fits(rows), math.ceil(count / rows)
    if k < 13:
        raise SushiError("地方太小，碟子看不清；把 box 放大，或者少放几个")
    high = 3.05 * k
    top, spots, plates, rings = y + (h - high * rows) / 2, [], [], []
    long = each * STEP * k + 0.5 * k
    left = x + (w - long) / 2
    bands = []
    for row in range(rows):
        if row * each >= count:
            break
        band = Print()
        lane(band, left, top + high * (row + 0.5) + 0.05 * k, min(each, count - row * each) * STEP * k + 0.5 * k, k, ground=ground)
        bands.append(band)
    side_by_side(paper, bands)
    for i in range(count):
        row, n = divmod(i, each)
        at = Spot(left + (0.25 + STEP * (n + 0.5)) * k, top + high * (row + 0.5) + 0.05 * k, k)
        spots.append(at)
        page = Print()
        if i < full:
            tiny(page, at, color, kind) if k < 32 else dish(page, at, color, kind, plain=True)
            plates.append(page)
        else:
            mark(page, at, "red")
            rings.append(page)
    side_by_side(paper, rings)
    side_by_side(paper, plates)
    return spots


def bars(paper: Print, values: Sequence[float], box: Box, *, focus: int | None = None, each: float | None = None, ground: str = DEEP) -> list[Point]:
    """Stacks of plates, each as high as its number; one plate is one as long as all numbers are whole and at most twelve.
    Returns the middle of each stack and the height its number stands at."""
    x, y, w, h = box
    if not 2 <= len(values) <= 7 or min(values) < 0 or max(values) <= 0:
        raise SushiError("要 2–7 个不小于 0 的数，至少一个大于 0")
    most = max(values)
    if each is None:
        whole = most <= 12 and all(float(v).is_integer() for v in values)
        ten = 10 ** math.floor(math.log10(most / 12))
        each = 1 if whole else next(ten * m for m in (1, 2, 5, 10, 20) if most / (ten * m) <= 12)
    if most / each > 24:
        raise SushiError("碟子叠得太高；让一只碟代表更多（each 调大）")
    step, tall = w / len(values), 0.31 * most / each
    k = min(step * 0.40, h / (tall * cos(TILT) + 2 * sin(TILT) + 0.12), 150)
    if k < 24:
        raise SushiError("碟子太小，看不清；少放几摞，或者把 box 放大")
    out, sheets = [], []
    for i, v in enumerate(values, 1):
        at, page, color = Spot(x + step * (i - 0.5), y + h - 0.52 * k, k), Print(), "red" if i == focus or focus is None else "blue"
        n, high = max(1, round(v / each)) if v else 0, max(0.31, 0.31 * v / each)
        if n:
            stack(page, at, [color] * n, nest=(high - 0.31) / (n - 1) if n > 1 else NEST, ground=ground)
        else:
            mark(page, at, color, on=BG)
            high = 0
        sheets.append(page)
        out.append((at.x, at.y - (high * cos(TILT) + sin(TILT)) * k))
    side_by_side(paper, sheets)
    return out


def steps(paper: Print, count: int, box: Box, *, focus: int | None = None, kind: str = "salmon", ground: str = DEEP) -> list[Point]:
    """One place on the belt for each step: plates as far as it has got, the one that matters is red, the rest are rings."""
    x, y, w, h = box
    if not 2 <= count <= 6:
        raise SushiError("要 2–6 步")
    if focus is not None and not 1 <= focus <= count:
        raise SushiError("focus 是第几步，从 1 数起")
    k = min(w / count / 2.5, h / 3.1, 100)
    if k < 30:
        raise SushiError("地方太小，碟子放不下；把 box 放大")
    cell, at, middle = w / count, focus or count, y + h - 1.55 * k
    lane(paper, x, middle, w, k, ground=ground)
    done, rings, spots = [], [], []
    for i in range(1, count + 1):
        spot, page = Spot(x + cell * (i - 0.5), middle, k), Print()
        spots.append((spot.x, spot.y))
        if i > at:
            mark(page, spot, "blue")
            rings.append(page)
        else:
            dish(page, spot, "red" if i == at else "blue", kind, plain=True)
            done.append(page)
    side_by_side(paper, rings)
    side_by_side(paper, done)
    return spots
