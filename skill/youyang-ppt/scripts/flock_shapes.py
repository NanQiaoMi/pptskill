"""A flock in a wide sky: one bird is one, so the size of the flock is the number.

``stream`` lets hundreds of birds fly along a ribbon that folds over itself; ``gather`` gives every bird the same room,
so a flock covers as much sky as its number; ``skein`` lines geese up behind a leader; ``perch`` sets swallows on wires
and ``raft`` lets geese drift on water. Every function returns exactly as many outlines as asked, one closed outline per
bird and none touching another, so that a page can be counted back from its SVG. Everything is flat.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from functools import cache

from cyanotype_shapes import Print, _leaf, _ribbon, curve

Point = tuple[float, float]
Box = tuple[float, float, float, float]
Outline = list[Point]
PI, cos, sin = math.pi, math.cos, math.sin

INK, PLUM, FAR, RED = "#222538", "#5B4152", "#9C6C6E", "#A81E12"
CORAL, PEACH, PALE, MIST, HAZE, SAND = "#EB9F7C", "#F4BF95", "#FAE0BA", "#CBDADC", "#E3E3D6", "#F6D3AE"
WATER, RIPPLE, GLOW = "#D3DAD3", "#A9BAB8", "#FFF3D9"
NIGHT, DUSK, EMBER = "#262B45", "#343B5C", "#FFB39A"
FULL: Box = (0, 0, 1280, 720)
CELL = 1 / 3  # px: how finely the sky remembers where birds already are


class FlockError(ValueError):
    """The birds cannot be drawn like this; the message says what to change."""


# ---------------------------------------------------------------- silhouettes, in thousandths
# "starling" and "goose" fly to the right, wing root to wing tip is 1000, 14 moments of the wing beat each (a small
# solid bird seen from below, traced once). "perched" stands on y = 0, "afloat" lies on the water at y = 0.

_OUTLINES = {
    "starling": (
        "512,27 512,54 462,62 450,77 404,100 273,112 165,138 50,138 -58,123 -258,65 -358,27 -385,-12 -635,-15 -635,-42 -623,-46 -615,-81 -381,-50 -346,-85 -215,-108 -235,-231 -281,-354 -362,-500 -442,-612 -442,-638 -412,-638 -342,-596 -277,-565 -127,-462 -100,-462 -115,-662 -192,-954 -192,-988 -165,-988 92,-735 254,-531 331,-400 338,-365 331,-288 300,-196 254,-115 254,-85 304,-62 408,-38 442,-19 465,12",
        "496,96 496,123 442,127 388,154 115,158 19,142 -65,112 -108,112 -285,142 -562,162 -562,135 -465,96 -350,27 -331,12 -331,-15 -346,-19 -365,-42 -392,-50 -638,-73 -638,-100 -604,-135 -588,-196 -558,-196 -377,-127 -165,-135 -138,-138 -100,-300 -50,-412 -4,-554 19,-669 27,-888 31,-904 62,-904 162,-781 277,-604 350,-458 377,-369 369,-277 323,-173 258,-77 258,-50 304,-19 400,15 450,58 465,85",
        "519,65 519,92 458,104 408,131 223,142 227,273 212,331 173,388 81,481 -104,631 -346,781 -396,808 -423,808 -423,781 -358,654 -288,488 -238,269 -235,181 -212,96 -212,65 -385,-8 -662,-4 -658,-42 -631,-92 -631,-123 -631,-192 -604,-192 -373,-112 -158,-127 -142,-288 -100,-423 -69,-604 -69,-781 -85,-919 -81,-931 -54,-931 77,-796 192,-650 281,-515 331,-415 346,-354 342,-300 304,-181 258,-96 258,-69 308,-38 423,-4 473,46",
        "488,-112 488,-85 458,-73 415,-19 354,12 308,23 185,92 119,112 -54,135 -285,127 -381,112 -546,169 -577,169 -596,119 -631,96 -631,69 -369,42 -346,12 -208,-54 -208,-85 -269,-204 -296,-308 -342,-377 -385,-446 -477,-562 -665,-750 -665,-777 -635,-777 -415,-696 -265,-627 -27,-504 96,-423 131,-385 158,-327 177,-235 181,-154 250,-142 373,-146 408,-138 442,-115",
        "500,50 500,81 454,85 396,119 285,123 185,142 177,192 154,238 15,354 -269,527 -565,669 -592,669 -592,642 -431,446 -346,308 -285,188 -269,127 -242,81 -242,54 -350,12 -377,-23 -635,-38 -635,-65 -612,-77 -600,-119 -558,-119 -396,-81 -362,-81 -323,-104 -138,-127 92,-123 165,-108 238,-77 377,-62 377,-23 431,0 469,42",
        "473,-177 473,-150 438,-127 423,-92 369,-46 331,-31 331,-4 385,31 419,69 423,135 415,177 369,327 300,496 219,654 158,746 131,746 123,731 100,485 31,246 12,215 -62,150 -346,165 -519,258 -535,258 -554,254 -577,200 -619,169 -619,142 -358,85 -331,50 -223,-19 -223,-50 -285,-123 -331,-215 -350,-235 -450,-254 -619,-262 -619,-288 -131,-358 58,-369 104,-331 150,-223 158,-177 238,-177 304,-192 396,-192 419,-177",
        "458,200 458,227 400,223 377,235 304,231 223,204 135,200 92,296 46,350 12,369 -96,388 -604,427 -881,423 -881,396 -769,365 -596,300 -373,185 -335,142 -281,54 -235,12 -235,-15 -331,-100 -415,-131 -612,-177 -612,-204 -558,-262 -527,-350 -496,-350 -473,-335 -358,-242 -281,-196 -162,-173 -112,-173 -73,-281 31,-469 27,-735 -19,-1000 -19,-1027 8,-1027 215,-712 400,-346 415,-300 408,-227 335,-108 258,-23 258,8 296,46 369,92 412,135 438,192",
        "515,-38 515,-12 469,0 442,31 408,50 292,73 188,115 81,131 -100,123 -312,85 -365,69 -388,35 -623,58 -635,4 -388,4 -385,-15 -358,-38 -188,-88 -215,-242 -219,-412 -273,-562 -377,-762 -477,-915 -477,-942 -446,-942 -292,-850 -88,-708 46,-600 192,-465 231,-404 288,-358 319,-312 319,-265 308,-219 265,-138 265,-112 412,-88 450,-69 465,-50",
        "519,-65 519,-38 473,-23 427,23 277,69 277,96 315,169 338,238 338,288 323,331 119,569 -108,781 -254,896 -292,904 -292,873 -204,688 -162,577 -131,458 -108,373 -108,342 -142,223 -158,119 -350,92 -358,85 -396,85 -531,127 -562,127 -562,115 -631,119 -631,62 -654,31 -654,4 -381,4 -362,-19 -250,-58 -242,-69 -15,-131 88,-142 196,-138 285,-115 392,-112 431,-100 469,-73",
        "527,-15 527,15 477,27 435,62 246,104 246,138 285,281 285,346 269,412 242,465 146,608 -58,835 -204,962 -235,962 -231,900 -185,700 -173,588 -173,385 -188,227 -181,100 -327,62 -392,58 -658,104 -646,35 -650,-38 -658,-104 -392,-58 -327,-62 -181,-100 -188,-254 -173,-419 -173,-627 -185,-742 -235,-969 -235,-1012 -208,-1012 -85,-908 81,-727 204,-565 269,-446 285,-377 285,-308 262,-196 238,-135 238,-108 296,-88 404,-73 442,-58 492,-19",
        "519,-54 515,-23 481,-15 446,19 412,38 296,65 227,100 131,123 -127,123 -350,85 -385,58 -635,92 -635,46 -646,35 -646,8 -392,8 -369,-23 -346,-35 -192,-85 -204,-188 -212,-188 -219,-381 -231,-427 -331,-615 -477,-800 -477,-831 -450,-831 -365,-796 -81,-646 112,-527 200,-458 231,-419 242,-381 235,-200 300,-196 308,-188 296,-112 400,-104 450,-85 473,-62",
        "500,-154 500,-127 465,-108 435,-62 385,-27 300,8 300,38 358,108 381,150 377,208 338,262 208,408 -15,631 -242,827 -269,827 -269,800 -227,738 -112,512 -50,342 -50,292 -108,192 -123,146 -346,150 -569,258 -600,254 -604,208 -612,169 -650,112 -650,81 -442,65 -354,46 -335,27 -212,-38 -204,-73 -246,-169 -281,-323 -304,-365 -415,-423 -562,-481 -762,-542 -762,-569 -573,-565 -296,-542 119,-485 150,-458 177,-385 192,-277 192,-169 277,-165 396,-177 446,-154",
        "523,-54 523,-27 477,-12 431,31 315,62 315,104 304,112 -81,142 -223,142 -223,104 -400,81 -608,131 -642,131 -638,46 -658,4 -658,-31 -488,-15 -373,-15 -358,-31 -188,-85 -212,-246 -212,-412 -223,-450 -250,-565 -304,-704 -423,-927 -423,-958 -388,-954 -231,-858 -188,-819 -50,-727 115,-585 219,-477 246,-427 254,-362 246,-238 227,-165 227,-127 288,-112 419,-100 477,-62",
        "473,192 473,219 408,219 400,227 327,227 235,200 162,196 112,358 50,419 -131,462 -358,500 -700,535 -838,538 -835,508 -546,373 -350,246 -323,208 -262,69 -227,27 -227,-4 -258,-19 -354,-104 -573,-169 -623,-181 -623,-208 -577,-254 -554,-327 -519,-331 -412,-250 -315,-192 -108,-165 -50,-273 15,-350 0,-485 -19,-550 -42,-592 -46,-623 -77,-681 -77,-712 -50,-712 196,-465 377,-254 415,-196 419,-150 408,-127 331,-46 281,-12 281,19 400,104 431,138 442,173",
    ),
    "goose": (
        "835,50 835,77 731,108 681,108 531,77 377,77 208,115 42,127 -69,115 -185,85 -323,31 -369,-8 -477,-8 -477,-38 -446,-58 -350,-54 -335,-73 -212,-100 -212,-127 -231,-173 -231,-231 -277,-373 -362,-519 -396,-608 -415,-635 -415,-662 -385,-662 -231,-554 -181,-523 -127,-473 -100,-473 -104,-650 -138,-823 -154,-965 -154,-996 -115,-996 65,-788 292,-404 300,-312 215,-119 212,-81 281,-62 335,-31 377,-19 519,4 715,0",
        "812,165 812,192 804,196 669,208 523,154 408,135 292,131 212,142 96,142 54,138 -50,108 -88,108 -312,162 -535,185 -535,158 -462,104 -358,50 -319,12 -319,-19 -335,-31 -469,-46 -462,-104 -423,-142 -388,-142 -323,-119 -142,-131 -104,-292 -35,-442 15,-581 38,-746 73,-892 115,-892 173,-812 250,-665 346,-373 346,-323 327,-265 215,-81 215,-54 365,31 523,81 700,100",
        "850,119 850,146 750,165 696,165 562,123 465,112 350,108 181,131 185,300 162,358 138,388 -131,673 -331,823 -365,827 -377,823 -377,792 -331,631 -281,508 -254,385 -235,269 -231,158 -208,88 -208,62 -315,8 -481,4 -485,-77 -473,-96 -454,-138 -373,-131 -308,-108 -158,-123 -142,-288 -92,-442 -62,-573 -38,-923 8,-923 96,-812 165,-704 308,-392 312,-338 296,-277 215,-100 215,-69 385,12 581,54 731,58",
        "800,-173 800,-146 708,-88 550,-73 427,-46 362,-23 162,85 35,119 -150,131 -346,112 -377,123 -419,123 -458,92 -462,46 -338,31 -323,12 -212,-46 -208,-81 -265,-196 -288,-292 -308,-335 -427,-512 -638,-769 -638,-804 -612,-804 -304,-654 62,-415 96,-381 115,-338 146,-138 246,-135 288,-123 392,-123 554,-150 650,-188 723,-188",
        "819,92 815,123 712,146 473,100 327,100 227,123 150,127 142,131 138,192 119,235 50,304 -262,538 -523,692 -554,692 -554,658 -496,554 -404,431 -281,188 -262,112 -238,73 -238,46 -331,8 -350,-15 -473,-23 -469,-65 -431,-88 -335,-81 -269,-104 -138,-123 4,-123 96,-112 177,-85 323,-69 323,-19 381,4 542,35 708,38",
        "777,-285 777,-258 696,-188 469,-127 331,-58 288,-19 288,12 350,42 388,81 392,138 312,515 212,746 169,750 115,546 100,438 12,212 -35,181 -65,146 -288,154 -323,169 -365,188 -400,188 -442,158 -454,100 -319,65 -273,19 -219,-15 -219,-46 -292,-135 -331,-215 -438,-246 -581,-262 -588,-265 -588,-292 -235,-335 -154,-335 -31,-350 46,-346 92,-269 123,-162 338,-169 512,-215 558,-246 646,-285",
        "746,338 746,365 623,358 550,319 488,273 396,238 377,223 262,192 96,177 42,308 19,335 -27,350 -350,408 -581,438 -858,446 -854,415 -815,404 -700,342 -550,285 -342,162 -292,69 -231,8 -231,-19 -292,-77 -442,-123 -442,-158 -427,-204 -377,-254 -335,-250 -238,-181 -115,-169 -50,-327 19,-435 35,-569 35,-688 15,-850 12,-1019 46,-1015 150,-846 223,-700 381,-296 381,-254 346,-188 223,-42 219,-4 285,46 362,123 381,127 392,142 512,208 635,242 692,281",
        "842,-58 838,-27 738,15 592,8 462,15 369,31 281,62 262,77 85,119 -158,112 -338,65 -362,38 -450,42 -481,27 -481,0 -362,0 -327,-38 -188,-85 -212,-212 -219,-412 -273,-581 -323,-685 -354,-731 -400,-846 -446,-931 -446,-958 -408,-958 -173,-785 154,-465 192,-408 254,-350 285,-308 285,-265 223,-138 223,-104 404,-65 565,-65 677,-88 742,-88",
        "850,-96 850,-69 742,-19 562,-19 431,0 235,69 235,104 300,242 300,300 285,335 -27,727 -231,919 -265,919 -265,888 -238,823 -212,715 -165,608 -108,346 -108,319 -142,223 -158,115 -342,85 -423,115 -465,119 -465,69 -485,50 -481,-4 -342,-8 -327,-23 -288,-35 -231,-69 -208,-69 -100,-108 27,-127 158,-127 408,-85 562,-92 685,-123 750,-123",
        "858,-15 858,15 750,54 608,38 435,42 354,54 265,88 200,100 250,319 246,373 223,442 19,785 -150,973 -188,973 -185,792 -162,631 -162,465 -188,227 -185,96 -285,65 -473,81 -488,27 -485,-38 -473,-81 -285,-65 -181,-96 -188,-254 -162,-504 -162,-669 -185,-835 -188,-1023 -150,-1023 23,-823 108,-688 231,-458 250,-350 196,-131 200,-100 400,-46 608,-38 742,-54",
        "858,-81 858,-54 742,-4 550,-8 396,15 338,31 319,46 227,81 69,119 -131,119 -292,88 -342,73 -350,62 -458,69 -485,42 -481,0 -369,0 -327,-31 -192,-81 -212,-185 -215,-377 -269,-519 -292,-558 -450,-815 -450,-846 -412,-846 -127,-677 138,-473 185,-427 200,-408 204,-385 204,-308 188,-188 269,-181 254,-108 327,-85 408,-77 562,-81 685,-108 762,-108",
        "819,-242 819,-215 731,-150 658,-131 573,-123 415,-73 342,-38 254,23 254,50 342,150 346,200 296,273 81,523 35,588 -219,838 -246,838 -246,808 -212,738 -192,673 -96,477 -50,315 -50,281 -85,238 -127,142 -277,138 -315,162 -396,188 -427,188 -450,162 -469,135 -473,54 -369,31 -308,27 -238,-23 -200,-38 -200,-65 -258,-208 -281,-335 -308,-358 -446,-431 -615,-492 -719,-542 -758,-550 -758,-577 -546,-565 -362,-542 -27,-485 119,-446 142,-346 154,-154 358,-150 542,-188 665,-246",
        "858,-81 858,-54 735,-4 542,-8 327,35 277,62 277,104 265,108 -142,138 -212,131 -212,100 -262,96 -304,81 -462,100 -485,54 -477,-31 -319,-27 -188,-81 -208,-215 -208,-400 -258,-615 -319,-750 -365,-896 -388,-942 -388,-969 -346,-969 -135,-808 73,-596 192,-458 212,-423 215,-331 185,-119 365,-81 554,-81 700,-112 750,-112",
        "773,327 773,354 642,346 512,265 335,200 123,177 88,319 69,358 54,381 12,400 -88,431 -215,454 -308,485 -492,523 -596,542 -812,562 -815,531 -723,481 -662,435 -504,354 -323,215 -262,69 -227,27 -227,-8 -312,-81 -358,-88 -454,-127 -442,-200 -396,-242 -369,-242 -262,-177 -112,-162 -58,-262 12,-335 4,-473 -38,-596 -54,-677 -54,-708 -27,-708 162,-504 381,-196 377,-146 242,-27 242,4 365,112 500,185 692,250",
    ),
    "perched": (
        "170,-753 230,-750 283,-727 313,-703 340,-657 407,-610 340,-583 347,-553 343,-500 270,-307 210,-190 130,-83 63,-20 63,23 30,23 30,7 -10,13 -10,23 -103,23 -157,140 -227,263 -350,703 -370,700 -370,690 -333,480 -333,473 -353,477 -460,663 -467,667 -477,650 -290,253 -290,237 -307,237 -353,313 -373,333 -380,317 -293,13 -210,-220 -150,-350 -93,-440 -37,-503 37,-657 113,-733",
        "170,-753 230,-750 267,-737 313,-703 340,-657 343,-607 337,-570 347,-553 347,-517 283,-337 210,-190 130,-83 63,-20 63,23 30,23 30,7 -10,13 -10,23 -103,23 -157,140 -227,263 -350,703 -370,700 -370,690 -333,473 -350,473 -367,503 -460,663 -467,667 -477,650 -290,253 -290,237 -307,237 -353,313 -373,333 -380,317 -293,13 -183,-283 -110,-417 -37,-503 3,-587 3,-607 -7,-613 27,-633 50,-673 73,-687 100,-723 140,-747",
        "130,-653 190,-650 227,-637 273,-603 300,-557 367,-513 307,-487 307,-467 323,-427 323,-350 300,-260 257,-170 227,-133 147,-53 83,-7 67,-3 63,23 10,20 -40,33 -107,30 -157,140 -227,263 -350,703 -370,700 -370,690 -333,477 -353,477 -460,663 -467,667 -477,650 -290,253 -290,237 -307,237 -353,313 -373,333 -380,317 -293,13 -210,-220 -123,-400 -77,-460 -70,-480 -17,-543 23,-567 33,-593 60,-623 100,-647",
        "210,-773 270,-770 323,-747 353,-723 380,-677 447,-630 373,-600 347,-567 343,-500 270,-307 210,-190 130,-83 63,-20 63,23 30,23 30,7 -10,13 -10,23 -103,23 -157,140 -227,263 -350,703 -370,700 -370,690 -333,473 -353,477 -460,663 -467,667 -477,657 -377,433 -290,253 -290,237 -307,237 -353,313 -373,333 -380,317 -293,13 -210,-220 -183,-273 -183,-297 -280,-370 -370,-467 -433,-517 -540,-560 -610,-573 -713,-607 -720,-617 -717,-633 -663,-660 -540,-690 -393,-703 -327,-697 -230,-673 -100,-623 -20,-570 -3,-570 27,-640 57,-680 77,-693 110,-700 127,-730 153,-753",
    ),
    "afloat": (
        "377,-813 413,-813 447,-803 560,-733 463,-713 440,-700 423,-700 417,-687 403,-530 433,-430 443,-320 423,-237 363,-123 363,-50 327,-7 313,3 -320,3 -433,-33 -517,-83 -547,-110 -637,-183 -720,-267 -743,-307 -737,-320 -723,-323 -617,-317 -487,-277 -417,-277 -253,-340 -123,-360 -13,-363 113,-343 200,-313 250,-283 267,-283 310,-360 307,-613 327,-713 317,-763 337,-797",
        "543,-580 613,-567 727,-487 633,-477 587,-460 547,-460 523,-437 480,-367 483,-283 470,-220 443,-177 400,-133 367,-113 363,-50 350,-27 313,3 -320,3 -433,-33 -517,-83 -570,-130 -637,-183 -720,-267 -743,-307 -737,-320 -640,-320 -487,-277 -417,-277 -253,-340 -123,-360 -13,-363 113,-343 200,-313 277,-263 303,-263 357,-293 370,-320 390,-413 430,-477 487,-533 500,-563",
        "213,-703 267,-700 310,-670 317,-637 373,-570 393,-530 447,-377 453,-297 440,-243 397,-167 363,-127 367,-87 357,-37 313,3 -320,3 -353,-3 -420,-27 -517,-83 -603,-153 -663,-213 -733,-283 -743,-313 -723,-323 -617,-317 -487,-277 -417,-277 -253,-340 -123,-360 -13,-363 113,-343 200,-313 253,-280 277,-280 317,-327 323,-347 320,-443 290,-520 237,-587 203,-590 163,-617 73,-647 170,-683 183,-697",
        "163,-483 213,-483 320,-440 357,-417 393,-380 407,-353 410,-303 403,-270 380,-223 350,-187 367,-103 363,-50 350,-27 313,3 -320,3 -420,-27 -517,-87 -603,-153 -720,-267 -743,-307 -737,-320 -640,-320 -487,-277 -417,-277 -253,-340 -157,-357 -60,-360 -60,-377 -133,-430 -43,-437 -20,-447 50,-440 50,-460",
    ),
}

FLYING = ("starling", "goose")
POSES = {name: len(rows) for name, rows in _OUTLINES.items()}


def _thin(points: Outline, slack: float) -> Outline:
    """Fewer points on an open line, none further off than ``slack``."""
    if len(points) < 3:
        return points
    (ax, ay), (bx, by) = points[0], points[-1]
    long = math.hypot(bx - ax, by - ay)
    off = [abs((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / long if long > 1e-9 else math.hypot(x - ax, y - ay) for x, y in points]
    worst = max(range(len(points)), key=off.__getitem__)
    return _thin(points[: worst + 1], slack)[:-1] + _thin(points[worst:], slack) if off[worst] > slack else [points[0], points[-1]]


@cache
def _shape(kind: str, pose: int, slack: float) -> tuple[Point, ...]:
    points = [(int(a) / 1000, int(b) / 1000) for a, b in (pair.split(",") for pair in _OUTLINES[kind][pose].split())]
    half = len(points) // 2
    return tuple(_thin(points[: half + 1], slack)[:-1] + _thin([*points[half:], points[0]], slack)[:-1]) if slack else tuple(points)


def bird(kind: str, x: float, y: float, size: float, turn: float = 0, pose: int = 0, flip: bool = False) -> Outline:
    """One bird as one closed outline; ``turn`` is where it flies. A bird flying left is mirrored, never upside down."""
    if kind not in _OUTLINES:
        raise FlockError(f"鸟的样子只有 {'、'.join(_OUTLINES)}")
    turn = (turn + PI) % (2 * PI) - PI
    if abs(turn) > PI / 2:
        flip, turn = not flip, (PI - turn if turn > 0 else -PI - turn)
    side, c, s = (-size if flip else size), cos(turn), sin(turn)
    slack = 0.03 if size < 8 else 0.024 if size < 13 else 0.014 if size < 26 else 0.0
    return [(x + side * (u * c - v * s), y + size * (u * s + v * c)) for u, v in _shape(kind, pose % POSES[kind], slack)]


def extent(birds: Sequence[Outline], pad: float = 0) -> Box:
    """The box around some outlines, as x, y, width, height."""
    xs, ys = [x for q in birds for x, _ in q], [y for q in birds for _, y in q]
    return min(xs) - pad, min(ys) - pad, max(xs) - min(xs) + 2 * pad, max(ys) - min(ys) + 2 * pad


def lay(paper: Print, birds: Sequence[Outline], color: str = INK) -> None:
    """Put birds on the page; all of them become one shape with one outline each."""
    for outline in birds:
        paper.fill(outline, color)


# ---------------------------------------------------------------- no bird touches another


def _spread(rows: dict[int, int], reach: int) -> dict[int, int]:
    """Every marked cell grown by ``reach`` cells up and down."""
    done = 0
    while done < reach:
        step = min(reach - done, done + 1)
        grown = dict(rows)
        for row, bits in rows.items():
            for to in (row - step, row + step):
                grown[to] = grown.get(to, 0) | bits
        rows, done = grown, done + step
    return rows


def _cells(points: Outline, reach: int) -> tuple[int, dict[int, int]]:
    """The cells an outline touches, one whole number per row, and how far left its first bit lies."""
    grid = [(x / CELL, y / CELL) for x, y in points]
    left = math.floor(min(x for x, _ in grid)) - reach - 1
    cuts: dict[int, list[float]] = {}
    rows: dict[int, int] = {}
    for (ax, ay), (bx, by) in zip(grid, [*grid[1:], grid[0]]):
        if ay > by:
            ax, ay, bx, by = bx, by, ax, ay
        lean = (bx - ax) / (by - ay) if by > ay else 0
        for row in range(math.floor(ay), math.floor(by) + 1):
            top, low = max(ay, row), min(by, row + 1)
            p, q = (ax + lean * (top - ay), ax + lean * (low - ay)) if by > ay else (ax, bx)
            a, b = math.floor(min(p, q)) - reach - left, math.floor(max(p, q)) + reach - left
            rows[row] = rows.get(row, 0) | ((1 << (b - a + 1)) - 1) << a
            if ay <= row + 0.5 < by:
                cuts.setdefault(row, []).append(ax + lean * (row + 0.5 - ay))
    for row, crossings in cuts.items():
        crossings.sort()
        for p, q in zip(crossings[::2], crossings[1::2]):
            a, b = math.floor(p) - reach - left, math.floor(q) + reach - left
            rows[row] |= ((1 << (b - a + 1)) - 1) << a
    return left, _spread(rows, reach) if reach else rows


@cache
def _stamp(kind: str, pose: int, size: float, turn: float, reach: int) -> tuple[int, dict[int, int]]:
    return _cells(bird(kind, 0, 0, size, turn, pose), reach)


class Sky:
    """Remembers where birds already are, so that a new one keeps clear of them."""

    def __init__(self, box: Box = FULL) -> None:
        self.box = box
        self._rows: dict[int, int] = {}

    def _meets(self, stamp: tuple[int, dict[int, int]], across: int, down: int) -> bool:
        shift = across + stamp[0] + 4096
        return any(row + down in self._rows and self._rows[row + down] >> shift & bits for row, bits in stamp[1].items())

    def _keep(self, stamp: tuple[int, dict[int, int]], across: int, down: int) -> None:
        shift = across + stamp[0] + 4096
        for row, bits in stamp[1].items():
            self._rows[row + down] = self._rows.get(row + down, 0) | bits << shift

    def block(self, points: Outline, gap: float = 0) -> None:
        """Keep birds out of a shape."""
        self._keep(_cells(points, round(gap / CELL)), 0, 0)

    def settle(self, kind: str, x: float, y: float, size: float, turn: float = 0, pose: int = 0, gap: float = 0.6) -> Outline | None:
        """The bird at (x, y) if it fits there with ``gap`` px around it, else nothing."""
        across, down = round(x / CELL), round(y / CELL)
        size = round(size, 1) if size < 14 else round(size)
        turn, pose = round(turn / 0.07) * 0.07, pose % POSES[kind]
        if self._rows.get(down, 0) >> (across + 4096) & 1:
            return None
        body = _stamp(kind, pose, size, turn, 0)
        if self._meets(body, across, down) or self._meets(_stamp(kind, pose, size, turn, max(1, round(gap / CELL))), across, down):
            return None
        outline = bird(kind, across * CELL, down * CELL, size, turn, pose)
        a, b, w, h = extent([outline], 2)
        if a < self.box[0] or b < self.box[1] or a + w > self.box[0] + self.box[2] or b + h > self.box[1] + self.box[3]:
            return None
        self._keep(body, across, down)
        return outline


def _along(line: Sequence[Point]) -> Callable[[float], tuple[float, float, float]]:
    """Position and heading at a share of the way along a line."""
    path = curve(line, 20, False)
    far = [0.0]
    for a, b in zip(path, path[1:]):
        far.append(far[-1] + math.dist(a, b))

    def at(share: float) -> tuple[float, float, float]:
        want, low, high = max(0.0, min(1.0, share)) * far[-1], 0, len(far) - 1
        while high - low > 1:
            middle = (low + high) // 2
            low, high = (middle, high) if far[middle] <= want else (low, middle)
        k = (want - far[low]) / ((far[high] - far[low]) or 1)
        (ax, ay), (bx, by) = path[max(0, low - 1)], path[min(len(path) - 1, high + 1)]
        return path[low][0] + (path[high][0] - path[low][0]) * k, path[low][1] + (path[high][1] - path[low][1]) * k, math.atan2(by - ay, bx - ax)

    return at


def _profile(widths: Sequence[float]) -> Callable[[float], float]:
    steps = [max(0.0, v) for _, v in curve([(float(i), w) for i, w in enumerate(widths)], 12, False)]

    def at(share: float) -> float:
        k = max(0.0, min(1.0, share)) * (len(steps) - 1)
        i = min(len(steps) - 2, int(k))
        return steps[i] + (steps[i + 1] - steps[i]) * (k - i)

    return at


# ---------------------------------------------------------------- many birds


def stream(
    count: int, line: Sequence[Point], widths: Sequence[float], sizes: Sequence[float], sky: Sky | None = None, *,
    seed: int = 11, veil: float = 8.5, lane: float | None = None,
) -> list[Outline]:
    """Exactly ``count`` starlings on their way along ``line``: a ribbon with folds, where birds crowd into dark bands.

    ``sizes`` runs from the start of the line to its end: large near, small far. ``lane`` is a height no bird crosses.
    """
    if count < 1:
        raise FlockError("一群至少要有一只")
    rnd, sky = random.Random(seed), sky or Sky()
    at, wide, large = _along(line), _profile(widths), _profile(sizes)
    folds = ((0.3, 7.0, 0.78), (2.3, 5.2, 0.62), (4.3, 9.0, 0.45))
    steps, total = [0.0], 0.0
    for i in range(300):
        total += wide(i / 300) ** 1.1 / max(3.0, large(i / 300)) ** 0.8 + 0.2
        steps.append(total)
    out: list[Outline] = []
    for trial in range(count * 200):
        loose = veil * max(0.0, 1 - trial / (count * 90))  # when the sky fills up, birds close the gaps
        want, low, high = rnd.random() * total, 0, 300
        while high - low > 1:
            middle = (low + high) // 2
            low, high = (middle, high) if steps[middle] <= want else (low, middle)
        u, v = (low + rnd.random()) / 300, rnd.uniform(-1, 1)
        x, y, turn = at(u)
        far = [(abs(v - m * sin(ph + fr * u)), m * fr * cos(ph + fr * u)) for ph, fr, m in folds]
        near, slope = min(far)
        side = v * (1 + 0.16 * sin(9 * u + seed) + 0.10 * sin(23 * u + 2 * v)) * (rnd.uniform(1, 1.28) if rnd.random() < 0.06 else 1) * wide(u)
        size = large(u) * rnd.uniform(0.86, 1.14)
        heading = turn + math.atan(slope * wide(u) / 600) * 0.55 + rnd.gauss(0, 0.13)
        open_ = min(1.0, max(0.0, (near - 0.13) / 0.34)) * min(1.0, wide(u) / 70)
        spot = (x - sin(turn) * side, y + cos(turn) * side)
        if lane is not None and abs(spot[1] - lane) < size * 1.1:
            continue
        found = sky.settle("starling", *spot, size, heading, rnd.randrange(14), (0.5 if size < 12 else 1.6) + loose * open_)
        if found:
            out.append(found)
            if len(out) == count:
                return out
    raise FlockError(f"这片天放不下 {count} 只，只放得下 {len(out)} 只；把带子放宽，或者把鸟画小一些")


FUNNEL = (((214, -236), (146, -302), (16, -316), (-128, -292), (-196, -206), (-116, -126), (-18, -74), (0, 0)), (26, 110, 176, 190, 170, 112, 42, 7))
SWIRL = (((88, -262), (34, -296), (-56, -290), (-112, -222), (-74, -144), (-14, -76), (0, 0)), (26, 84, 126, 124, 86, 34, 6))
PLUME = (((66, -236), (6, -246), (-52, -206), (-46, -146), (-8, -80), (0, 0)), (20, 66, 92, 74, 30, 5))
WISP = (((-52, -190), (10, -196), (48, -160), (34, -112), (4, -62), (0, 0)), (20, 62, 74, 52, 22, 5))
BALL = (((-250, 10), (-150, -20), (-20, -10), (110, 16), (250, -14)), (16, 142, 214, 176, 14))
Form = tuple[Sequence[Point], Sequence[float]]


def _inside(points: Outline) -> Callable[[float, float], bool]:
    edges = [(a, b) for a, b in zip(points, [*points[1:], points[0]]) if a[1] != b[1]]

    def test(x: float, y: float) -> bool:
        wound = 0  # by winding, so a form that crosses itself is still filled
        for (ax, ay), (bx, by) in edges:
            if (ay <= y) != (by <= y) and x < ax + (bx - ax) * (y - ay) / (by - ay):
                wound += 1 if by > ay else -1
        return wound != 0

    return test


@cache
def _form(form: Form) -> tuple[tuple[Point, ...], float, Box]:
    """A flock as an outline, the area it covers and its box; its last point is where the birds come down."""
    line, wide = curve(form[0], 9, False), _profile(form[1])
    outline = _ribbon(line, lambda u: max(3.0, wide(u)))
    x, y, w, h = extent([outline])
    test, step = _inside(outline), 3.0
    hits = sum(test(x + step * (i + 0.5), y + step * (j + 0.5)) for i in range(int(w / step) + 1) for j in range(int(h / step) + 1))
    return tuple(outline), hits * step * step, (x, y, w, h)


def cover(form: Form, count: int, room: float) -> tuple[float, Box]:
    """How much a form is enlarged so that ``count`` birds get ``room`` square px each, and its box around the landing spot."""
    _, area, (x, y, w, h) = _form(form)
    k = math.sqrt(count * room / area)
    return k, (x * k, y * k, w * k, h * k)


def gather(count: int, land: Point, room: float, sky: Sky | None = None, *, form: Form = FUNNEL, flip: bool = False, seed: int = 3, kind: str = "starling") -> list[Outline]:
    """Exactly ``count`` birds coming down at ``land``. Each gets ``room`` square px, so twice the birds cover twice the sky."""
    if count < 1:
        raise FlockError("一群至少要有一只")
    if room < 44:
        raise FlockError("每只鸟的地方太小，画出来认不出是鸟；少画几只，写明一只代表多少")
    rnd, sky = random.Random(seed), sky or Sky()
    outline, _, box = _form(form)
    k, side = cover(form, count, room)[0], -1 if flip else 1
    test, apart = _inside(list(outline)), 1.32 * math.sqrt(room) / k
    spots: list[list[float]] = []
    while len(spots) < count:
        x, y = rnd.uniform(box[0], box[0] + box[2]), rnd.uniform(box[1], box[1] + box[3])
        if test(x, y):
            spots.append([x, y])
    for turn in range(44):  # each pushes its neighbours away until all have the same room
        cells: dict[tuple[int, int], list[int]] = {}
        for i, (x, y) in enumerate(spots):
            cells.setdefault((int(x // apart), int(y // apart)), []).append(i)
        moved = []
        for i, (x, y) in enumerate(spots):
            dx = dy = 0.0
            a, b = int(x // apart), int(y // apart)
            for j in (j for p in (a - 1, a, a + 1) for q in (b - 1, b, b + 1) for j in cells.get((p, q), ())):
                if j != i:
                    far = math.hypot(x - spots[j][0], y - spots[j][1]) or 1e-6
                    if far < apart:
                        push = (apart - far) / far * 0.34
                        dx, dy = dx + (x - spots[j][0]) * push, dy + (y - spots[j][1]) * push
            moved.append([x + dx, y + dy] if test(x + dx, y + dy) else [x + dx * 0.2, y + dy * 0.2] if test(x + dx * 0.2, y + dy * 0.2) else [x, y])
        spots = moved
    line = curve(form[0], 9, False)
    size, out = 0.565 * math.sqrt(room), []
    for x, y in spots:
        i = min(range(1, len(line) - 1), key=lambda i: (line[i][0] - x) ** 2 + (line[i][1] - y) ** 2)
        heading = math.atan2(line[i + 1][1] - line[i - 1][1], side * (line[i + 1][0] - line[i - 1][0]))
        for trial in range(900):
            j = 0.8 + min(size * 1.6, trial * 0.03)
            found = sky.settle(kind, land[0] + side * x * k + rnd.gauss(0, j), land[1] + y * k + rnd.gauss(0, j), size * rnd.uniform(0.88, 1.12) * (1 if trial < 300 else 0.8), heading + rnd.gauss(0, 0.16), rnd.randrange(14), 0.6)
            if found:
                out.append(found)
                break
        else:
            raise FlockError(f"有一只没有地方落，只放得下 {len(out)} 只；别让两群靠得太近，也别贴着边")
    return out


def skein(count: int, lead: Point, heading: float, size: float, sky: Sky | None = None, *, left: int | None = None, spread: float = 0.42, gap: float = 1.6, shrink: float = 0.0, seed: int = 3) -> list[Outline]:
    """Exactly ``count`` geese in a V behind the one at ``lead``; the last ones in the list are the last of the lower arm."""
    if count < 1:
        raise FlockError("一队至少要有一只")
    left = (count - 1) // 2 if left is None else left
    if not 0 <= left < count:
        raise FlockError("上面一列的只数不能比整队还多")
    rnd, sky, out = random.Random(seed), sky or Sky(), []
    for i in range(count):
        side, k = (0, 0) if i == 0 else (1, i) if i <= left else (-1, i - left)
        turn, small = heading + PI + side * spread, max(0.3, 1 - shrink * k)
        far = gap * size * (k + 0.25 * (k > 0)) * (1 - shrink * k / 2)
        for trial in range(240):
            e = size * (0.11 + 0.004 * trial)
            x, y = lead[0] + far * cos(turn) + rnd.uniform(-e, e), lead[1] + far * sin(turn) + rnd.uniform(-e, e) + size * 0.18 * sin(k * 0.5 + side)
            found = sky.settle("goose", x, y, size * small, heading + rnd.uniform(-0.06, 0.06), rnd.choice((0, 1, 2, 3, 4, 5, 7, 8, 9, 11)), max(0.8, size * 0.05))
            if found:
                out.append(found)
                break
        else:
            raise FlockError(f"雁排不下，只排得下 {len(out)} 只；把头雁往里挪，或者把雁画小一些")
    return out


def wires(paper: Print, lines: Sequence[tuple[Point, Point]], sag: float = 14, color: str = INK, wide: float = 2.2) -> list[Callable[[float], float]]:
    """Hang a wire between each two points; returns how high each wire is at x."""
    out = []
    for (ax, ay), (bx, by) in lines:
        high = lambda x, ax=ax, ay=ay, bx=bx, by=by: ay + (by - ay) * (x - ax) / (bx - ax) + sag * 4 * (x - ax) * (bx - x) / (bx - ax) ** 2  # noqa: E731
        paper.fill(_ribbon([(ax + (bx - ax) * i / 40, high(ax + (bx - ax) * i / 40)) for i in range(41)], wide), color)
        out.append(high)
    return out


def perch(count: int, highs: Sequence[Callable[[float], float]], across: tuple[float, float], size: float, *, seed: int = 5) -> list[Outline]:
    """Exactly ``count`` swallows on wires, unevenly spaced as they really sit, in reading order: wire by wire, left to right."""
    room = across[1] - across[0]
    most = int(room / (size * 0.92))
    if count < 1 or not highs or count > most * len(highs):
        raise FlockError(f"电线上停不下 {count} 只，最多 {most * len(highs)} 只；加一根线，或者把鸟画小一些")
    rnd = random.Random(seed)
    share = [1 + 0.5 * sin(seed + 2.1 * i) for i in range(len(highs))]
    each = [min(most, int(count * s / sum(share))) for s in share]
    while sum(each) < count:
        i = min((i for i in range(len(each)) if each[i] < most), key=lambda i: each[i] / share[i])
        each[i] += 1
    out = []
    for high, some in zip(highs, each):
        poses = [(rnd.choice((0, 0, 1, 2, 2, 3)), rnd.random() < 0.3) for _ in range(some)]
        widths = [extent([bird("perched", 0, 0, size, 0, *p)], 0.5) for p in poses]
        for i, (pose, flip) in enumerate(poses):  # wings open only where there is room
            if pose == 3 and sum(w[2] for w in widths) > room * 0.94:
                poses[i] = (0, flip)
                widths[i] = extent([bird("perched", 0, 0, size, 0, 0, flip)], 0.5)
        spare = [0.12 + rnd.random() ** 2.2 for _ in range(some + 1)]
        free, x = room - sum(w[2] for w in widths), across[0]
        for i, (left, _, wide, _) in enumerate(widths):
            x += free * spare[i] / sum(spare)
            out.append(bird("perched", x - left, high(x - left), size, 0, *poses[i]))
            x += wide
    return out


def raft(count: int, spot: Point, wide: float, size: float, *, seed: int = 4) -> list[tuple[Outline, Point, float]]:
    """Exactly ``count`` geese drifting on water, small far off and large near; each with where it lies and its size."""
    if count < 1:
        raise FlockError("水上至少要有一只")
    rnd, high = random.Random(seed), wide * 0.26
    places: list[tuple[float, float, float]] = []
    for _ in range(count * 4000):
        t = rnd.uniform(-1, 1)
        reach = math.sqrt(1 - t * t) * wide / 2
        x, y = spot[0] + rnd.uniform(-reach, reach) + t * wide * 0.07, spot[1] + t * high / 2
        z = size * (0.86 + 0.20 * t)
        if all(abs(x - a) > (z + c) * 0.76 or abs(y - b) > (z + c) * 0.47 for a, b, c in places):
            places.append((x, y, z))
            if len(places) == count:
                break
    else:
        raise FlockError(f"水面只停得下 {len(places)} 只；放宽水面，或者把雁画小一些")
    places.sort(key=lambda p: p[1])
    return [(bird("afloat", x, y, z, 0, rnd.choice((0, 0, 1, 2, 3)), rnd.random() < 0.22), (x, y), z) for x, y, z in places]


# ---------------------------------------------------------------- close up


def _vane(x: float, y: float, turn: float, long: float, wide: float, bend: float = 0.0) -> Outline:
    """One flight feather: narrow at the quill, blunt at the tip."""
    sides: list[Outline] = [[], []]
    for i in range(15):
        u = i / 14
        half = wide / 2 * min(1.0, 0.42 + 2.4 * u) * (math.sqrt(max(0.0, 1 - ((u - 0.80) / 0.20) ** 2)) if u > 0.80 else 1)
        a = turn + bend * u
        for s, row in zip((1, -1), sides):
            row.append((x + long * u * cos(a) - s * half * sin(a), y + long * u * sin(a) + s * half * cos(a)))
    return sides[0] + sides[1][::-1]


def spread(paper: Print, x: float, y: float, size: float, turn: float = 0, *, near: tuple[float, float] = (1.0, 0.0), off: tuple[float, float] = (1.0, 0.0), box: Box = FULL, tones: tuple[str, str, str] = (INK, "#474564", PLUM)) -> None:
    """A goose close up from below with every flight feather apart. ``near`` and ``off`` are how far each wing opens and leans back."""
    from garden_shapes import crop  # noqa: PLC0415 - only the close-up needs cutting

    dark, line, soft = tones
    c, s = cos(turn), sin(turn)

    def place(points: Outline, side: int = 0) -> Outline:
        out = []
        for u, v in points:
            if side:
                wing = near if side > 0 else off
                u, v = u - max(0.0, v) * wing[1], side * v * wing[0]
            out.append((x + size * (u * c - v * s), y + size * (u * s + v * c)))
        return out

    arm = curve([(0.10, 0.02), (0.13, 0.22), (0.25, 0.45), (0.17, 0.68), (0.06, 0.84)], 10, False)
    quills = [(*arm[24 + round(i * 1.6)], 1.42 - 1.28 * (i / 9) ** 0.86, 0.37 + 0.20 * (i / 9) ** 0.7, 0.074, 0.12) for i in range(10)]  # hand: fingers
    quills = [(px, py, PI / 2 + (1 - i / 9) * 1.36 + 0.10, long, wide, bend) for i, (px, py, _, long, wide, bend) in enumerate(quills)]
    arms = [(*arm[2 + round(i * 1.85)], PI - 0.03 - 0.10 * (i / 12), 0.31 + 0.03 * sin(PI * i / 12), 0.066, 0.05) for i in range(13)]
    for side in (-1, 1):
        flight = [place(_vane(*q), side) for q in (*arms, *quills)]
        crop(paper, flight, dark, box)
        shafts = []
        for px, py, a, long, wide, bend in (*arms, *quills):
            shafts.append(place(_ribbon([(px + long * u * cos(a + bend * u), py + long * u * sin(a + bend * u)) for u in (0.2, 0.5, 0.9)], lambda u: 0.007 * (1 - 0.6 * u)), side))
            edge = [(px + long * u * cos(a + bend * u) - wide * 0.5 * sin(a), py + long * u * sin(a + bend * u) + wide * 0.5 * cos(a)) for u in (0.30, 0.55, 0.80)]
            shafts.append(place(_ribbon(edge, 0.006), side))
        crop(paper, shafts, line, box)
        rows = [(0.185, 0.058, 19, soft), (0.105, 0.05, 21, dark)]
        for long, wide, some, tone in rows:
            cover_ = [_vane(*arm[min(len(arm) - 1, 1 + round(i * (len(arm) - 4) / some))], PI - 0.05 - 1.05 * max(0.0, (i / some - 0.58) / 0.42) ** 1.2, long * (1 - 0.35 * (i / some) ** 3), wide) for i in range(some)]
            crop(paper, [place(q, side) for q in cover_], tone, box)
            if tone == soft:
                crop(paper, [place(_ribbon([q[4], q[10]], 0.005), side) for q in cover_], line, box)
        crop(paper, [place(_ribbon(arm, lambda u: 0.085 - 0.05 * u), side)], dark, box)
    tail = [_vane(-0.30, 0, PI + a * 0.13, 0.27 - 0.012 * abs(a), 0.06) for a in range(-4, 5)]
    crop(paper, [place(q) for q in tail], dark, box)
    crop(paper, [place(_ribbon([(-0.34, 0), (-0.34 - 0.2 * cos(a * 0.13), -0.2 * sin(a * 0.13))], 0.006)) for a in range(-4, 5)], line, box)
    trunk = curve([(0.98, 0.0), (0.915, 0.022), (0.86, 0.045), (0.79, 0.05), (0.70, 0.036), (0.52, 0.042), (0.38, 0.062), (0.24, 0.11), (0.06, 0.135), (-0.14, 0.115), (-0.32, 0.06), (-0.40, 0.0)], 8, False)
    crop(paper, [place(trunk + [(u, -v) for u, v in trunk[::-1]])], dark, box)
    belly = curve([(0.20, 0.0), (0.12, 0.075), (-0.06, 0.085), (-0.24, 0.05), (-0.33, 0.0), (-0.24, -0.05), (-0.06, -0.085), (0.12, -0.075)], 8)
    crop(paper, [place(belly)], soft, box)
    crop(paper, [place(_ribbon(curve([(u, -v), (u - 0.035, 0), (u, v)], 6, False), 0.012)) for u, v in ((0.10, 0.052), (0.02, 0.066), (-0.07, 0.066), (-0.15, 0.05))], dark, box)


def feather(paper: Print, x: float, y: float, size: float, turn: float, tones: tuple[str, str, str] = (PALE, PEACH, CORAL)) -> None:
    """One dropped feather, quill at (x, y): two vanes with splits, a curved shaft and down at the root."""
    c, s = cos(turn), sin(turn)
    shaft = curve([(0, 0), (0.18, 0.020), (0.45, 0.018), (0.75, -0.035), (1.0, -0.13)], 14, False)

    def place(points: Outline) -> Outline:
        return [(x + size * (u * c - v * s), y + size * (u * s + v * c)) for u, v in points]

    light, mid, deep = tones
    last = len(shaft) - 1
    breaks = {-1: (0.42, 0.68), 1: (0.31, 0.55, 0.83)}
    for side, broad, tone in ((-1, 0.092, light), (1, 0.158, mid)):
        barbs, veins = [], []
        steps = [0.17 + 0.80 * i / 46 for i in range(47)]
        for i, u in enumerate(steps):
            k = u * last
            (ax, ay), (bx, by) = shaft[int(k)], shaft[min(last, int(k) + 1)]
            px, py = ax + (bx - ax) * (k % 1), ay + (by - ay) * (k % 1)
            along = math.atan2(by - ay, bx - ax)
            slim = broad * (sin(PI * min(1.0, (u - 0.10) / 0.92)) ** 0.55) + 0.012
            split = min((u - b for b in breaks[side] if u >= b - 1e-9), default=9)
            lean = along + side * (0.62 - 0.22 * u + (0.10 if split < 0.05 else 0))
            tip = 1.55 * slim * (0.80 if split < 0.022 else 1)
            barbs.append(_leaf(px, py, lean, tip, 0.030, -0.10 * side, 4))
            if i % 5 == 2:
                veins.append(_ribbon([(px + tip * 0.10 * cos(lean), py + tip * 0.10 * sin(lean)), (px + tip * 0.72 * cos(lean), py + tip * 0.72 * sin(lean))], 0.0028))
        paper.fill(place(_ribbon(shaft[round(0.16 * last):], lambda u: 0.034 * (1 - 0.9 * u))), tone)  # no gap along the shaft
        for q in barbs:
            paper.fill(place(q), tone)
        for q in veins:
            paper.fill(place(q), mid if side < 0 else deep)
    rnd = random.Random(7)
    for i in range(16):
        px, py = shaft[3 + i // 2]
        side = 1 if i % 2 else -1
        paper.fill(place(_leaf(px, py, side * rnd.uniform(0.7, 1.7), rnd.uniform(0.05, 0.085), 0.008, side * rnd.uniform(-0.5, 0.9))), light)
    paper.fill(place(_ribbon(shaft, lambda u: 0.013 * (1 - 0.8 * u))), deep)


# ---------------------------------------------------------------- the low land


def bank(paper: Print, y: float, swell: float, seed: int, color: str, floor: float = 720) -> None:
    """A flat field of sky, hill or shore with a slow uneven upper edge, across the whole page."""
    rnd = random.Random(seed)
    waves = [(rnd.uniform(0.002, 0.011), rnd.uniform(0, 2 * PI)) for _ in range(5)]
    paper.fill([(0, floor), *((x, y + swell * sum(sin(x * f + p) for f, p in waves) / 5) for x in range(0, 1281, 16)), (1280, floor)], color)


def reeds(paper: Print, places: Sequence[float], y: float, high: float, *, seed: int = 2, lean: float = 0.16, color: str = INK) -> None:
    """Reeds on the shore: bent stems, long blades and plumes that all hang to one side."""
    rnd, side, shapes = random.Random(seed), 1 if lean > 0 else -1, []
    for x in places:
        tall, bow = high * rnd.uniform(0.60, 1.15), lean * rnd.uniform(0.5, 1.7)
        at = lambda u, x=x, tall=tall, bow=bow: (x + tall * bow * u**2.2, y - tall * u)  # noqa: E731
        shapes.append(_ribbon([at(i / 6) for i in range(7)], lambda u: 3 - 1.7 * u))
        for _ in range(rnd.choice((3, 4, 5))):
            a, b = at(rnd.uniform(0.02, 0.62))
            way = rnd.choice((side, side, -side))
            shapes.append(_leaf(a, b, -PI / 2 + way * rnd.uniform(0.16, 0.5), tall * rnd.uniform(0.34, 0.56), max(2.6, tall * 0.042), way * rnd.uniform(0.35, 0.8), 5))
        if rnd.random() < 0.7:
            a, b = at(0.94)
            z = tall * rnd.uniform(0.22, 0.30)
            head = curve([(a, b + z * 0.1), (a + side * z * 0.10, b - z * 0.42), (a + side * z * 0.36, b - z * 0.86), (a + side * z * 0.66, b - z)], 4, False)
            shapes.append(_ribbon(head, lambda u, z=z: 1 + z * 0.20 * sin(PI * min(1.0, u * 0.92 + 0.05)) ** 0.8))
            shapes += [_leaf(*head[int(i / 8 * (len(head) - 3))], -PI / 2 + side * (0.75 + 0.55 * i / 8), z * (0.46 - 0.02 * i), z * 0.085, side * 0.75, 4) for i in range(9)]
    for shape in shapes:
        paper.fill([(max(0.0, min(1280.0, a)), min(720.0, b)) for a, b in shape], color)


def glints(paper: Print, box: Box, count: int, color: str = GLOW, *, seed: int = 4) -> None:
    """Light on water: flat lozenges, longer where they are near."""
    rnd, (x, y, w, h) = random.Random(seed), box
    for _ in range(count):
        t = rnd.random()
        half = min(rnd.uniform(12, 54) * (0.5 + t), w / 2)
        a, b = rnd.uniform(x + half, x + w - half), y + h * t
        paper.fill([(a - half, b), (a, b - 1.1), (a + half, b), (a, b + 1.1)], color)


def counter(paper: Print, x: float, y: float, size: float = 1.0, color: str = INK) -> None:
    """Someone bent over a spotting scope on a tripod, looking right; feet at (x, y)."""
    shapes = [
        curve([(-15, -46), (-17, -62), (-8, -77), (7, -79), (12, -68), (4, -54), (3, -42), (-12, -40)], 6),
        _ribbon(curve([(-9, -46), (-12, -24), (-13, 0)], 6, False), 9), _ribbon(curve([(-3, -46), (3, -24), (1, 0)], 6, False), 9),
        [(-18, -2), (-4, -2), (-4, 2), (-18, 2)], [(-3, -2), (10, -2), (10, 2), (-3, 2)],
        [(12 + 9 * cos(PI * i / 12), -85 + 9 * sin(PI * i / 12)) for i in range(24)], _ribbon([(6, -80), (2, -72)], 8),
        _ribbon(curve([(5, -71), (16, -62), (26, -74)], 6, False), 6), [(21, -85), (34, -90), (36, -85), (23, -80)], [(34, -92), (56, -100), (59, -92), (37, -84)],
        _ribbon([(38, -86), (38, -68)], 4), _ribbon([(38, -70), (24, 0)], 2.8), _ribbon([(38, -70), (40, 0)], 2.8), _ribbon([(38, -70), (57, 0)], 2.8),
        [(4, -88), (5, -96), (12, -99), (20, -95), (21, -89), (28, -87), (28, -85), (4, -86)],
    ]
    for shape in shapes:
        paper.fill([(x + a * size, y + b * size) for a, b in shape], color)


def pole(paper: Print, x: float, foot: float, top: float, arms: Sequence[float], reach: float = 34, color: str = INK) -> None:
    """A wooden pole with a cross-arm and two insulators at each height in ``arms``."""
    paper.fill([(x - 6, foot), (x - 4, top), (x + 4, top), (x + 6, foot)], color)
    for y in arms:
        paper.rect(x - reach, y + 6, 2 * reach, 6, color)
        paper.fill(_ribbon([(x - reach * 0.6, y + 10), (x, y + 34)], 3), color)
        paper.fill(_ribbon([(x + reach * 0.6, y + 10), (x, y + 34)], 3), color)
        for a in (-reach + 5, reach - 5):
            paper.fill([(x + a - 3, y + 7), (x + a - 4, y - 1), (x + a + 4, y - 1), (x + a + 3, y + 7)], color)


PLACES = ("pier", "hut", "willow", "kiln")


def place(paper: Print, name: str, x: float, foot: float, size: float = 1.0, color: str = INK, light: str = SAND) -> Point:
    """A low landmark standing at (x, foot); returns the point where birds come down to it."""
    dark: list[Outline] = []
    lit: list[Outline] = []
    box = lambda a, b, w, h: [(a, b), (a + w, b), (a + w, b + h), (a, b + h)]  # noqa: E731
    if name == "pier":
        dark += [box(-66, -24, 130, 6), *(box(a, -33, 5, 37) for a in (-60, -30, 0, 30, 54)), _ribbon([(56.5, -30), (56.5, -64)], 3), [(56.5 + 5 * cos(PI * i / 8), -66 + 5 * sin(PI * i / 8)) for i in range(16)]]
        dark += [curve([(68, -13), (96, -9), (126, -16), (118, 4), (76, 4)], 6), _ribbon([(94, -8), (94, -48)], 2.4), [(96, -46), (96, -14), (114, -16)]]
        down = (0.0, -46.0)
    elif name == "hut":
        dark += [[(-34, -40), (0, -62), (36, -40), (30, -40), (30, 4), (-28, 4), (-28, -40)], box(50, -46, 3, 50), box(86, -46, 3, 50), _ribbon([(51, -44), (69, -32), (87, -44)], 2)]
        dark += [_ribbon([(51 + i * 6, -32 - abs(18 - i * 6) * 12 / 18), (51 + i * 6, -6)], 1) for i in range(1, 6)]
        down = (0.0, -72.0)
    elif name == "willow":
        rnd = random.Random(4)
        for a, high in ((-106, 80), (-44, 104), (30, 92), (98, 110)):
            dark.append(_ribbon(curve([(a, 4), (a + 3, -high * 0.35), (a - 3, -high * 0.72)], 5, False), lambda u: 10 - 5 * u))
            dark.append(curve([(a - high * 0.30, -high * 0.66), (a - high * 0.26, -high * 0.88), (a - high * 0.02, -high), (a + high * 0.24, -high * 0.9), (a + high * 0.32, -high * 0.68), (a, -high * 0.72)], 6))
            for i in range(22):
                u = i / 21 * 2 - 1
                top = high * (0.70 + 0.24 * (1 - u * u))
                long = top - high * ((0.10 if abs(u) > 0.35 else 0.34) + rnd.uniform(0, 0.26))
                dark.append(_ribbon(curve([(a + u * high * 0.27, -top), (a + u * high * 0.43, -top + long * 0.22), (a + u * high * 0.47 + 3, -top + long * 0.6), (a + u * high * 0.45 + rnd.uniform(1, 6), -top + long)], 3, False), lambda v: 6.2 - 5.2 * v))
        down = (0.0, -108.0)
    elif name == "kiln":
        dark += [[(-13, 4), (-8, -150), (8, -150), (13, 4)], box(-11, -154, 22, 8), box(-10, -138, 20, 4), box(-52, -34, 106, 38), [(-60, -34), (-44, -48), (46, -48), (62, -34)]]
        for a, w, h in ((-95, 52, 62), (101, 58, 70)):
            dark.append([(a - w, 4), (a - w, -h * 0.5), *((a - w * cos(PI * i / 20), -h * 0.5 - h * 0.5 * sin(PI * i / 20)) for i in range(21)), (a + w, 4)])
            lit.append([(a - 9, 4), (a - 9, -14), *((a - 9 * cos(PI * i / 12), -14 - 9 * sin(PI * i / 12)) for i in range(13)), (a + 9, 4)])
        down = (0.0, -164.0)
    else:
        raise FlockError(f"地上的东西只有 {'、'.join(PLACES)}")
    for shapes, tone in ((dark, color), (lit, light)):
        for shape in shapes:
            paper.fill([(x + a * size, foot + b * size) for a, b in shape], tone)
    return x + down[0] * size, foot + down[1] * size
