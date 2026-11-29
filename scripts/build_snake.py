#!/usr/bin/env python3
"""Generate an animated pixel-farm GitHub contribution SVG using Python stdlib only.

Note on token visibility:
    GitHub's default workflow GITHUB_TOKEN only sees public contributions on
    the GraphQL contributionCalendar, so totalContributions and cell counts can
    differ slightly from your profile page if you have private contributions.
"""

from __future__ import annotations

import argparse
from collections import deque
import heapq
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

SVG_WIDTH = 830
SVG_HEIGHT = 224
TILE = 14
COLS = 53
ROWS = 7
PLOT_X = 44
PLOT_Y = 86
LOOP_SECONDS = 30.0
SWEEP_SECONDS = 26.0

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

# Fixed 26-color farm palette (max 36 allowed)
PALETTE = {
    "K": "#2b1d12",  # 1px dark outline / snake pupil
    "S": "#8a5a32",  # soil base / fence mid
    "F": "#6e4526",  # soil furrow / pumpkin stem / rock shade
    "A": "#a8703d",  # soil speckle / rock light
    "E": "#4e3420",  # soil dark bottom & right edge
    "G": "#7fb83f",  # grass base
    "M": "#5f9a2e",  # grass shade
    "H": "#a3d65a",  # grass light
    "T": "#3f7a24",  # grass tuft / deep shadow
    "D": "#5a2d0c",  # wood dark / UI shadow / bitmap text
    "B": "#b8651b",  # wood mid
    "W": "#e8a64e",  # wood light bevel / petal shade
    "P": "#fde3a7",  # parchment / flower petal
    "Q": "#e2b671",  # parchment shade / rock highlight
    "O": "#e8771c",  # pumpkin base / flower center
    "U": "#f5a33a",  # pumpkin top-left highlight
    "R": "#b04e0f",  # pumpkin shade & ridges
    "Z": "#2f6b26",  # plant & snake dark green
    "V": "#4f9d3a",  # plant & snake body mid green
    "L": "#7cc656",  # plant & snake light green
    "Y": "#e8c547",  # snake diamond / bud yellow
    "N": "#d63a2f",  # snake tongue red
    "C": "#fff7c2",  # snake eye cream / petal highlight
    "I": "#c98a46",  # fence wood light
    "J": "#fff3b0",  # sparkle bright core
    "X": "#ffd84a",  # sparkle gold
}

SPRITES = {
    "SOIL": [
        "SSSSSSSSSSSSSE",
        "SFFFFFFFFFFFFE",
        "SFASSSSSSSSSFE",
        "SFSSSSSSSSSSFE",
        "SFFFFFFFFFFFFE",
        "SFSSSSSSSSSSFE",
        "SFSSSSSSSSASFE",
        "SFFFFFFFFFFFFE",
        "SFSSSSSSSSSSFE",
        "SFSSSSSSSSSSFE",
        "SFFFFFFFFFFFFE",
        "SSSSSSSSSSSSSE",
        "SFFFFFFFFFFFEE",
        "EEEEEEEEEEEEEE",
    ],
    "CROP_1": [
        "..............",
        "..............",
        "..............",
        "..............",
        "..............",
        "..............",
        "..............",
        "..KKKK..KKKK..",
        ".KLVVVKKVZZZK.",
        "..KKKVVZZKKK..",
        ".....KVZK.....",
        ".....KVZK.....",
        "......KK......",
        "..............",
    ],
    "CROP_2": [
        "..............",
        "..............",
        "..............",
        "..............",
        "....KK..KK....",
        "...KLVKKVZK...",
        "....KVVZZK....",
        ".KKKKVVZZKKKK.",
        "KVVVVVVZZVZZZK",
        ".KKKKVVZZKKKK.",
        ".....KVZK.....",
        ".....KVZK.....",
        "......KK......",
        "..............",
    ],
    "CROP_3": [
        "..............",
        "..............",
        ".....KKKK.....",
        "....KXYLLK....",
        "...KKYYVZKK...",
        "....KKVVZK....",
        "..KKKVVZKK....",
        ".KLVVVZZKKKK..",
        "..KKKKVZVVZZK.",
        ".....KVZKKKK..",
        "..KKKVVZK.....",
        ".KLVVVZZK.....",
        "..KKKKKKK.....",
        "..............",
    ],
    "CROP_4": [
        "..............",
        "......KK......",
        ".....KFFKKKK..",
        "..KKKKFFLVZK..",
        ".KUOORFFKKKRK.",
        ".KOOOROOROORK.",
        ".KOOOROOROORK.",
        ".KOOOROOROORK.",
        ".KOOOROOROORK.",
        ".KROOROORORRK.",
        ".KRRRRRRRRRRK.",
        "..KKKKKKKKKK..",
        "..............",
        "..............",
    ],
    "SNAKE_HEAD_1": [
        "..............",
        "..............",
        "...KKKKKK.....",
        "KKKLVVVVVKK...",
        "LVVVVVCCVVVK..",
        "VVVVVVCKVVVVK.",
        "VVVVVVVVVVVVK.",
        "VVVVVVVVVVZZK.",
        "ZZZZZZZZZZZK..",
        "ZZZZZZZZZZK...",
        "KKKKKKKKKK....",
        "..............",
        "..............",
        "..............",
    ],
    "SNAKE_HEAD_2": [
        "..............",
        "..............",
        "...KKKKKK.....",
        "KKKLVVVVVKK...",
        "LVVVVVCCVVVK..",
        "VVVVVVCKVVVVK.",
        "VVVVVVVVVVVVK.",
        "VVVVVVVVVVZZKN",
        "ZZZZZZZZZZZNN.",
        "ZZZZZZZZZZK..N",
        "KKKKKKKKKK....",
        "..............",
        "..............",
        "..............",
    ],
    "SNAKE_BODY_A": [
        "..............",
        "..............",
        "..............",
        "KKKKKKKKKKKKKK",
        "LLLLLLLLLLLLLL",
        "VVVVVVVVVVVVVV",
        "VVVVVVVVVVVVVV",
        "VVVVVVVVVVVVVV",
        "ZZZZZZZZZZZZZZ",
        "ZZZZZZZZZZZZZZ",
        "KKKKKKKKKKKKKK",
        "..............",
        "..............",
        "..............",
    ],
    "SNAKE_BODY_B": [
        "..............",
        "..............",
        "..............",
        "KKKKKKKKKKKKKK",
        "LLLLLLLLLLLLLL",
        "VVVVVVYYVVVVVV",
        "VVVVVYYYYVVVVV",
        "VVVVVYYYYVVVVV",
        "ZZZZZZYYZZZZZZ",
        "ZZZZZZZZZZZZZZ",
        "KKKKKKKKKKKKKK",
        "..............",
        "..............",
        "..............",
    ],
    "SNAKE_TAIL": [
        "..............",
        "..............",
        "..............",
        "......KKKKKKKK",
        "...KKKLLLLLLLL",
        ".KKLLVVVVVVVVV",
        "KLVVVVVVVVVVVV",
        "KVVVVVVVVVVVVV",
        ".KKZZZZZZZZZZZ",
        "...KKKZZZZZZZZ",
        "......KKKKKKKK",
        "..............",
        "..............",
        "..............",
    ],
    "FENCE": [
        "..............",
        ".....KKKK.....",
        "....KWIISK....",
        "....KISSSK....",
        "KKKKKISSSKKKKK",
        "IIIIKISSSKIIII",
        "SSSSKISSSKSSSS",
        "KKKKKISSSKKKKK",
        "....KISSSK....",
        "KKKKKISSSKKKKK",
        "IIIIKISSSKIIII",
        "SSSSKISSSKSSSS",
        "KKKKKISSDKKKKK",
        "....KKKKKK....",
    ],
    "GRASS_A": [
        "GGGGHGGGGGGGGG",
        "GGGGGGGGGGMGGG",
        "GGGGGGGGGGGGGG",
        "GGHGGGGGGGGGGG",
        "GGTGHTGGGGMGGG",
        "GGGGGGGGGGGGGG",
        "GGGGGGGGGGGGGG",
        "GGGGGGGGGGGHGG",
        "GGGGGGGGGGTGGG",
        "GMGGGGGGGGTGGG",
        "GGGGGGGGGGGGGG",
        "GGGGGGGGGGGGGG",
        "GGGGHGGGGGGGGG",
        "GGGGGGGGGGMGGG",
    ],
    "GRASS_B": [
        "GGGGGGGGMGGGGG",
        "GGGGGGGGGGGGGG",
        "GGGGGGGHGGGGGG",
        "GGGGGGTGGGGGGG",
        "GGGGGGHGGGGGGG",
        "GMGGGGGGGGGGGG",
        "GGGGGGGGGGGGGG",
        "GGHGGGGGGGGGGG",
        "GGGGGGGGGGGGGG",
        "GGGGGGGGGGGGHG",
        "GGGTGGHGGGGGGG",
        "GGGTGGGGGGGGMG",
        "GGGGGGGGGGGGGG",
        "GGGGGGGGGGGGGG",
    ],
    "SPARKLE_1": [
        "..............",
        "..............",
        "......KK......",
        ".....KJXK.....",
        "....KKJXKK....",
        "..KKJJJJXXKK..",
        ".KJJJJJJXXXXK.",
        ".KXXXJJXXXXXK.",
        "..KKXXJJXXKK..",
        "....KKXXKK....",
        ".....KXXK.....",
        "......KK......",
        "..............",
        "..............",
    ],
    "SPARKLE_2": [
        "..............",
        "..K........K..",
        ".KJK......KXK.",
        "..K..KKKK..K..",
        "....KJ..XK....",
        "...KJ....XK...",
        "...K......K...",
        "...K......K...",
        "...KX....XK...",
        "....KX..XK....",
        "..K..KKKK..K..",
        ".KXK......KXK.",
        "..K........K..",
        "..............",
    ],
    "DECO_FLOWER": [
        "..............",
        "..............",
        "....KKKKK.....",
        "...KCPPPPK....",
        "..KPPPOPPPK...",
        "...KPWWWPK....",
        "....KKKKK.....",
        ".....KVK......",
        "...KKKVKK.....",
        "..KLVVVKKK....",
        "...KKKVZZK....",
        ".....KZKKK....",
        ".....KKK......",
        "..............",
    ],
    "DECO_ROCK": [
        "..............",
        "..............",
        "..............",
        "..............",
        "..............",
        "....KKKKKK....",
        "...KQAASSSK...",
        "..KAAASSSSFK..",
        ".KAAASSSSFFFK.",
        ".KSSSSSFFFFFK.",
        "..KFFFFFFFFK..",
        "...KKKKKKKK...",
        "..............",
        "..............",
    ],
    "DECO_GRASS": [
        "..............",
        "..............",
        "......K.......",
        ".....KLK......",
        "..K..KVK..K...",
        ".KLK.KVK.KVK..",
        ".KVK.KVK.KVK..",
        ".KVK.KVZKZVK..",
        "..KVZVZZZVK...",
        "..KZZZTZZZK...",
        "...KKKKKKK....",
        "..............",
        "..............",
        "..............",
    ],
}


def build_turn_sprite(side_a: str, cross_a: str, side_b: str, cross_b: str) -> list[str]:
    """Synthesize a clean rounded 14x14 L-elbow matching two orthogonal edge cross-sections."""
    grid = [["."] * 14 for _ in range(14)]

    # Band indices are 3..10 (8px: K, 6 body tones, K).
    # Fill arm extending from side_a to center box [3..10]x[3..10] and center box to side_b.
    def set_band(side: str, cross: str, half: bool = False) -> None:
        rng = range(0, 8) if half and side in ("left", "top") else range(6, 14) if half else range(0, 14)
        for t in rng:
            for k in range(8):
                pos = 3 + k
                ch = cross[k]
                if side in ("left", "right"):
                    x = t if side == "left" else 13 - t
                    grid[pos][x] = ch
                else:
                    y = t if side == "top" else 13 - t
                    grid[y][pos] = ch

    # First draw arms up to outer edge, then cleanly carve curved corner & outline
    for arm_side, cross in ((side_a, cross_a), (side_b, cross_b)):
        x0, x1 = (0, 11) if arm_side == "left" else (3, 14) if arm_side == "right" else (3, 11)
        y0, y1 = (0, 11) if arm_side == "top" else (3, 14) if arm_side == "bottom" else (3, 11)
        if arm_side in ("left", "right"):
            for y in range(3, 11):
                for x in range(x0, x1):
                    grid[y][x] = cross[y - 3]
        else:
            for y in range(y0, y1):
                for x in range(3, 11):
                    grid[y][x] = cross[x - 3]

    # Blend center 8x8 hub [3..10]x[3..10] smoothly along diagonal
    has_left = "left" in (side_a, side_b)
    has_top = "top" in (side_a, side_b)
    ca = cross_a if side_a in ("left", "right") else cross_b
    cb = cross_a if side_a in ("top", "bottom") else cross_b

    for y in range(3, 11):
        for x in range(3, 11):
            dx = (x - 3) if has_left else (10 - x)
            dy = (y - 3) if has_top else (10 - y)
            # Carve outer 1px diagonal corner bevel for rounded pixel bend
            if dx >= 7 and dy >= 7:
                grid[y][x] = "."
                continue
            if (dx == 7 and dy == 6) or (dx == 6 and dy == 7):
                grid[y][x] = "K"
                continue
            grid[y][x] = ca[y - 3] if dy < dx else cb[x - 3]

    # Restore outer elbow border pixels cleanly on the curved rim
    for y in range(3, 11):
        for x in range(3, 11):
            if grid[y][x] in ("L", "V", "Z"):
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if 0 <= nx < 14 and 0 <= ny < 14 and grid[ny][nx] == ".":
                        grid[y][x] = "K"
                        break

    # Guarantee exact boundary match on entry & exit edges
    for side, cross in ((side_a, cross_a), (side_b, cross_b)):
        for k in range(8):
            pos = 3 + k
            if side == "left":
                grid[pos][0] = cross[k]
            elif side == "right":
                grid[pos][13] = cross[k]
            elif side == "top":
                grid[0][pos] = cross[k]
            elif side == "bottom":
                grid[13][pos] = cross[k]

    return ["".join(r) for r in grid]


def dir_deg(d: tuple[int, int]) -> int:
    return {(1, 0): 0, (0, 1): 90, (0, -1): -90, (-1, 0): 180}.get(d, 0)


def cross_for_moving(d: tuple[int, int]) -> str:
    """Exact cross-section across y=3..10 (for horiz) or x=3..10 (for vert) matching rotated Body."""
    # Body at 0deg: y=3..10 is K,L,V,V,V,Z,Z,K.
    # Rotate +90 (down): x=3..10 is reversed K,Z,Z,V,V,V,L,K.
    # Rotate -90 (up): x=3..10 is K,L,V,V,V,Z,Z,K.
    # Rotate 180 (left): y=3..10 is reversed K,Z,Z,V,V,V,L,K.
    if d in ((1, 0), (0, -1)):
        return "KLVVVZZK"
    return "KZZVVVLK"


TURN_SPECS = {
    "TURN_RD": ((1, 0), (0, 1)),
    "TURN_RU": ((1, 0), (0, -1)),
    "TURN_LD": ((-1, 0), (0, 1)),
    "TURN_LU": ((-1, 0), (0, -1)),
    "TURN_DR": ((0, 1), (1, 0)),
    "TURN_DL": ((0, 1), (-1, 0)),
    "TURN_UR": ((0, -1), (1, 0)),
    "TURN_UL": ((0, -1), (-1, 0)),
}


def build_uturn_sprite(open_side: str, cross: str) -> list[str]:
    """Build a crisp rounded 14x14 U-turn cap opening onto open_side (used at 1-tile dead ends)."""
    grid = [["."] * 14 for _ in range(14)]
    # Draw rounded cap protruding 10px into tile from open_side
    if open_side == "left":
        for y in range(3, 11):
            for x in range(0, 10):
                grid[y][x] = cross[y - 3]
        grid[3][9] = grid[10][9] = "."
        grid[3][8] = grid[10][8] = "K"
        for y in range(4, 10):
            grid[y][9] = "K"
    elif open_side == "right":
        for y in range(3, 11):
            for x in range(4, 14):
                grid[y][x] = cross[y - 3]
        grid[3][4] = grid[10][4] = "."
        grid[3][5] = grid[10][5] = "K"
        for y in range(4, 10):
            grid[y][4] = "K"
    elif open_side == "top":
        for y in range(0, 10):
            for x in range(3, 11):
                grid[y][x] = cross[x - 3]
        grid[9][3] = grid[9][10] = "."
        grid[8][3] = grid[8][10] = "K"
        for x in range(4, 10):
            grid[9][x] = "K"
    else:  # bottom
        for y in range(4, 14):
            for x in range(3, 11):
                grid[y][x] = cross[x - 3]
        grid[4][3] = grid[4][10] = "."
        grid[5][3] = grid[5][10] = "K"
        for x in range(4, 10):
            grid[4][x] = "K"
    return ["".join(r) for r in grid]


UTURN_SPECS = {
    "TURN_RL": ((1, 0), (-1, 0)),
    "TURN_LR": ((-1, 0), (1, 0)),
    "TURN_DU": ((0, 1), (0, -1)),
    "TURN_UD": ((0, -1), (0, 1)),
}


def init_turn_sprites() -> None:
    edge_of_back = {(1, 0): "left", (-1, 0): "right", (0, 1): "top", (0, -1): "bottom"}
    edge_of_next = {(1, 0): "right", (-1, 0): "left", (0, 1): "bottom", (0, -1): "top"}
    for tid, (in_d, out_d) in TURN_SPECS.items():
        ea = edge_of_back[in_d]
        ca = cross_for_moving(in_d)
        eb = edge_of_next[out_d]
        cb = cross_for_moving(out_d)
        SPRITES[tid] = build_turn_sprite(ea, ca, eb, cb)
    for tid, (in_d, _) in UTURN_SPECS.items():
        SPRITES[tid] = build_uturn_sprite(edge_of_back[in_d], cross_for_moving(in_d))


init_turn_sprites()

FONT_5X7 = {
    " ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
    ",": [".....", ".....", ".....", ".....", ".....", "..##.", "..##."],
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"],
    "3": [".###.", "#...#", "....#", "..##.", "....#", "#...#", ".###."],
    "4": ["#...#", "#...#", "#...#", "#####", "....#", "....#", "....#"],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "####.", "#...#", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "...#.", ".##.."],
    "a": [".....", ".....", ".###.", "....#", ".####", "#...#", ".####"],
    "b": ["#....", "#....", "####.", "#...#", "#...#", "#...#", "####."],
    "c": [".....", ".....", ".###.", "#....", "#....", "#....", ".###."],
    "d": ["....#", "....#", ".####", "#...#", "#...#", "#...#", ".####"],
    "e": [".....", ".....", ".###.", "#...#", "#####", "#....", ".###."],
    "f": ["..##.", ".#...", "####.", ".#...", ".#...", ".#...", ".#..."],
    "g": [".....", ".....", ".####", "#...#", ".####", "....#", ".###."],
    "h": ["#....", "#....", "####.", "#...#", "#...#", "#...#", "#...#"],
    "i": ["..#..", ".....", ".##..", "..#..", "..#..", "..#..", ".###."],
    "j": ["...#.", ".....", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "k": ["#....", "#....", "#..#.", "#.#..", "##...", "#.#..", "#..#."],
    "l": [".##..", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "m": [".....", ".....", "##.#.", "#.#.#", "#.#.#", "#...#", "#...#"],
    "n": [".....", ".....", "####.", "#...#", "#...#", "#...#", "#...#"],
    "o": [".....", ".....", ".###.", "#...#", "#...#", "#...#", ".###."],
    "p": [".....", ".....", "####.", "#...#", "####.", "#....", "#...."],
    "q": [".....", ".....", ".####", "#...#", ".####", "....#", "....#"],
    "r": [".....", ".....", "#.##.", "##...", "#....", "#....", "#...."],
    "s": [".....", ".....", ".####", "#....", ".###.", "....#", "####."],
    "t": [".#...", ".#...", "####.", ".#...", ".#...", ".#..#", "..##."],
    "u": [".....", ".....", "#...#", "#...#", "#...#", "#...#", ".####"],
    "v": [".....", ".....", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "w": [".....", ".....", "#...#", "#...#", "#.#.#", "#.#.#", ".#.#."],
    "x": [".....", ".....", "#...#", ".#.#.", "..#..", ".#.#.", "#...#"],
    "y": [".....", ".....", "#...#", "#...#", ".####", "....#", ".###."],
    "z": [".....", ".....", "#####", "...#.", "..#..", ".#...", "#####"],
}


def merge_grid_to_paths(grid: list[str]) -> str:
    """Merge adjacent matching pixels into minimal orthogonal SVG path subpaths per color."""
    h, w = len(grid), len(grid[0])
    out = []
    for ch_key in sorted(set("".join(grid)) - {"."}):
        rects = []
        active: dict[tuple[int, int], tuple[int, int]] = {}
        for y in range(h):
            runs = []
            x = 0
            while x < w:
                if grid[y][x] == ch_key:
                    x0 = x
                    while x < w and grid[y][x] == ch_key:
                        x += 1
                    runs.append((x0, x - x0))
                else:
                    x += 1
            next_active: dict[tuple[int, int], tuple[int, int]] = {}
            for r in runs:
                if r in active:
                    ys, rh = active.pop(r)
                    next_active[r] = (ys, rh + 1)
                else:
                    next_active[r] = (y, 1)
            for (rx, rw), (ys, rh) in active.items():
                rects.append((rx, ys, rw, rh))
            active = next_active
        for (rx, rw), (ys, rh) in active.items():
            rects.append((rx, ys, rw, rh))
        d = "".join(f"M{rx} {ry}h{rw}v{rh}h-{rw}z" for rx, ry, rw, rh in rects)
        out.append(f'<path fill="{PALETTE[ch_key]}" d="{d}"/>')
    return "".join(out)


def render_bitmap_text(text: str, ox: int, oy: int, scale: int = 4) -> str:
    """Render string as merged dark-brown (#5a2d0c) bitmap rect subpaths."""
    width = max(1, len(text) * 6 - 1)
    rows = [["."] * width for _ in range(7)]
    for idx, ch in enumerate(text):
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        gx0 = idx * 6
        for gy, row in enumerate(glyph):
            for gx, pix in enumerate(row):
                if pix == "#":
                    rows[gy][gx0 + gx] = "#"

    rects = []
    active: dict[tuple[int, int], tuple[int, int]] = {}
    for y in range(7):
        runs = []
        x = 0
        while x < width:
            if rows[y][x] == "#":
                x0 = x
                while x < width and rows[y][x] == "#":
                    x += 1
                runs.append((x0, x - x0))
            else:
                x += 1
        next_active: dict[tuple[int, int], tuple[int, int]] = {}
        for r in runs:
            if r in active:
                ys, rh = active.pop(r)
                next_active[r] = (ys, rh + 1)
            else:
                next_active[r] = (y, 1)
        for (rx, rw), (ys, rh) in active.items():
            rects.append((rx, ys, rw, rh))
        active = next_active
    for (rx, rw), (ys, rh) in active.items():
        rects.append((rx, ys, rw, rh))

    d = "".join(
        f"M{ox + rx * scale} {oy + ry * scale}h{rw * scale}v{rh * scale}h-{rw * scale}z"
        for rx, ry, rw, rh in rects
    )
    return f'<path fill="#5a2d0c" d="{d}"/>'


def notched_panel(
    x: int,
    y: int,
    w: int,
    h: int,
    outer: str = "#2b1d12",
    mid: str = "#b8651b",
    bevel: str = "#e8a64e",
    inner: str = "#2b1d12",
    fill: str = "#fde3a7",
) -> str:
    """Chunky pixel-notched UI border drawn strictly with crisp integer rects."""
    return "".join(
        [
            f'<rect x="{x+2}" y="{y}" width="{w-4}" height="{h}" fill="{outer}"/>',
            f'<rect x="{x}" y="{y+2}" width="{w}" height="{h-4}" fill="{outer}"/>',
            f'<rect x="{x+1}" y="{y+1}" width="{w-2}" height="{h-2}" fill="{outer}"/>',
            f'<rect x="{x+2}" y="{y+1}" width="{w-4}" height="{h-2}" fill="{mid}"/>',
            f'<rect x="{x+1}" y="{y+2}" width="{w-2}" height="{h-4}" fill="{mid}"/>',
            f'<rect x="{x+3}" y="{y+1}" width="1" height="1" fill="{bevel}"/>',
            f'<rect x="{x+4}" y="{y+4}" width="{w-8}" height="{h-8}" fill="{bevel}"/>',
            f'<rect x="{x+5}" y="{y+5}" width="{w-10}" height="{h-10}" fill="{inner}"/>',
            f'<rect x="{x+6}" y="{y+6}" width="{w-12}" height="{h-12}" fill="{fill}"/>',
        ]
    )


def sample_calendar() -> tuple[int, list[list[int | None]]]:
    """Deterministic 53x7 sample year showing blanks + all 5 growth stages."""
    grid: list[list[int | None]] = []
    total = 0
    for c in range(COLS):
        col: list[int | None] = []
        for r in range(ROWS):
            if c == 0 and r < 3:
                col.append(None)
                continue
            if c == COLS - 1 and r > 3:
                col.append(None)
                continue
            h = (c * 17 + r * 31 + (c // 4) * 13 + (c % 5) * 7) % 23
            if h < 6:
                lvl, cnt = 0, 0
            elif h < 12:
                lvl, cnt = 1, 1
            elif h < 16:
                lvl, cnt = 2, 3
            elif h < 20:
                lvl, cnt = 3, 6
            else:
                lvl, cnt = 4, 10
            if 10 <= c <= 14 and 1 <= r <= 5 and (c + r) % 2 == 0:
                lvl, cnt = 4, 11
            if 36 <= c <= 41 and 1 <= r <= 4:
                lvl = min(4, max(lvl, 3 + ((c + r) % 2)))
                cnt = max(cnt, 7)
            total += cnt
            col.append(lvl)
        grid.append(col)
    return total, grid


def fetch_github_calendar(user: str) -> tuple[int, list[list[int | None]]]:
    """Fetch contributionCalendar for user from GitHub GraphQL API via stdlib."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN environment variable is required with --user")

    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                weekday
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": user}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "farm-snake-generator/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")

    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    total = int(cal["totalContributions"])
    weeks = cal["weeks"][-COLS:]

    grid: list[list[int | None]] = []
    for week in weeks:
        col: list[int | None] = [None] * ROWS
        for day in week["contributionDays"]:
            wd = int(day["weekday"])
            lvl = LEVEL_MAP.get(day["contributionLevel"], 0)
            col[wd] = lvl
        grid.append(col)
    while len(grid) < COLS:
        grid.insert(0, [None] * ROWS)
    return total, grid


def _shortest_path_dijkstra(
    grid: list[list[int | None]],
    remaining: list[list[int]],
    start: tuple[int, int],
    start_dir: tuple[int, int],
    targets: set[tuple[int, int]],
    recent_body: list[tuple[int, int]],
    avoid_higher_than: int,
) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """Find a sleek, non-reversing shortest path to the closest crop in targets."""
    body_set = set(recent_body)
    neck = recent_body[-1] if recent_body else None

    # State: (cost, steps, pos, in_dir)
    pq: list[tuple[float, int, tuple[int, int], tuple[int, int]]] = [(0.0, 0, start, start_dir)]
    best_cost: dict[tuple[tuple[int, int], tuple[int, int]], float] = {(start, start_dir): 0.0}
    parent: dict[
        tuple[tuple[int, int], tuple[int, int]],
        tuple[tuple[int, int], tuple[int, int]] | None,
    ] = {(start, start_dir): None}

    goal_state = None
    while pq:
        cost, steps, pos, cur_dir = heapq.heappop(pq)
        if cost > best_cost.get((pos, cur_dir), float("inf")) + 1e-9:
            continue
        if steps > 0 and pos in targets:
            goal_state = (pos, cur_dir)
            break

        c, r = pos
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nc, nr = c + dc, r + dr
            if not (0 <= nc < COLS and 0 <= nr < ROWS):
                continue
            if grid[nc][nr] is None:
                continue
            nxt = (nc, nr)
            # Never snap 180 degrees straight back into our immediate neck on step 1
            if steps == 0 and neck is not None and nxt == neck:
                continue
            if steps == 0 and (dc, dr) == (-cur_dir[0], -cur_dir[1]):
                continue
            # Also avoid immediate 180 reversals anywhere along the route
            if (dc, dr) == (-cur_dir[0], -cur_dir[1]):
                continue

            step_cost = 1.0
            # Sleek momentum: favor straight dashes over unnecessary zigzags
            if (dc, dr) != cur_dir:
                step_cost += 0.35
            # Avoid crawling over our own trailing body
            if nxt in body_set and steps < 5:
                step_cost += 250.0
            # Dodge around uneaten pumpkins & higher crops when cruising between targets
            rem_lvl = remaining[nc][nr]
            if nxt not in targets and rem_lvl > 0:
                step_cost += 45.0 if rem_lvl > avoid_higher_than else 8.0

            ncost = cost + step_cost
            nxt_dir = (dc, dr)
            state = (nxt, nxt_dir)
            if ncost < best_cost.get(state, float("inf")):
                best_cost[state] = ncost
                parent[state] = (pos, cur_dir)
                heapq.heappush(pq, (ncost, steps + 1, nxt, nxt_dir))

    if goal_state is None:
        return []

    rev_steps: list[tuple[tuple[int, int], tuple[int, int]]] = []
    cur: tuple[tuple[int, int], tuple[int, int]] | None = goal_state
    while cur is not None:
        rev_steps.append(cur)
        cur = parent[cur]
    rev_steps.reverse()
    return rev_steps[1:]  # exclude starting state itself


def _bfs_fallback(
    grid: list[list[int | None]], start: tuple[int, int], targets: set[tuple[int, int]]
) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """Unweighted BFS allowing 180-degree dead-end reversals cleanly over valid tiles."""
    q: deque[tuple[int, int]] = deque([start])
    parent: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    goal = None
    while q:
        pos = q.popleft()
        if pos != start and pos in targets:
            goal = pos
            break
        c, r = pos
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nc, nr = c + dc, r + dr
            if 0 <= nc < COLS and 0 <= nr < ROWS and grid[nc][nr] is not None:
                nxt = (nc, nr)
                if nxt not in parent:
                    parent[nxt] = pos
                    q.append(nxt)
    if goal is None:
        return []
    rev: list[tuple[int, int]] = []
    cur: tuple[int, int] | None = goal
    while cur is not None:
        rev.append(cur)
        cur = parent[cur]
    rev.reverse()
    return [(rev[i], vec_dir(rev[i - 1], rev[i])) for i in range(1, len(rev))]


def build_winding_path(grid: list[list[int | None]]) -> list[tuple[int, int]]:
    """Build a Platane/snk-style tiered crop-hunting route across the entire farm.

    Hunts stage 1 sprouts across the meadow first, then weaves through stage 2
    leafy plants and stage 3 vines while dodging stage 4 pumpkins, saving ripe
    pumpkins for the grand finale before dashing off the right border.
    """
    remaining = [
        [int(grid[c][r]) if grid[c][r] is not None else 0 for r in range(ROWS)]
        for c in range(COLS)
    ]

    # Pick entry cell on left edge (col 0 first valid cell)
    c0 = 0
    while c0 < COLS and all(grid[c0][r] is None for r in range(ROWS)):
        c0 += 1
    r0 = next(r for r in range(ROWS) if grid[c0][r] is not None)
    start_pos = (c0, r0)

    def run_tier_plan(tier_groups: list[list[int]]) -> list[tuple[int, int]]:
        rem = [row[:] for row in remaining]
        path: list[tuple[int, int]] = [start_pos]
        if rem[c0][r0] > 0:
            rem[c0][r0] = 0
        cur = start_pos
        cur_dir = (1, 0)

        for tiers in tier_groups:
            tier_set = set(tiers)
            max_t = max(tiers)
            while True:
                targets = {
                    (c, r)
                    for c in range(COLS)
                    for r in range(ROWS)
                    if rem[c][r] in tier_set
                }
                if not targets:
                    break
                recent = path[-5:]
                seg = _shortest_path_dijkstra(
                    grid, rem, cur, cur_dir, targets, recent, max_t
                )
                if not seg:
                    seg = _bfs_fallback(grid, cur, targets)
                    if not seg:
                        break
                for nxt_pos, nxt_dir in seg:
                    path.append(nxt_pos)
                    cur = nxt_pos
                    cur_dir = nxt_dir
                    # If snake eats an obstacle crop along a shortcut, mark it consumed cleanly
                    rem[cur[0]][cur[1]] = 0

        # Ensure every single non-zero crop is eaten
        leftover = sum(1 for c in range(COLS) for r in range(ROWS) if rem[c][r] > 0)
        assert leftover == 0, f"{leftover} crops left uneaten"

        # Route smoothly out toward right edge if final crop isn't near right side
        if cur[0] < COLS - 2:
            right_col_targets = {
                (COLS - 1, r) for r in range(ROWS) if grid[COLS - 1][r] is not None
            }
            if not right_col_targets:
                right_col_targets = {(COLS - 2, r) for r in range(ROWS) if grid[COLS - 2][r] is not None}
            seg = _shortest_path_dijkstra(
                grid, rem, cur, cur_dir, right_col_targets, path[-5:], 4
            )
            for nxt_pos, _ in seg:
                path.append(nxt_pos)
        return path

    # Try strict 4-tier progression (1 -> 2 -> 3 -> 4); merge early tiers only if step count exceeds budget
    for plan in (
        [[1], [2], [3], [4]],
        [[1, 2], [3], [4]],
        [[1, 2, 3], [4]],
        [[1, 2, 3, 4]],
    ):
        candidate = run_tier_plan(plan)
        if len(candidate) <= 460 or plan == [[1, 2, 3, 4]]:
            for i in range(len(candidate) - 1):
                dc = abs(candidate[i + 1][0] - candidate[i][0])
                dr = abs(candidate[i + 1][1] - candidate[i][1])
                assert dc + dr == 1, f"Non-adjacent step at {i}: {candidate[i]} -> {candidate[i+1]}"
            return candidate
    return []


def pct(val: float) -> str:
    """Format percentage compactly without trailing zeros."""
    s = f"{val:.3f}".rstrip("0").rstrip(".")
    return f"{s}%"


def vec_dir(a: tuple[int, int], b: tuple[int, int]) -> tuple[int, int]:
    return (b[0] - a[0], b[1] - a[1])


def build_animations(
    grid: list[list[int | None]], path: list[tuple[int, int]]
) -> tuple[str, dict[tuple[int, int], str], str, str]:
    """Generate CSS animations, crop classes, live snake with turns & wiggle, and sparkle.

    Timeline across a 30.0s loop:
      - 0s .. 26.0s (0% .. 86.667%): winding harvest tour across all active days.
      - 26.0s .. 28.0s (86.667% .. 93.333%): snake slides off right edge; cleared soil holds.
      - 28.0s .. 29.6s (93.333% .. 98.667%): diagonal wave regrowth pop across the meadow.
      - 29.6s .. 30.0s (98.667% .. 100%): snake wakes from left grass edge into col 0.
    """
    n_steps = len(path)
    dt_sec = SWEEP_SECONDS / n_steps
    dt_pct = (SWEEP_SECONDS / LOOP_SECONDS) * 100.0 / n_steps

    path_index: dict[tuple[int, int], int] = {}
    for idx, cell in enumerate(path):
        if cell not in path_index:
            path_index[cell] = idx
    css_rules: list[str] = []

    # 1. Diagonal meadow stepped squash-and-stretch crop regrowth (28.0s .. 29.65s)
    # Using column buckets c=0..52 keeps CSS compact (~7 KB) while giving expressive bounce.
    col_grow_pct: dict[int, float] = {}
    for c in range(COLS):
        p0 = 93.333 + (c / max(1, COLS - 1)) * 4.4
        col_grow_pct[c] = p0
        p_pre = p0 - 0.02
        p1 = p0 + 0.25
        p2 = p0 + 0.50
        p3 = p0 + 0.78
        css_rules.append(
            f"@keyframes g{c}{{0%,{pct(p_pre)},{pct(p3)},100%{{transform:none}}"
            f"{pct(p0)}{{transform:translate(7px,12px) scale(.35,.35) translate(-7px,-12px)}}"
            f"{pct(p1)}{{transform:translate(7px,12px) scale(1.22,.82) translate(-7px,-12px)}}"
            f"{pct(p2)}{{transform:translate(7px,12px) scale(.92,1.12) translate(-7px,-12px)}}}}"
        )

    crop_class_map: dict[tuple[int, int], str] = {}
    for (c, r), idx in path_index.items():
        lvl = grid[c][r]
        if not lvl:
            continue
        p_eat = (idx / n_steps) * (SWEEP_SECONDS / LOOP_SECONDS) * 100.0
        p_grow = col_grow_pct[c]
        if idx == 0:
            p_eat = 0.05
        cls = f"c{idx}"
        crop_class_map[(c, r)] = f"cr {cls}"
        css_rules.append(
            f"@keyframes e{idx}{{0%{{opacity:1}}{pct(p_eat)}{{opacity:0}}{pct(p_grow)}{{opacity:1}}}}"
            f".{cls}{{animation-name:e{idx},g{c}}}"
        )

    # 2. Gentle pixel breeze wave rolling diagonally across crops & margin decorations
    for wp in range(4):
        s0 = wp * 25
        s1 = s0 + 18
        css_rules.append(
            f"@keyframes wb{wp}{{0%,{s0}%,{s1}%,100%{{transform:none}}{(s0+6)%100}%{{transform:translate(1px,0)}}}}"
            f".wb{wp}{{animation:wb{wp} 3.2s steps(1,end) infinite}}"
        )

    # 3. Shared discrete position track: grass wakeup -> harvest path -> right-edge exit
    c0, r0 = path[0]
    y0_px = PLOT_Y + r0 * TILE
    x0_px = PLOT_X + c0 * TILE
    c_last, r_last = path[-1]
    y_last_px = PLOT_Y + r_last * TILE
    x_last_px = PLOT_X + c_last * TILE

    # Grass wakeup path (5 steps climbing/sliding up left grass lane x=18 -> turning right at x=30 -> entering path[0])
    # Guarantee 1-tile steps along left grass border before path[0]
    # Note: col 0 tile at PLOT_X=44, so col -1 = 30, col -2 = 16 (centered cleanly in 6..44!).
    x_m1 = x0_px - TILE      # 30
    x_m2 = x0_px - 2 * TILE  # 16
    if r0 <= 3:
        # Rise up col -2 from r0+3 .. r0, step right to col -1, then into (0, r0)
        pre_cells = [
            (c0 - 2, r0 + 3),
            (c0 - 2, r0 + 2),
            (c0 - 2, r0 + 1),
            (c0 - 2, r0),
            (c0 - 1, r0),
        ]
    else:
        pre_cells = [
            (c0 - 2, r0 - 3),
            (c0 - 2, r0 - 2),
            (c0 - 2, r0 - 1),
            (c0 - 2, r0),
            (c0 - 1, r0),
        ]

    pos_kf: list[str] = []
    rot_head_kf: list[str] = []
    rot_body_kf: list[str] = []
    rot_tail_kf: list[str] = []
    body_vis_kf: list[str] = []
    sparkle_vis_kf: list[str] = []

    turn_lookup = {v: k for k, v in {**TURN_SPECS, **UTURN_SPECS}.items()}
    corner_types: dict[str, list[tuple[int, int, int]]] = {k: [] for k in turn_lookup.values()}

    prev_head_deg = None
    prev_body_deg = None
    prev_tail_deg = None
    prev_corner = None
    prev_eating = None

    for i, cell in enumerate(path):
        p = (i / n_steps) * (SWEEP_SECONDS / LOOP_SECONDS) * 100.0
        c, r = cell
        px = PLOT_X + c * TILE
        py = PLOT_Y + r * TILE

        pos_kf.append(f"{pct(p)}{{transform:translate({px}px,{py}px);opacity:1}}")

        in_dir = vec_dir(pre_cells[-1], cell) if i == 0 else vec_dir(path[i - 1], cell)
        out_dir = vec_dir(path[-1], (c_last + 1, r_last)) if i == n_steps - 1 else vec_dir(cell, path[i + 1])

        h_deg = dir_deg(in_dir)
        t_deg = dir_deg(out_dir)
        b_deg = dir_deg(out_dir)

        if h_deg != prev_head_deg:
            rot_head_kf.append(f"{pct(p)}{{transform:rotate({h_deg}deg)}}")
            prev_head_deg = h_deg
        if b_deg != prev_body_deg:
            rot_body_kf.append(f"{pct(p)}{{transform:rotate({b_deg}deg)}}")
            prev_body_deg = b_deg
        if t_deg != prev_tail_deg:
            rot_tail_kf.append(f"{pct(p)}{{transform:rotate({t_deg}deg)}}")
            prev_tail_deg = t_deg

        is_corner = in_dir != out_dir
        if is_corner != prev_corner:
            body_vis_kf.append(f"{pct(p)}{{opacity:{0 if is_corner else 1}}}")
            prev_corner = is_corner

        if is_corner:
            tid = turn_lookup.get((in_dir, out_dir))
            if tid:
                corner_types[tid].append((i, px, py))

        is_eating = bool(grid[c][r] and grid[c][r] > 0 and path_index.get(cell) == i)
        if is_eating != prev_eating:
            sparkle_vis_kf.append(f"{pct(p)}{{opacity:{1 if is_eating else 0}}}")
            prev_eating = is_eating

    # Exit off right edge cleanly
    p_exit_base = (SWEEP_SECONDS / LOOP_SECONDS) * 100.0
    if prev_eating:
        sparkle_vis_kf.append(f"{pct(p_exit_base)}{{opacity:0}}")
    if prev_corner:
        body_vis_kf.append(f"{pct(p_exit_base)}{{opacity:1}}")

    exit_steps = 8
    for e in range(1, exit_steps + 1):
        p = p_exit_base + (e - 1) * dt_pct
        ex = x_last_px + e * TILE
        pos_kf.append(f"{pct(p)}{{transform:translate({ex}px,{y_last_px}px);opacity:1}}")
        for rkf, prev_d in ((rot_head_kf, prev_head_deg), (rot_body_kf, prev_body_deg), (rot_tail_kf, prev_tail_deg)):
            if prev_d != 0:
                rkf.append(f"{pct(p)}{{transform:rotate(0deg)}}")
        prev_head_deg = prev_body_deg = prev_tail_deg = 0

    p_hide = p_exit_base + exit_steps * dt_pct
    pos_kf.append(f"{pct(p_hide)}{{transform:translate({x_m2}px,{PLOT_Y + pre_cells[0][1] * TILE}px);opacity:0}}")

    # Left grass wakeup re-entry across steps -5..-1 leading right into step 0
    for idx_k, pre_cell in enumerate(pre_cells):
        steps_before_zero = len(pre_cells) - idx_k
        p = 100.0 - steps_before_zero * dt_pct
        px = PLOT_X + pre_cell[0] * TILE
        py = PLOT_Y + pre_cell[1] * TILE
        pos_kf.append(f"{pct(p)}{{transform:translate({px}px,{py}px);opacity:1}}")

        pre_in = vec_dir(pre_cells[max(0, idx_k - 1)], pre_cell) if idx_k > 0 else vec_dir(pre_cell, pre_cells[1])
        pre_out = vec_dir(pre_cell, pre_cells[idx_k + 1]) if idx_k + 1 < len(pre_cells) else vec_dir(pre_cell, path[0])

        hd = dir_deg(pre_in)
        bd = dir_deg(pre_out)
        td = dir_deg(pre_out)
        rot_head_kf.append(f"{pct(p)}{{transform:rotate({hd}deg)}}")
        rot_body_kf.append(f"{pct(p)}{{transform:rotate({bd}deg)}}")
        rot_tail_kf.append(f"{pct(p)}{{transform:rotate({td}deg)}}")

        pre_is_corner = pre_in != pre_out
        if idx_k == 0:
            body_vis_kf.append(f"{pct(p)}{{opacity:1}}")
        elif pre_is_corner:
            tid = turn_lookup.get((pre_in, pre_out))
            if tid:
                # Corner happens at negative step `-steps_before_zero` -> map to positive loop % carefully via pre_step offset
                corner_types[tid].append((-steps_before_zero, px, py))
            body_vis_kf.append(f"{pct(p)}{{opacity:0}}")
        elif idx_k == 4:
            body_vis_kf.append(f"{pct(p)}{{opacity:1}}")

    pos_kf.append(f"100%{{transform:translate({x0_px}px,{y0_px}px);opacity:1}}")

    css_rules.append(f"@keyframes pos-track{{{''.join(pos_kf)}}}")
    css_rules.append(f"@keyframes rh{{{''.join(rot_head_kf)}}}")
    css_rules.append(f"@keyframes rb{{{''.join(rot_body_kf)}}}")
    css_rules.append(f"@keyframes rt{{{''.join(rot_tail_kf)}}}")
    css_rules.append(f"@keyframes bv{{0%,100%{{opacity:1}}{''.join(body_vis_kf)}}}")
    css_rules.append(f"@keyframes sp-vis{{{''.join(sparkle_vis_kf)}99.9%,100%{{opacity:0}}}}")

    # Corner turn layers (split into 2 slots if two occurrences of exact same turn type sit < 5 steps apart)
    turn_els: list[str] = []
    slot_idx = 0
    for tid, occurrences in corner_types.items():
        if not occurrences:
            continue
        # Only track interior sweep corners >= 0 neatly (and wrap negative wakeup corner cleanly)
        valid_occ = sorted(occurrences, key=lambda it: it[0])
        buckets: list[list[tuple[int, int, int]]] = []
        for occ in valid_occ:
            placed = False
            for b in buckets:
                if occ[0] - b[-1][0] >= 5:
                    b.append(occ)
                    placed = True
                    break
            if not placed:
                buckets.append([occ])

        for b_occ in buckets:
            if not b_occ:
                continue
            tkf: list[str] = []
            has_wrap_zero = False
            for step_i, tx, ty in b_occ:
                if step_i < 0:
                    # Occurs near loop wrap: handle simply by holding wrap cleanly on >= 0 window
                    s_on = LOOP_SECONDS + (step_i + 1) * dt_sec
                    s_off = (step_i + 5) * dt_sec
                    if s_off > 0:
                        has_wrap_zero = True
                        p_on = (s_on / LOOP_SECONDS) * 100.0
                        p_off = (s_off / LOOP_SECONDS) * 100.0
                        tkf.append(f"0%{{transform:translate({tx}px,{ty}px);opacity:1}}")
                        tkf.append(f"{pct(p_off)}{{opacity:0}}")
                        tkf.append(f"{pct(p_on)}{{transform:translate({tx}px,{ty}px);opacity:1}}")
                    continue
                p_on = ((step_i + 1) / n_steps) * (SWEEP_SECONDS / LOOP_SECONDS) * 100.0
                p_off = ((step_i + 5) / n_steps) * (SWEEP_SECONDS / LOOP_SECONDS) * 100.0
                tkf.append(f"{pct(p_on)}{{transform:translate({tx}px,{ty}px);opacity:1}}")
                tkf.append(f"{pct(p_off)}{{opacity:0}}")
            if not has_wrap_zero:
                tkf.insert(0, "0%{opacity:0}")
                tkf.append("100%{opacity:0}")
            cls = f"tc{slot_idx}"
            css_rules.append(
                f"@keyframes ktc{slot_idx}{{{''.join(tkf)}}}.{cls}{{animation:ktc{slot_idx} 30s steps(1,end) infinite;opacity:0}}"
            )
            turn_els.append(f'<use href="#{tid}" class="{cls}"/>')
            slot_idx += 1

    # Secondary expressive character micro-motions (1px crisp pixel motion):
    # - Rapid excited tongue flick, cheerful tail wag, subtle head chomp bob
    sp_frame_sec = max(0.05, dt_sec)
    css_rules.append("@keyframes hd-on{0%{opacity:1}60%{opacity:0}80%{opacity:1}90%{opacity:0}}")
    css_rules.append("@keyframes hd-off{0%{opacity:0}60%{opacity:1}80%{opacity:0}90%{opacity:1}}")
    css_rules.append("@keyframes hd-bob{0%,100%{transform:none}50%{transform:translate(0px,7px) scale(1.07,0.94) translate(0px,-7px)}}")
    css_rules.append("@keyframes tail-wag{0%,50%,100%{transform:none}25%{transform:translate(0,-1px)}75%{transform:translate(0,1px)}}")
    css_rules.append("@keyframes sp1{0%{opacity:1}50%{opacity:0}}")
    css_rules.append("@keyframes sp2{0%{opacity:0}50%{opacity:1}}")

    seg_delays = []
    for s_idx in range(6):
        # Small +0.003s bias ensures active phase lands cleanly inside the target discrete step (never short due to .3f% rounding)
        delay = 0.0 if s_idx == 0 else -(LOOP_SECONDS - s_idx * dt_sec + 0.003)
        seg_delays.append(f".s{s_idx}{{animation-delay:{delay:.4f}s}}")

    anim_css = (
        "<style>"
        ".snake-live,.sp-wrap{display:none}"
        "@media (prefers-reduced-motion:no-preference){"
        ".snake-idle{display:none}"
        ".snake-live,.sp-wrap{display:inline}"
        ".cr{animation:30s steps(1,end) infinite}"
        ".pos{animation:pos-track 30s steps(1,end) infinite}"
        ".rot{animation-duration:30s;animation-timing-function:steps(1,end);animation-iteration-count:infinite;transform-origin:7px 7px}"
        ".r-h{animation-name:rh}.r-b{animation-name:rb,bv}.r-t{animation-name:rt}"
        f"{''.join(seg_delays)}"
        ".hd-bob{animation:hd-bob 0.28s steps(1,end) infinite}"
        ".tail-wag{animation:tail-wag 0.44s steps(1,end) infinite}"
        ".hd-a{animation:hd-on 0.68s steps(1,end) infinite}"
        ".hd-b{animation:hd-off 0.68s steps(1,end) infinite}"
        ".sp-wrap{animation:pos-track 30s steps(1,end) infinite}"
        ".sp-vis{animation:sp-vis 30s steps(1,end) infinite}"
        f".sp-a{{animation:sp1 {sp_frame_sec:.4f}s steps(1,end) infinite}}"
        f".sp-b{{animation:sp2 {sp_frame_sec:.4f}s steps(1,end) infinite}}"
        f"{''.join(css_rules)}"
        "}"
        "</style>"
    )

    snake_live_markup = (
        '<g class="snake-live">'
        '<g class="pos s5"><g class="rot r-t s5"><use href="#SNAKE_TAIL" class="tail-wag"/></g></g>'
        '<g class="pos s4"><g class="rot r-b s4"><use href="#SNAKE_BODY_B"/></g></g>'
        '<g class="pos s3"><g class="rot r-b s3"><use href="#SNAKE_BODY_A"/></g></g>'
        '<g class="pos s2"><g class="rot r-b s2"><use href="#SNAKE_BODY_B"/></g></g>'
        '<g class="pos s1"><g class="rot r-b s1"><use href="#SNAKE_BODY_A"/></g></g>'
        f'{"".join(turn_els)}'
        '<g class="pos s0"><g class="rot r-h s0"><g class="hd-bob">'
        '<use href="#SNAKE_HEAD_1" class="hd-a"/>'
        '<use href="#SNAKE_HEAD_2" class="hd-b"/>'
        "</g></g></g>"
        "</g>"
    )

    sparkle_markup = (
        '<g class="sp-wrap"><g class="sp-vis">'
        '<use href="#SPARKLE_1" class="sp-a"/>'
        '<use href="#SPARKLE_2" class="sp-b"/>'
        "</g></g>"
    )

    return anim_css, crop_class_map, snake_live_markup, sparkle_markup


def build_soil_backdrop(grid: list[list[int | None]]) -> tuple[str, str]:
    """Use pattern rects for full columns and single <use> tiles for partial columns."""
    pattern = (
        f'<pattern id="soil-bg" width="{TILE}" height="{TILE}" '
        f'x="{PLOT_X}" y="{PLOT_Y}" patternUnits="userSpaceOnUse">'
        '<use href="#SOIL"/></pattern>'
    )
    parts: list[str] = []
    c = 0
    while c < COLS:
        if all(grid[c][r] is not None for r in range(ROWS)):
            c0 = c
            while c < COLS and all(grid[c][r] is not None for r in range(ROWS)):
                c += 1
            parts.append(
                f'<rect x="{PLOT_X + c0 * TILE}" y="{PLOT_Y}" '
                f'width="{(c - c0) * TILE}" height="{ROWS * TILE}" fill="url(#soil-bg)"/>'
            )
        else:
            px = PLOT_X + c * TILE
            for r in range(ROWS):
                if grid[c][r] is not None:
                    parts.append(f'<use href="#SOIL" x="{px}" y="{PLOT_Y + r * TILE}"/>')
            c += 1
    return pattern, "".join(parts)


def build_farm_svg(total: int, grid: list[list[int | None]], animate: bool = True) -> str:
    """Build 830x224 pixel-farm contribution SVG."""
    title = f"{total} contributions"
    desc = (
        f"GitHub contribution graph rendered as a pixel farm: a green python weaves across "
        f"the rows and coils through crops, which regrow in a spring wave. {total} contributions in the last year."
    )

    needed_sprites = [
        "SOIL",
        "CROP_1",
        "CROP_2",
        "CROP_3",
        "CROP_4",
        "SNAKE_HEAD_1",
        "SNAKE_HEAD_2",
        "SNAKE_BODY_A",
        "SNAKE_BODY_B",
        "SNAKE_TAIL",
        *TURN_SPECS.keys(),
        *UTURN_SPECS.keys(),
        "FENCE",
        "GRASS_A",
        "GRASS_B",
        "SPARKLE_1",
        "SPARKLE_2",
        "DECO_FLOWER",
        "DECO_ROCK",
        "DECO_GRASS",
    ]
    defs_sprites = "".join(
        f'<g id="{name}">{merge_grid_to_paths(SPRITES[name])}</g>'
        for name in needed_sprites
    )

    grass_pat_cells = []
    for pr in range(5):
        for pc in range(5):
            variant = "GRASS_B" if ((pc * 7 + pr * 11) % 5 == 0) else "GRASS_A"
            grass_pat_cells.append(f'<use href="#{variant}" x="{pc * TILE}" y="{pr * TILE}"/>')
    grass_pattern = (
        f'<pattern id="grass-bg" width="{5 * TILE}" height="{5 * TILE}" '
        f'x="{PLOT_X}" y="{PLOT_Y}" patternUnits="userSpaceOnUse">'
        f'{"".join(grass_pat_cells)}</pattern>'
    )
    fence_pattern_top = (
        f'<pattern id="fence-row" width="{TILE}" height="{TILE}" '
        f'x="{PLOT_X}" y="{PLOT_Y - TILE}" patternUnits="userSpaceOnUse">'
        '<use href="#FENCE"/></pattern>'
    )
    fence_pattern_bot = (
        f'<pattern id="fence-row-bot" width="{TILE}" height="{TILE}" '
        f'x="{PLOT_X}" y="{PLOT_Y + ROWS * TILE}" patternUnits="userSpaceOnUse">'
        '<use href="#FENCE"/></pattern>'
    )
    soil_pattern, soil_markup = build_soil_backdrop(grid)
    clip = '<clipPath id="field-clip"><rect x="6" y="6" width="818" height="212"/></clipPath>'

    grass_bg_rect = '<rect x="6" y="6" width="818" height="212" fill="url(#grass-bg)"/>'

    label_text = f"{total} contributions"
    text_px_w = len(label_text) * 24 - 4
    box_w = text_px_w + 32
    tooltip_svg = notched_panel(
        PLOT_X,
        14,
        box_w,
        46,
        outer="#2b1d12",
        mid="#b8651b",
        bevel="#e8a64e",
        inner="#e2b671",
        fill="#fde3a7",
    )
    tooltip_svg += render_bitmap_text(label_text, ox=PLOT_X + 16, oy=23, scale=4)

    legend_parts = []
    legend_start_x = PLOT_X + COLS * TILE - (5 * 28 + 4 * 6)
    for stage in range(5):
        lx = legend_start_x + stage * 34
        ly = 23
        legend_parts.append(f'<g transform="translate({lx},{ly}) scale(2)"><use href="#SOIL"/>')
        if stage > 0:
            legend_parts.append(f'<use href="#CROP_{stage}"/>')
        legend_parts.append("</g>")

    fence_parts = [
        f'<rect x="{PLOT_X}" y="{PLOT_Y - TILE}" width="{COLS * TILE}" height="{TILE}" fill="url(#fence-row)"/>',
        f'<rect x="{PLOT_X}" y="{PLOT_Y + ROWS * TILE}" width="{COLS * TILE}" height="{TILE}" fill="url(#fence-row-bot)"/>',
    ]

    path = build_winding_path(grid)
    if animate and path:
        anim_css, crop_classes, snake_live_markup, sparkle_markup = build_animations(grid, path)
    else:
        anim_css = ""
        crop_classes = {}
        snake_live_markup = ""
        sparkle_markup = ""

    crop_parts = []
    for c in range(COLS):
        px = PLOT_X + c * TILE
        for r in range(ROWS):
            lvl = grid[c][r]
            if lvl is None or lvl == 0:
                continue
            py = PLOT_Y + r * TILE
            w_cls = f' class="wb{(c + r) % 4}"' if (lvl >= 2 and animate) else ""
            if (c, r) in crop_classes:
                crop_parts.append(
                    f'<g transform="translate({px},{py})"><g class="{crop_classes[(c, r)]}">'
                    f'<use href="#CROP_{lvl}"{w_cls}/></g></g>'
                )
            else:
                crop_parts.append(
                    f'<g transform="translate({px},{py})"><use href="#CROP_{lvl}"/></g>'
                )

    snake_idle_segments = [
        ("SNAKE_TAIL", 0),
        ("SNAKE_BODY_B", 1),
        ("SNAKE_BODY_A", 2),
        ("SNAKE_BODY_B", 3),
        ("SNAKE_BODY_A", 4),
        ("SNAKE_HEAD_1", 5),
    ]
    snake_idle_parts = []
    for sprite_id, idx in snake_idle_segments:
        sy = 93 + idx * TILE
        snake_idle_parts.append(
            f'<g transform="translate(18,{sy}) rotate(90 7 7)"><use href="#{sprite_id}"/></g>'
        )
    snake_idle_markup = f'<g class="snake-idle">{"".join(snake_idle_parts)}</g>'

    deco_parts = [
        f'<use href="#DECO_FLOWER" x="798" y="72"{" class=\"wb1\"" if animate else ""}/>',
        f'<use href="#DECO_GRASS" x="798" y="184"{" class=\"wb2\"" if animate else ""}/>',
        '<use href="#DECO_ROCK" x="798" y="199"/>',
    ]

    frame_ring = "".join(
        [
            f'<rect x="2" y="0" width="{SVG_WIDTH-4}" height="6" fill="#2b1d12"/>',
            f'<rect x="2" y="{SVG_HEIGHT-6}" width="{SVG_WIDTH-4}" height="6" fill="#2b1d12"/>',
            f'<rect x="0" y="2" width="6" height="{SVG_HEIGHT-4}" fill="#2b1d12"/>',
            f'<rect x="{SVG_WIDTH-6}" y="2" width="6" height="{SVG_HEIGHT-4}" fill="#2b1d12"/>',
            '<rect x="1" y="1" width="5" height="5" fill="#2b1d12"/>',
            f'<rect x="{SVG_WIDTH-6}" y="1" width="5" height="5" fill="#2b1d12"/>',
            f'<rect x="1" y="{SVG_HEIGHT-6}" width="5" height="5" fill="#2b1d12"/>',
            f'<rect x="{SVG_WIDTH-6}" y="{SVG_HEIGHT-6}" width="5" height="5" fill="#2b1d12"/>',
            f'<rect x="2" y="1" width="{SVG_WIDTH-4}" height="4" fill="#b8651b"/>',
            f'<rect x="2" y="{SVG_HEIGHT-5}" width="{SVG_WIDTH-4}" height="4" fill="#b8651b"/>',
            f'<rect x="1" y="2" width="4" height="{SVG_HEIGHT-4}" fill="#b8651b"/>',
            f'<rect x="{SVG_WIDTH-5}" y="2" width="4" height="{SVG_HEIGHT-4}" fill="#b8651b"/>',
            '<rect x="3" y="1" width="1" height="1" fill="#e8a64e"/>',
            f'<rect x="4" y="4" width="{SVG_WIDTH-8}" height="1" fill="#e8a64e"/>',
            f'<rect x="4" y="{SVG_HEIGHT-5}" width="{SVG_WIDTH-8}" height="1" fill="#e8a64e"/>',
            f'<rect x="4" y="4" width="1" height="{SVG_HEIGHT-8}" fill="#e8a64e"/>',
            f'<rect x="{SVG_WIDTH-5}" y="4" width="1" height="{SVG_HEIGHT-8}" fill="#e8a64e"/>',
            f'<rect x="5" y="5" width="{SVG_WIDTH-10}" height="1" fill="#2b1d12"/>',
            f'<rect x="5" y="{SVG_HEIGHT-6}" width="{SVG_WIDTH-10}" height="1" fill="#2b1d12"/>',
            f'<rect x="5" y="5" width="1" height="{SVG_HEIGHT-10}" fill="#2b1d12"/>',
            f'<rect x="{SVG_WIDTH-6}" y="5" width="1" height="{SVG_HEIGHT-10}" fill="#2b1d12"/>',
        ]
    )

    return "".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SVG_WIDTH} {SVG_HEIGHT}" ',
            f'width="{SVG_WIDTH}" height="{SVG_HEIGHT}" shape-rendering="crispEdges" role="img" ',
            'aria-labelledby="farm-title farm-desc">',
            f'<title id="farm-title">{title}</title>',
            f'<desc id="farm-desc">{desc}</desc>',
            f"<defs>{defs_sprites}{grass_pattern}{fence_pattern_top}{fence_pattern_bot}{soil_pattern}{clip}{anim_css}</defs>",
            '<g clip-path="url(#field-clip)">',
            grass_bg_rect,
            tooltip_svg,
            "".join(legend_parts),
            "".join(fence_parts),
            soil_markup,
            "".join(crop_parts),
            snake_idle_markup,
            snake_live_markup,
            sparkle_markup,
            "".join(deco_parts),
            "</g>",
            frame_ring,
            "</svg>\n",
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Build pixel-farm contribution SVG.")
    parser.add_argument("--user", help="GitHub username to fetch contribution calendar")
    parser.add_argument("--sample", metavar="OUT_SVG", help="Write deterministic sample SVG to path")
    parser.add_argument("--static", action="store_true", help="Disable CSS animation (static mode)")
    parser.add_argument("-o", "--out", default="assets/farm-snake.svg", help="Output path when using --user")
    args = parser.parse_args()

    if bool(args.user) == bool(args.sample):
        parser.error("Provide exactly one of --user USERNAME or --sample OUT_SVG")

    if args.sample:
        total, grid = sample_calendar()
        out_path = Path(args.sample)
    else:
        total, grid = fetch_github_calendar(args.user)
        out_path = Path(args.out)

    svg = build_farm_svg(total, grid, animate=not args.static)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    print(f"Wrote {out_path} ({len(svg.encode('utf-8'))} bytes, total={total})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
