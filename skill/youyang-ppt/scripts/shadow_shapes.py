"""Small things and their long shadows: outlines, one sun for a page, lengths that are values.

Pure geometry for the ``shadows``, ``gnomon`` and ``shade`` materials of ``texture_kit.py`` and for pages drawn by hand.
A drawing is written with x to the right, y up and its foot at y = 0. A shadow lies on the ground, so it is the
upright outline sheared by the sun: a point at height h moves by h × (lean, -1). ``FLAT`` sends it straight to the
right instead. All shadows on a page use the same direction; ``shadow_shapes.py sun <deck>`` checks that.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path
from typing import Iterable, Sequence
from xml.etree import ElementTree as ET

Point = tuple[float, float]
Ring = list[Point]
PAGE = (0.0, 0.0, 1280.0, 720.0)
LEAN = 0.45  # how far a shadow moves to the right for every step up the page
FLAT = "flat"  # the low sun: the shadow runs to the right, level with the page


class ShadowError(ValueError):
    """The drawing cannot be made; the message says what to change."""


# ---------------------------------------------------------------- drawings

# --- drawings: begin
SHADOWS: dict[str, str] = {
    "tree": (
        "M-6 0H6 C5 10 6 20 9 28 C12.6 35.2 21.9 41.9 31.8 48.1 C34.5 46.8 38.1 46 42 46 C47.5 46 52.4 47.6 55.3 50 C57.3 49.3 59.6 49 62 49 C68.6 49 74.2 51.5"
        " 76.2 55.1 C76.8 55 77.4 55 78 55 C86.3 55 93 59.5 93 65 C93 66.7 92.4 68.3 91.2 69.7 C93.6 71.7 95 74.2 95 77 C95 82.1 90.3 86.3 84 87.6 C83.6 94 "
        "76.6 99 68 99 C67.2 99 66.3 99 65.5 98.9 C62.9 103.1 56.9 106 50 106 C48.5 106 47 105.9 45.5 105.6 C42.4 109.4 36.6 112 30 112 C27 112 24.1 111.5 21.6"
        " 110.5 C18.1 112.7 13.3 114 8 114 C2.2 114 -3 112.4 -6.6 109.9 C-8.9 110.6 -11.4 111 -14 111 C-21 111 -27.1 108.1 -30 103.9 C-30.7 104 -31.3 104 -32 "
        "104 C-39.5 104 -45.8 100.1 -47.5 94.9 C-55.1 94.4 -61 89.7 -61 84 C-61 83.6 -61 83.1 -60.9 82.7 C-65.1 81 -68 77.7 -68 74 C-68 71 -66.1 68.3 -63.2 "
        "66.4 C-63.7 65.4 -64 64.2 -64 63 C-64 57.5 -57.7 53 -50 53 C-48 53 -46.1 53.3 -44.3 53.9 C-41.6 51.5 -37.1 50 -32 50 C-30.9 50 -29.8 50.1 -28.8 50.2 "
        "C-17.5 41.9 -9.6 34.8 -7 27 C-5 20 -4 10 -6 0Z M-18.7 52.5 C-17.2 52.2 -15.6 52 -14 52 C-7.8 52 -2.6 54.3 -0.7 57.5 C-0 50.7 -0.1 45.4 -1 40 C-4.8 43 "
        "-11.4 47.2 -18.7 52.5Z M6.7 51 C9.1 49 12.7 47.6 17 47.2 C13.7 44.7 11 42.3 9 40 C7.8 43.5 7 47.1 6.7 51Z"
    ),
    "flame": (
        "M-22 0 C-44 14 -48 40 -33 58 C-32 50 -29 46 -25 43 C-29 68 -14 86 5 104 C2 87 10 77 18 67 C22 61 25 56 24 48 C29 52 31 58 31 66 C46 48 46 16 22 0H-22Z"
    ),
    "boat": (
        "M-4.5 100V27H57 C52 60 26 86 -4.5 100Z M-46 20 C-43 10 -33 2 -19 0H20 C38 1 50 9 56 20H-6.4V104H-10V20Z M-12.5 90 C-26 72 -36 50 -42 27H-12.5Z"
    ),
    "queen": (
        "M-21 0H21V6H18 C17 13 13 14 11.5 17H10.5 C7.1 29.7 6 43.3 5.5 57H9.5V60.6H7.4V63.4H6.1 C7.1 70.1 10 76 12.9 81.8 C13.1 81.7 13.2 81.7 13.4 81.7 C14.3 "
        "81.7 15.1 82.5 15.1 83.4 C15.1 84.3 14.3 85.1 13.4 85.1 C12.5 85.1 11.7 84.3 11.7 83.4 C11.7 82.7 12.1 82.1 12.7 81.9 L7 79 L4.6 86 L0 80 L-4.6 86 L-7"
        " 79 L-12.7 81.9 C-12.1 82.1 -11.7 82.7 -11.7 83.4 C-11.7 84.3 -12.5 85.1 -13.4 85.1 C-14.3 85.1 -15.1 84.3 -15.1 83.4 C-15.1 82.5 -14.3 81.7 -13.4 "
        "81.7 C-13.2 81.7 -13.1 81.7 -12.9 81.8 C-10 76 -7.1 70.1 -6.1 63.4H-7.4V60.6H-9.5V57H-5.5 C-6 43.3 -7.1 29.7 -10.5 17H-11.5 C-13 14 -17 13 -18 6H-21Z "
        "M3.1 86.5 C3.1 88.2 1.7 89.6 0 89.6 C-1.7 89.6 -3.1 88.2 -3.1 86.5 C-3.1 84.8 -1.7 83.4 0 83.4 C1.7 83.4 3.1 84.8 3.1 86.5Z M-3.3 87.6 C-3.3 88.5 -4 "
        "89.2 -4.9 89.2 C-5.8 89.2 -6.5 88.5 -6.5 87.6 C-6.5 86.7 -5.8 86 -4.9 86 C-4 86 -3.3 86.7 -3.3 87.6Z M6.5 87.6 C6.5 88.5 5.8 89.2 4.9 89.2 C4 89.2 3.3"
        " 88.5 3.3 87.6 C3.3 86.7 4 86 4.9 86 C5.8 86 6.5 86.7 6.5 87.6Z"
    ),
    "mountain": (
        "M-92 0H96 L60 38 L52 34 L27 65 L20 62 L2.8 86.8V94 L18 99 L2.8 104H1.2V86.9 L-4 80 L-12 84 L-50 30 L-58 34Z"
    ),
    "plane": (
        "M-95.9 27.2 -122 21V17 L-95.2 20.9 C-92.2 12.8 -81.8 9.8 -70 9H-20.3 L-52 -14H-34 L5 2.6 C5.5 -0.2 11.1 -2.5 18 -2.5 C25.2 -2.5 31 -0 31 3 C31 5.9 "
        "25.6 8.3 18.7 8.5 L19.9 9H66 C88 9 100 15 102 21 C100 29 88 36 70 36H-58 L-98 76H-118 L-94.4 30.7 C-95.2 29.7 -95.7 28.6 -95.9 27.2Z"
    ),
    "key": (
        "M-7 0H7V4H19V12H7V17H15V24H7V62.8 C18 65.4 26 73.9 26 84 C26 96.2 14.4 106 0 106 C-14.4 106 -26 96.2 -26 84 C-26 73.9 -18 65.4 -7 62.8Z M9 88 C9 83.9 "
        "5 80.5 0 80.5 C-5 80.5 -9 83.9 -9 88 C-9 92.1 -5 95.5 0 95.5 C5 95.5 9 92.1 9 88Z"
    ),
    "walker": (
        "M-2 88 C-4.8 87.5 -6.9 86.2 -8.5 84.1 C-8.9 83.8 -9.2 83.4 -9.4 83 L-10.1 82.1 L-11.5 80.2 L-13.2 78 L-15 75.5 L-16.8 72.8 L-18.5 70.1 L-19.9 67.5 "
        "L-21 64.8 L-21.9 62 L-22.6 59.2 L-23.2 56.5 L-23.6 54.1 L-24 52.1 L-24.2 50.6 L-24.2 50.6 C-24.3 50.4 -24.3 50.2 -24.3 50 C-24.3 48.7 -23.3 47.7 -22 "
        "47.7 C-20.9 47.7 -20 48.4 -19.8 49.4 L-19.8 49.4 L-19.2 50.8 L-18.6 52.8 L-17.9 55.1 L-17.1 57.6 L-16.1 60.1 L-15.1 62.4 L-14.1 64.5 L-12.8 66.5 "
        "L-12.8 66.5 C-13.9 57.1 -15.6 47.9 -18 40 C-15.8 38.9 -13.1 38.2 -10.2 37.8 L-10.3 36.8 L-11.1 33.8 L-12.3 30.9 L-14.1 27.6 L-16.1 24.3 L-18.2 21.1 "
        "L-20.3 18.1 L-21.5 16.3 L-23.6 16 C-26.6 11.5 -26 7 -24 4.4 C-21.4 1 -17 0 -11.5 0 C-9 0 -9 2.6 -11 4.4 C-13.7 6.7 -15.2 9.5 -16 13.4 L-15.2 14.1 "
        "L-12.8 16.8 L-10.1 19.9 L-7.4 23.2 L-5 26.7 L-2.9 30.2 L-1.2 34 L0 37.7 C1.3 37.8 2.6 38 3.9 38.2 L4.5 37 L6.2 33.2 L7.7 29.7 L8.9 26.2 L10 22.3 L11.1"
        " 18.3 L12.1 14.4 L12.4 12.8 L12.6 2 C12.6 0.5 13 0 14 0H28 C30.5 0 30 3.6 27.4 4.4 C23.7 5.5 20.7 8 19.2 12.7 L18.9 15.6 L18.4 19.7 L17.8 24 L17.1 "
        "28.2 L16.3 32.3 L15.3 36.4 L13.9 40.7 L13.9 40.9 C13.9 41 14 41 14 41 C14 45.5 14.1 49.9 14.2 54.1 C14.3 57.5 14.4 60.7 14.4 63.9 L14.8 63.5 L16.9 "
        "62.2 L19.2 61.2 L21.3 60.6 L23.3 60.2 L25.1 60 L26.4 59.9 L27.4 59.8 C27.6 59.7 27.8 59.7 28 59.7 C29.3 59.7 30.3 60.7 30.3 62 C30.3 63.1 29.6 64 28.6"
        " 64.2 L27.5 64.7 L26.1 65.1 L24.6 65.6 L23 66.1 L21.5 66.8 L20.2 67.6 L19.2 68.4 L18.2 69.7 L16.9 71.6 L15.6 73.9 L14.3 76.3 L13.8 77.4 C12.8 83.1 "
        "10.1 86.5 6.7 87.6 L6.9 88.5 L7.2 90 L7.5 91.3 L7.7 92.4 C11.6 92.9 14.6 96.5 14.6 101 C14.6 105.7 11.2 109.6 7 109.6 C2.8 109.6 -0.6 105.7 -0.6 101 "
        "C-0.6 98.4 0.4 96.1 2 94.5 L1.9 93.9 L1.5 92.8 L1.2 91.5 L0.8 90.1 L0.4 88.7 L0.2 88Z"
    ),
    "scooter": (
        "M-22 12 C-22 13.8 -22.4 15.5 -23.1 17H-6 C0 17 4 12 10 12H24V16.7 L30 18.7 C28.7 16.8 28 14.5 28 12 C28 5.4 33.4 0 40 0 C46.6 0 52 5.4 52 12 C52 18.6 "
        "46.6 24 40 24 C39.9 24 39.7 24 39.6 24 L34.4 46.5 C36 46.9 37.1 48.3 37.1 50 C37.1 52 35.5 53.6 33.5 53.6 C33.3 53.6 33.1 53.6 32.8 53.5 L31.9 57.5 "
        "L32.5 57.4 C32.6 57.3 32.8 57.3 33 57.3 C33.9 57.3 34.7 58.1 34.7 59 C34.7 59.8 34.2 60.4 33.5 60.6 L30.8 61.4 C30.4 62 29.7 62.3 29 62.3 C28.8 62.3 "
        "28.5 62.3 28.3 62.2 L23.5 63.6 C23.4 63.7 23.2 63.7 23 63.7 C22.1 63.7 21.3 62.9 21.3 62 C21.3 62 21.3 61.9 21.3 61.9 L11 57.5 L8.2 61.7 L9 67 C8.7 "
        "68.7 7.8 70.1 6.7 71.1 L8.7 75.8 C8.9 76.1 9 76.6 9 77 C9 77.5 8.9 78.1 8.6 78.5 L10 82 L18 83 C19 88 17 94 10 96 C4 98 -4 94 -3 84 L0 78 L3 77.6 L0.9"
        " 72.7 C-0 72.6 -1 72.4 -2 72 C-9 66 -12 54 -12 40H-44 C-50 40 -52 32 -50 25 C-50 21.4 -47.8 19.2 -44.3 18.1 C-45.4 16.3 -46 14.2 -46 12 C-46 5.4 -40.6"
        " 0 -34 0 C-27.4 0 -22 5.4 -22 12Z M-76 43H-14V89H-76Z M25 57.4 C25.8 57.7 26.4 58.3 26.7 59.1 L26.9 59.1 L28.3 52.6 L25 52 C26.9 40.9 27 28 23 18.2 "
        "L22 18.4 C22.3 18.9 22.5 19.4 22.5 20 C22.5 21.4 21.4 22.5 20 22.5H16.8 L17.8 41.8 C17.8 41.9 17.8 41.9 17.8 42 C17.8 44 16.3 45.6 14.4 45.8 L6.1 46.8"
        " L7.1 53.4 L7.6 52.5 C8.1 51.7 9 51.2 10 51.2 C10.4 51.2 10.8 51.3 11.2 51.5Z M-27.6 12 C-27.6 8.5 -30.5 5.6 -34 5.6 C-37.5 5.6 -40.4 8.5 -40.4 12 "
        "C-40.4 14 -39.4 15.9 -37.9 17 C-37.3 17 -36.7 17 -36 17H-30 C-28.5 15.8 -27.6 14 -27.6 12Z M9.2 22.2 C9.2 22.2 9.2 22.2 9.2 22.1 C5.7 27.6 3.3 38.1 -6"
        " 40H-0.6 L10 38.7Z M46.4 12 C46.4 8.5 43.5 5.6 40 5.6 C36.5 5.6 33.6 8.5 33.6 12 C33.6 14.2 34.7 16.2 36.4 17.3 L37.3 13.4 C37.1 13 37 12.5 37 12 C37 "
        "10.3 38.3 9 40 9 C41.7 9 43 10.3 43 12 C43 13 42.5 13.8 41.8 14.4 L40.9 18.3 C44 17.9 46.4 15.2 46.4 12Z M-31 12 C-31 13.7 -32.3 15 -34 15 C-35.7 15 "
        "-37 13.7 -37 12 C-37 10.3 -35.7 9 -34 9 C-32.3 9 -31 10.3 -31 12Z M34.5 22.6 C34.6 23.3 34.6 24.1 34.7 24.8 L35.1 23 C34.9 22.9 34.7 22.8 34.5 22.6Z"
    ),
    "cup": (
        "M-15 0H15 L20.5 74H19V76H23V83H19 L17.5 92H-17.5 L-19 83H-23V76H-19V74H-20.5Z"
    ),
    "drink": (
        "M-25 0H25 L33 70H-33Z M-33 79H33 C31.4 94.5 19.8 101.3 8 103.3 L11.9 122.3 L24.6 125.9 C25.5 126.1 26.2 127 26.2 128 C26.2 129.2 25.2 130.2 24 130.2 "
        "C23.8 130.2 23.6 130.2 23.3 130.1 L9.4 126.1 C8.6 125.9 8 125.2 7.8 124.4 L3.6 103.9 C2.4 104 1.2 104 0 104 C-14 104 -31 98 -33 79Z M-37 "
        "72.5H37V77.5H-37Z"
    ),
    "tag": (
        "M-30 6Q-30 0 -24 0H24Q30 0 30 6V66 L12 88 C10 90 8 91 5 91H-0.7 L-0.8 91.9 L6.8 107.1 L20.3 110.9 C20.8 111.1 21.1 111.5 21.1 112 C21.1 112.6 20.6 "
        "113.1 20 113.1 C19.9 113.1 19.8 113.1 19.7 113.1 L5.7 109.1 C5.4 109 5.1 108.8 5 108.5 L-3 92.5 C-3.1 92.4 -3.1 92.2 -3.1 92 C-3.1 91.9 -3.1 91.8 -3.1"
        " 91.7 L-2.9 91H-5 C-8 91 -10 90 -12 88 L-30 66Z M5.4 76 C5.4 73 3 70.6 0 70.6 C-3 70.6 -5.4 73 -5.4 76 C-5.4 79 -3 81.4 0 81.4 C3 81.4 5.4 79 5.4 76Z"
    ),
    "shop": (
        "M-50 0H14V38H38V0H50V51.3 C53.1 51.7 56 53.9 56 58 L50 78H-50 L-56 58 C-56 53.9 -53.1 51.7 -50 51.3Z M-44 81H44V111H-44Z M-41 11V38H5V11Z M43 "
        "54.3V47H-43V54.3 C-42.7 54.8 -42.4 55.3 -42.3 55.9 L-42.1 56.8 C-42 57.2 -42 57.6 -42 58 C-42 57.8 -42 57.5 -42 57.3 L-38.1 75H-36.9 L-41.2 54.6 "
        "C-38.6 49.9 -30.6 50.1 -28.5 55.2 L-25.6 75H-24.4 L-27.2 54.7 C-24.7 50 -16.9 50.1 -14.6 55 L-13.1 75H-11.9 L-13.3 54.7 C-10.8 50.1 -3.1 50.1 -0.7 "
        "54.8 L-0.6 75H0.6 L0.7 54.8 C3.1 50.1 10.8 50.1 13.3 54.7 L11.9 75H13.1 L14.6 55 C16.9 50.1 24.7 50 27.2 54.7 L24.4 75H25.6 L28.5 55.2 C30.6 50.1 38.6"
        " 49.9 41.2 54.6 L36.9 75H38.1 L42 57.3 C42 57.5 42 57.8 42 58 C42 57.6 42 57.2 42.1 56.8 L42.3 55.9 C42.4 55.3 42.7 54.8 43 54.3Z"
    ),
    "tree_swing": (
        "M-6 0H6 C5 10 6 20 9 28 C12.6 35.2 21.9 41.9 31.8 48.1 C34.5 46.8 38.1 46 42 46 C47.5 46 52.4 47.6 55.3 50 C55.5 49.9 55.8 49.8 56 49.7V33.7 C55.8 "
        "33.6 55.7 33.3 55.7 33 C55.7 32.9 55.7 32.8 55.7 32.8 L56 31.4V15.6H55V13.6H62.1 L62 9 L62 9 L62 9 L61.8 4.1 L61.1 4 C60.6 3.9 60.2 3.5 60.2 3 C60.2 "
        "2.4 60.6 2 61.2 2 C61.2 2 61.3 2 61.3 2 L63.1 2.2 C63.4 2.2 63.7 2.4 63.9 2.7 C64.1 2.9 64.2 3.2 64.2 3.6 L64.4 8.9 C64.4 9 64.4 9 64.4 9 L64.4 9 "
        "L64.6 13.6H67.4 L67.6 9 L67.6 9 C67.6 9 67.6 9 67.6 8.9 L67.8 3.6 C67.8 3.2 67.9 2.9 68.1 2.7 C68.3 2.4 68.6 2.2 68.9 2.2 L70.7 2 C70.7 2 70.8 2 70.8 "
        "2 C71.4 2 71.8 2.4 71.8 3 C71.8 3.5 71.4 3.9 70.9 4 L70.2 4.1 L70 9Q70 9 70 9 L69.9 13.6H77V15.6H75.9V31.4 L76.3 32.8 C76.3 32.8 76.3 32.9 76.3 33 "
        "C76.3 33.3 76.2 33.6 75.9 33.7V54.7 C76 54.8 76.1 54.9 76.2 55.1 C76.8 55 77.4 55 78 55 C86.3 55 93 59.5 93 65 C93 66.7 92.4 68.3 91.2 69.7 C93.6 71.7"
        " 95 74.2 95 77 C95 82.1 90.3 86.3 84 87.6 C83.6 94 76.6 99 68 99 C67.2 99 66.3 99 65.5 98.9 C62.9 103.1 56.9 106 50 106 C48.5 106 47 105.9 45.5 105.6 "
        "C42.4 109.4 36.6 112 30 112 C27 112 24.1 111.5 21.6 110.5 C18.1 112.7 13.3 114 8 114 C2.2 114 -3 112.4 -6.6 109.9 C-8.9 110.6 -11.4 111 -14 111 C-21 "
        "111 -27.1 108.1 -30 103.9 C-30.7 104 -31.3 104 -32 104 C-39.5 104 -45.8 100.1 -47.5 94.9 C-55.1 94.4 -61 89.7 -61 84 C-61 83.6 -61 83.1 -60.9 82.7 "
        "C-65.1 81 -68 77.7 -68 74 C-68 71 -66.1 68.3 -63.2 66.4 C-63.7 65.4 -64 64.2 -64 63 C-64 57.5 -57.7 53 -50 53 C-48 53 -46.1 53.3 -44.3 53.9 C-41.6 "
        "51.5 -37.1 50 -32 50 C-30.9 50 -29.8 50.1 -28.8 50.2 C-17.5 41.9 -9.6 34.8 -7 27 C-5 20 -4 10 -6 0Z M57 49.5 C58.5 49.2 60.2 49 62 49 C67.6 49 72.5 "
        "50.8 75.1 53.6V33.7 C74.9 33.6 74.7 33.4 74.7 33.2 L73.2 27.9 L70.7 31.5 C70.5 31.7 70.3 31.9 70 31.9 C70 31.9 70 31.8 69.9 31.8 C69.2 32.3 68.3 32.6 "
        "67.4 32.8V34.1 C69 34.7 70.2 36.4 70.3 38.3 C70.7 38 71.1 37.9 71.6 37.9 C72.8 37.9 73.7 38.7 73.7 39.6 C73.7 40.5 72.8 41.3 71.6 41.3 C70.8 41.3 70.2"
        " 41 69.8 40.5 C69.1 41.9 67.7 42.9 66 42.9 C64.3 42.9 62.9 41.9 62.2 40.5 C61.8 41 61.2 41.3 60.4 41.3 C59.2 41.3 58.3 40.5 58.3 39.6 C58.3 38.7 59.2 "
        "37.9 60.4 37.9 C60.9 37.9 61.3 38 61.7 38.3 C61.8 36.4 63 34.7 64.6 34.1V32.8 C63.7 32.6 62.8 32.3 62.1 31.8 C62 31.8 62 31.9 62 31.9 C61.7 31.9 61.5 "
        "31.7 61.3 31.5 L58.8 27.9 L57.3 33.2 C57.3 33.4 57.1 33.6 57 33.7V49.5Z M-18.7 52.5 C-17.2 52.2 -15.6 52 -14 52 C-7.8 52 -2.6 54.3 -0.7 57.5 C-0 50.7 "
        "-0.1 45.4 -1 40 C-4.8 43 -11.4 47.2 -18.7 52.5Z M6.7 51 C9.1 49 12.7 47.6 17 47.2 C13.7 44.7 11 42.3 9 40 C7.8 43.5 7 47.1 6.7 51Z M75.1 "
        "28.1V15.6H70.5 C71.1 20.5 71.2 24.9 71 28.2 L72.9 25.5 C73.1 25.3 73.3 25.1 73.6 25.1 C74 25.1 74.3 25.4 74.4 25.8Z M57.6 25.8 C57.7 25.4 58 25.1 58.4"
        " 25.1 C58.7 25.1 58.9 25.3 59.1 25.5 L61 28.2 C60.8 24.9 60.9 20.5 61.5 15.6H57V28.1Z"
    ),
}

THINGS: dict[str, tuple[tuple[str, str], ...]] = {
    "seedling": (
        ("light", (
            "M-24 0H24 L31 42H-31 L-24 0Z"
        )),
        ("side", (
            "M6 0H24 L31 42H10 L6 0Z"
        )),
        ("light", (
            "M-36 38H36V53H-36V38Z"
        )),
        ("side", (
            "M12 38H36V53H12V38Z"
        )),
        ("light", (
            "M-3 53H3 C3 68 3 80 4 92H-1 C-1 92 -1 91.9 -1 91.9 C-12.7 112.4 -34.8 115.4 -48 106 C-42.2 90.6 -21.6 82.6 -1.4 87.4 C-2.2 77.3 -3 67.8 -3 53Z"
        )),
        ("side", (
            "M1 88 C8 118 32 130 52 122 C48 100 26 86 1 88Z"
        )),
    ),
    "coins": (
        ("side", (
            "M-50 11 C-50 -3.7 50 -3.7 50 11V27H-50V11Z"
        )),
        ("line", (
            "M-50 18 C-50 3.3 50 3.3 50 18V20 C50 5.3 -50 5.3 -50 20Z"
        )),
        ("light", (
            "M50 27 C50 33.1 27.6 38 0 38 C-27.6 38 -50 33.1 -50 27 C-50 20.9 -27.6 16 0 16 C27.6 16 50 20.9 50 27Z"
        )),
        ("line", (
            "M41 27 C41 31.9 22.6 35.8 0 35.8 C-22.6 35.8 -41 31.9 -41 27 C-41 22.1 -22.6 18.2 0 18.2 C22.6 18.2 41 22.1 41 27Z M37.5 27 C37.5 22.8 20.7 19.4 0 "
            "19.4 C-20.7 19.4 -37.5 22.8 -37.5 27 C-37.5 29.9 -29.5 32.4 -17.7 33.7 L-5 "
            "27.7V27.4H-16.2V25.6H-5V23.8H-16.2V22H-5V19.8H5V22H16.2V23.8H5V25.6H16.2V27.4H5V27.7 L17.7 33.7 C29.5 32.4 37.5 29.9 37.5 27Z M-11.9 34.2 C-8.2 34.5 "
            "-4.2 34.6 0 34.6 C4.2 34.6 8.2 34.5 11.9 34.2H10 L0 29.5 L-10 34.2H-11.9Z"
        )),
    ),
    "log": (
        ("side", (
            "M-50 32H50 C63 32 63 0 50 0H-50V32Z"
        )),
        ("line", (
            "M2 11H44V13.2H2Z M-20 23H14V25.2H-20Z M-22 6.5H-6V8.7H-22Z"
        )),
        ("light", (
            "M-40 16 C-40 24.8 -44.5 32 -50 32 C-55.5 32 -60 24.8 -60 16 C-60 7.2 -55.5 0 -50 0 C-44.5 0 -40 7.2 -40 16Z"
        )),
        ("line", (
            "M-43.2 16 C-43.2 22 -46.2 26.9 -50 26.9 C-53.8 26.9 -56.8 22 -56.8 16 C-56.8 10 -53.8 5.1 -50 5.1 C-46.2 5.1 -43.2 10 -43.2 16Z M-45 16 C-45 11.2 "
            "-47.2 7.4 -50 7.4 C-52.8 7.4 -55 11.2 -55 16 C-55 20.8 -52.8 24.6 -50 24.6 C-47.2 24.6 -45 20.8 -45 16Z M-48 16 C-48 17.9 -48.9 19.5 -50 19.5 C-51.1 "
            "19.5 -52 17.9 -52 16 C-52 14.1 -51.1 12.5 -50 12.5 C-48.9 12.5 -48 14.1 -48 16Z"
        )),
    ),
    "pawn": (
        ("light", (
            "M-26 0H26V9H22 C20 18 14 19 13 24H12 C8.1 33.7 7.1 41.5 6.1 53H14V59H9.3 C13.4 61.9 16 66.6 16 72 C16 80.8 8.8 88 0 88 C-8.8 88 -16 80.8 -16 72 C-16 "
            "66.6 -13.4 61.9 -9.3 59H-14V53H-6.1 C-7.1 41.5 -8.1 33.7 -12 24H-13 C-14 19 -20 18 -22 9H-26Z"
        )),
        ("side", (
            "M4 0H26V9H22 C20 18 14 19 13 24H12 C8.1 33.7 7.1 41.5 6.1 53H14V59H9.3 C13.4 61.9 16 66.6 16 72 C16 79.7 10.6 86.1 3.3 87.7 C8.3 78.4 9.6 69.2 5 60 "
            "C4.6 51.4 4.7 42.9 4.8 34.3 C5 22.9 5.1 11.4 4 0Z"
        )),
    ),
    "book": (
        ("side", (
            "M-60 6 C-40 0 -14 0 0 6 C14 0 40 0 60 6V2 C40 -4 14 -4 0 2 C-14 -4 -40 -4 -60 2V6Z"
        )),
        ("light", (
            "M0 6 C-14 0 -40 0 -60 6 L-50 34 C-34 29 -12 29 0 34V6Z"
        )),
        ("side", (
            "M0 6 C14 0 40 0 60 6 L50 34 C34 29 12 29 0 34V6Z"
        )),
        ("line", (
            "M-46 24 -46.6 22 -8 22.6V24.6Z M8 24.6V22.6 L46.6 22 L46 24Z M-44 17 -44.6 15 -8 15.6V17.6Z M8 17.6V15.6 L44.6 15 L44 17Z"
        )),
    ),
    "paperplane": (
        ("line", (
            "M-18 22 60 56 -2 16 -15 0 -18 22Z"
        )),
        ("light", (
            "M-60 31 60 56 -18 22 -60 31Z"
        )),
        ("side", (
            "M-2 16 60 56 34 3 -2 16Z"
        )),
    ),
    "key": (
        ("light", (
            "M-7 0H2V80.7 C1.4 80.6 0.7 80.5 0 80.5 C-5 80.5 -9 83.9 -9 88 C-9 92.1 -5 95.5 0 95.5 C0.7 95.5 1.4 95.4 2 95.3V105.9 C1.3 106 0.7 106 0 106 C-14.4 "
            "106 -26 96.2 -26 84 C-26 73.9 -18 65.4 -7 62.8Z"
        )),
        ("side", (
            "M9 88 C9 84.4 6 81.4 2 80.7V0H7V4H19V12H7V17H15V24H7V62.8 C18 65.4 26 73.9 26 84 C26 95.6 15.4 105.1 2 105.9V95.3 C6 94.6 9 91.6 9 88Z"
        )),
    ),
    "pencil": (
        ("light", (
            "M-13 0H1V92H-13V0Z"
        )),
        ("side", (
            "M1 0H13V92H1V0Z"
        )),
        ("line", (
            "M-13 0H13V6H-13V0Z"
        )),
        ("light", (
            "M-13 92H13 L0 120 L-13 92Z"
        )),
        ("line", (
            "M-4.6 110H4.6 L0 120 L-4.6 110Z"
        )),
    ),
    "cup": (
        ("light", (
            "M-15 0H15 L20.5 74H-20.5 L-15 0Z"
        )),
        ("side", (
            "M6 0H15 L20.5 74H9 L6 0Z"
        )),
        ("line", (
            "M-17.6 24H17.6 L19.4 50H-19.4 L-17.6 24Z"
        )),
        ("light", (
            "M-23 76H23V83H19 L17.5 92H-17.5 L-19 83H-23V76Z"
        )),
        ("side", (
            "M9 76H23V83H19 L17.5 92H8 L9 76Z"
        )),
        ("side", (
            "M-20.5 73.4H20.5V76.2H-20.5V73.4Z"
        )),
    ),
    "chair": (
        ("light", (
            "M-22 0H-16V38H18V0H24V38 L30 46H-16V96H-22Z"
        )),
        ("side", (
            "M22 0H26V42H22Z M-18 0H-14V40H-18Z"
        )),
        ("light", (
            "M-22 0H-17V40H24V46H-17V96H-22Z"
        )),
    ),
    "shop": (
        ("light", (
            "M-46 0H46V60H-46V0Z"
        )),
        ("side", (
            "M30 0H46V60H30V0Z"
        )),
        ("line", (
            "M-37 12H1V40H-37Z M10 0H26V40H10Z"
        )),
        ("light", (
            "M-52 52 -46 76H46 L52 52H-52Z"
        )),
        ("side", (
            "M20.8 52H31.2 L27.6 76H18.4Z M41.6 52H52 L46 76H36.8Z M-20.8 52H-10.4 L-9.2 76H-18.4Z M0 76V52H10.4 L9.2 76Z M-41.6 52H-31.2 L-27.6 76H-36.8Z"
        )),
    ),
    "handstamp": (
        ("light", (
            "M-34 0H34V14H26 C24 24 10 26 8 34 C6.5 43.2 8.5 47.7 10.4 52 C11 53.3 11.5 54.6 12 56H11.2 C14.8 58.9 17 63.2 17 68 C17 76.8 9.4 84 0 84 C-9.4 84 -17 "
            "76.8 -17 68 C-17 63.2 -14.8 58.9 -11.2 56H-12 C-11.5 54.6 -11 53.3 -10.4 52 C-8.5 47.7 -6.5 43.2 -8 34 C-10 26 -24 24 -26 14H-34Z"
        )),
        ("side", (
            "M10 0H34V14H26 C24 24 10 26 8 34 C7 46 10 52 14 58 C20 66 16 80 5 82Q11 70 5 58 C3 52 3 46 3 34 C5 26 9 22 10 14Z"
        )),
        ("line", (
            "M-34 0H34V3.5H-34V0Z"
        )),
    ),
}
# --- drawings: end


def rings(d: str, steps: int = 14) -> list[Ring]:
    """A path of absolute M, L, H, V, C, Q and Z as closed lists of points."""
    out: list[Ring] = []
    here: Point = (0.0, 0.0)
    for command, body in re.findall(r"([MLHVCQZ])([^MLHVCQZ]*)", d):
        v = [float(n) for n in re.findall(r"-?\d*\.?\d+", body)]
        if command == "M":
            here = (v[0], v[1])
            out.append([here])
            v = v[2:]
            command = "L"
        if command == "L":
            points = list(zip(v[::2], v[1::2]))
        elif command == "H":
            points = [(x, here[1]) for x in v]
        elif command == "V":
            points = [(here[0], y) for y in v]
        elif command in "CQ":
            points, start = [], here
            size = 6 if command == "C" else 4
            for i in range(0, len(v), size):
                handles = [start, *zip(v[i:i + size:2], v[i + 1:i + size:2])]
                n = len(handles) - 1
                points += [tuple(sum(math.comb(n, k) * (1 - t) ** (n - k) * t ** k * p[a] for k, p in enumerate(handles)) for a in (0, 1)) for t in (s / steps for s in range(1, steps + 1))]
                start = handles[-1]
        else:
            continue
        if points:
            out[-1] += points
            here = points[-1]
    return out


def clip(ring: Sequence[Point], box: tuple[float, float, float, float] = PAGE) -> Ring:
    """The part of a shape inside x0, y0, x1, y1."""
    out = list(ring)
    for axis, limit, sign in ((0, box[0], 1), (0, box[2], -1), (1, box[1], 1), (1, box[3], -1)):
        kept: Ring = []
        for a, b in zip(out, out[1:] + out[:1]):
            da, db = (a[axis] - limit) * sign, (b[axis] - limit) * sign
            if da >= 0:
                kept.append(a)
            if da * db < 0:
                k = da / (da - db)
                kept.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
        out = kept
    return out


def box_of(shape: Iterable[Ring]) -> tuple[float, float, float, float]:
    points = [p for ring in shape for p in ring]
    return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


def path(shape: Iterable[Ring], page: bool = True) -> str:
    """One path; use it with ``fill-rule="evenodd"`` when the shape has holes."""
    cut = [clip(ring) if page else ring for ring in shape]
    number = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")  # noqa: E731
    return "".join("M" + "L".join(f"{number(x)} {number(y)}" for x, y in ring) + "Z" for ring in cut if len(ring) > 2)


# ---------------------------------------------------------------- the sun


def outline(name: str) -> list[Ring]:
    if name not in SHADOWS:
        raise ShadowError(f"没有叫「{name}」的影子；可用：{'、'.join(SHADOWS)}")
    return rings(SHADOWS[name])


def cast(shape: Iterable[Ring], foot: Point, size: float, lean: float | str = LEAN, stretch: float = 1.0) -> list[Ring]:
    """Lay an upright outline on the ground. ``size`` scales it, ``stretch`` makes only the length longer."""
    fx, fy = foot
    if lean == FLAT:
        return [[(fx + y * size * stretch, fy + x * size) for x, y in ring] for ring in shape]
    return [[(fx + x * size + y * size * stretch * float(lean), fy - y * size * stretch) for x, y in ring] for ring in shape]


def stand(name: str, foot: Point, size: float) -> list[tuple[str, list[Ring]]]:
    """A small thing seen from the front, as (tone, shape) from back to front; tones are light, side and line."""
    if name not in THINGS:
        raise ShadowError(f"没有叫「{name}」的物件；可用：{'、'.join(THINGS)}")
    return [(tone, [[(foot[0] + x * size, foot[1] - y * size) for x, y in ring] for ring in rings(d)]) for tone, d in THINGS[name]]


def height_of(name: str) -> float:
    return max(box_of(rings(d))[3] for _, d in THINGS[name])


def width_of(name: str) -> float:
    boxes = [box_of(rings(d)) for _, d in THINGS[name]]
    return max(b[2] for b in boxes) - min(b[0] for b in boxes)


def ray(foot: Point, length: float, lean: float | str = LEAN) -> str:
    """The value of ``data-sun``: from the foot to as far as the shadow reaches, ``length`` measured up (or along) the page."""
    x, y = (foot[0] + length, foot[1]) if lean == FLAT else (foot[0] + length * float(lean), foot[1] - length)
    return " ".join(f"{v:.1f}" for v in (*foot, x, y))


# ---------------------------------------------------------------- shadows that are values


def tower(floors: float, wide: float, floor: float, columns: int = 3) -> list[Ring]:
    """A block of flats, one floor for one unit; a part of a floor stays a part. The last rings are the windows."""
    if floors <= 0 or columns < 1:
        raise ShadowError("楼层数要大于 0")
    pane = wide / (columns + 1) * 0.62
    gap = (wide - columns * pane) / (columns + 1)
    out: list[Ring] = [[(-wide / 2, 0), (wide / 2, 0), (wide / 2, floors * floor), (-wide / 2, floors * floor)]]
    for row in range(math.ceil(floors)):
        low, high = (row + 0.3) * floor, (row + 0.76) * floor
        if high > floors * floor:
            break
        for column in range(columns):
            left = -wide / 2 + gap + column * (pane + gap)
            out.append([(left, low), (left + pane, low), (left + pane, high), (left, high)])
    return out


def post(length: float, wide: float) -> list[Ring]:
    return [[(-wide / 2, 0), (wide / 2, 0), (wide / 2, length), (-wide / 2, length)]]


ENDS = ("pencil", "cup", "flat")


def _half(end: str, left: float, thick: float) -> list[tuple[float, float]]:
    """How wide the last part of a long shadow is: (distance from the tip, half the width), from far to near."""
    h = thick / 2
    return {
        "pencil": [(1.15 * thick, h), (0.0, 0.0)],
        "cup": [(0.46 * thick, 0.86 * h), (0.40 * thick, 0.86 * h), (0.40 * thick, h), (0.24 * thick, h), (0.24 * thick, 0.84 * h), (0.0, 0.78 * h)],
        "flat": [(0.0, h)],
    }[end]


def band(foot: Point, values: Sequence[float], unit: float, thick: float, end: str = "flat", gap: float = 5.0) -> list[list[Ring]]:
    """One long shadow on the low sun, cut into stretches: stretch i covers exactly values[i] × unit of it.

    The cuts are ``gap`` wide and centred on the boundary, so the boundaries stay where the numbers put them.
    """
    if end not in ENDS:
        raise ShadowError(f"end 要是 {'、'.join(ENDS)} 之一")
    if not values or any(v <= 0 for v in values):
        raise ShadowError("每一段的数值都要大于 0")
    total = sum(values) * unit
    head = _half(end, total, thick)
    if values[-1] * unit < head[0][0] + gap:
        raise ShadowError(f"最后一段太短，放不下影子的头：至少要 {math.ceil(head[0][0] + gap)}px；把影子改窄或合并几段")
    start = 0.43 * thick if end == "cup" else thick / 2
    x, y = foot
    shapes: list[list[Ring]] = []
    at = 0.0
    for i, value in enumerate(values):
        a, b = at + (gap / 2 if i else 0), at + value * unit - (gap / 2 if i + 1 < len(values) else 0)
        at += value * unit
        if b - a < 4:
            raise ShadowError(f"第 {i + 1} 段只有 {value * unit:.0f}px，画不出来；合并到旁边那段")
        side = [(a, start), (b, start)] if i + 1 < len(values) else [(a, start), *((total - far, half) for far, half in head)]
        shapes.append([[(x + px, y - half) for px, half in side] + [(x + px, y + half) for px, half in reversed(side)]])
    if end == "pencil":  # a thin cut sets the lead apart, so the tip reads as a pencil
        far = 0.36 * thick
        tall = lambda d: d / head[0][0] * head[0][1]  # noqa: E731
        shapes[-1].append([(x + total - far - gap, y - tall(far + gap)), (x + total - far, y - tall(far)), (x + total - far, y + tall(far)), (x + total - far - gap, y + tall(far + gap))])
    return shapes


# ---------------------------------------------------------------- one sun for a page


def sun(svg: str) -> str:
    """"" when every shadow on the page follows one sun, otherwise what is wrong. Reads ``data-sun`` and the drawn paths."""
    found = []
    for element in ET.fromstring(svg).iter():
        mark = element.get("data-sun")
        if mark is None:
            continue
        fx, fy, tx, ty = map(float, mark.split())
        length = math.hypot(tx - fx, ty - fy)
        if length < 1:
            return "有一条影子没有长度"
        found.append(math.degrees(math.atan2(ty - fy, tx - fx)))
        points = [(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+) (-?[\d.]+)", element.get("d") or "")]
        flat = abs(ty - fy) < 0.01
        reach = max(p[0] for p in points) if flat else min(p[1] for p in points)
        tip = min(tx, PAGE[2]) if flat else max(ty, 0.0)
        if abs(reach - tip) > 1.5:
            return f"有一条影子标的长度和画的不一样：标到 {tip:.0f}，画到 {reach:.0f}"
    if found and max(found) - min(found) > 0.6:
        return f"同一页的影子朝了不同方向：{min(found):.0f}° 到 {max(found):.0f}°"
    return ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("sun", help="Check that all shadows on a page follow one sun").add_argument("deck", type=Path)
    args = parser.parse_args(argv)
    pages = sorted((args.deck / "svg_output").glob("*.svg"))
    if not pages:
        print("error: svg_output 里没有页面", file=sys.stderr)
        return 2
    wrong = 0
    for page in pages:
        text = page.read_text(encoding="utf-8")
        problem = sun(text)
        wrong += bool(problem)
        print(f"{page.stem}: {problem or ('同一个光向' if 'data-sun' in text else '没有标 data-sun 的影子')}")
    return 1 if wrong else 0


if __name__ == "__main__":
    import host

    host.use_utf8_stdio()
    raise SystemExit(main())
