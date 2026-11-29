#!/usr/bin/env python3
"""Generate an animated pixel-farm GitHub contribution SVG using Python stdlib only.

Note on token visibility:
    GitHub's default workflow GITHUB_TOKEN only sees public contributions on
    the GraphQL contributionCalendar, so totalContributions and cell counts can
    differ slightly from your profile page if you have private contributions.
"""

from __future__ import annotations

import argparse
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
    # Seamless 90-degree snake corners aligned pixel-for-pixel with adjacent rotated straight segments:
    # TURN_LD: enters from LEFT (y=3..10: K,L,V,V,V,Z,Z,K), exits DOWN (x=3..10: K,Z,Z,V,V,V,L,K)
    "TURN_LD": [
        "..............",
        "..............",
        "..............",
        "KKKKKKKKK.....",
        "LLLLLLLLLK....",
        "VVVVVVVVVLK...",
        "VVVVVVVVVLK...",
        "VVVVVVVVVLK...",
        "ZZZZZZVVVLK...",
        "ZZZZZZVVVLK...",
        "KKKKZZVVVLK...",
        "...KZZVVVLK...",
        "...KZZVVVLK...",
        "...KZZVVVLK...",
    ],
    # TURN_LU: enters from LEFT (y=3..10: K,L,V,V,V,Z,Z,K), exits UP (x=3..10: K,L,V,V,V,Z,Z,K)
    "TURN_LU": [
        "...KLVVVZZK...",
        "...KLVVVZZK...",
        "...KLVVVZZK...",
        "KKKKLVVVZZK...",
        "LLLLLVVVZZK...",
        "VVVVVVVVZZK...",
        "VVVVVVVVZZK...",
        "VVVVVVVVZZK...",
        "ZZZZZZZZZZK...",
        "ZZZZZZZZZK....",
        "KKKKKKKKK.....",
        "..............",
        "..............",
        "..............",
    ],
    # TURN_TR: enters from TOP (going DOWN: x=3..10: K,Z,Z,V,V,V,L,K), exits RIGHT (y=3..10: K,L,V,V,V,Z,Z,K)
    "TURN_TR": [
        "...KZZVVVLK...",
        "...KZZVVVLK...",
        "...KZZVVVLK...",
        "...KZZVVVLKKKK",
        "...KZZVVVLLLLL",
        "...KZZVVVVVVVV",
        "...KZZVVVVVVVV",
        "...KZZVVVVVVVV",
        "...KZZZZZZZZZZ",
        "....KZZZZZZZZZ",
        ".....KKKKKKKKK",
        "..............",
        "..............",
        "..............",
    ],
    # TURN_BR: enters from BOTTOM (going UP: x=3..10: K,L,V,V,V,Z,Z,K), exits RIGHT (y=3..10: K,L,V,V,V,Z,Z,K)
    "TURN_BR": [
        "..............",
        "..............",
        "..............",
        ".....KKKKKKKKK",
        "....KLLLLLLLLL",
        "...KLVVVVVVVVV",
        "...KLVVVVVVVVV",
        "...KLVVVVVVVVV",
        "...KLVVVZZZZZZ",
        "...KLVVVZZZZZZ",
        "...KLVVVZZKKKK",
        "...KLVVVZZK...",
        "...KLVVVZZK...",
        "...KLVVVZZK...",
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


def validate_turn_sprites() -> None:
    """Ensure every turn sprite edge aligns pixel-for-pixel with rotated straight Body."""
    horiz = "KLVVVZZK"  # y=3..10 (right/left opening at 0deg)
    down = "KZZVVVLK"   # x=3..10 when body rotated +90deg (going down)
    up = "KLVVVZZK"     # x=3..10 when body rotated -90deg (going up)

    assert "".join(SPRITES["TURN_LD"][y][0] for y in range(3, 11)) == horiz
    assert SPRITES["TURN_LD"][13][3:11] == down

    assert "".join(SPRITES["TURN_LU"][y][0] for y in range(3, 11)) == horiz
    assert SPRITES["TURN_LU"][0][3:11] == up

    assert SPRITES["TURN_TR"][0][3:11] == down
    assert "".join(SPRITES["TURN_TR"][y][13] for y in range(3, 11)) == horiz

    assert SPRITES["TURN_BR"][13][3:11] == up
    assert "".join(SPRITES["TURN_BR"][y][13] for y in range(3, 11)) == horiz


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


def build_sweep_path(grid: list[list[int | None]]) -> list[tuple[int, int]]:
    """Build continuous column-by-column sweep across all existing cells."""
    path: list[tuple[int, int]] = []
    going_down = True
    for c in range(COLS):
        existing = [r for r in range(ROWS) if grid[c][r] is not None]
        if not existing:
            continue
        if path:
            _, prev_r = path[-1]
            going_down = abs(existing[0] - prev_r) <= abs(existing[-1] - prev_r)
        order = existing if going_down else list(reversed(existing))
        for r in order:
            path.append((c, r))
        going_down = not going_down

    for i in range(len(path) - 1):
        dc = abs(path[i + 1][0] - path[i][0])
        dr = abs(path[i + 1][1] - path[i][1])
        assert dc + dr == 1, f"Non-adjacent step at {i}: {path[i]} -> {path[i+1]}"
    return path


def pct(val: float) -> str:
    """Format percentage compactly without trailing zeros."""
    s = f"{val:.3f}".rstrip("0").rstrip(".")
    return f"{s}%"


def vec_dir(a: tuple[int, int], b: tuple[int, int]) -> tuple[int, int]:
    return (b[0] - a[0], b[1] - a[1])


def dir_deg(d: tuple[int, int]) -> int:
    if d == (1, 0):
        return 0
    if d == (0, 1):
        return 90
    if d == (0, -1):
        return -90
    if d == (-1, 0):
        return 180
    return 0


def build_animations(
    grid: list[list[int | None]], path: list[tuple[int, int]]
) -> tuple[str, dict[tuple[int, int], str], str, str, str]:
    """Generate CSS animations, crop element classes, live snake, and sparkle markup.

    Timeline across a 30.0s loop:
      - 0s .. 26.0s (0% .. 86.667%): snake sweeps path tile-by-tile, eating crops.
      - 26.0s .. 28.0s (86.667% .. 93.333%): snake slides off right edge; cleared soil holds.
      - 28.0s .. 29.6s (93.333% .. 98.667%): crops regrow left-to-right with stepped scale-in.
      - 29.6s .. 30.0s (98.667% .. 100%): snake enters smoothly onto left edge to loop at 0s.
    """
    n_steps = len(path)
    dt_sec = SWEEP_SECONDS / n_steps
    dt_pct = (SWEEP_SECONDS / LOOP_SECONDS) * 100.0 / n_steps

    path_index = {cell: idx for idx, cell in enumerate(path)}
    css_rules: list[str] = []

    # 1. Per-column crop stepped regrowth scale-in (28.0s .. 29.6s) anchored explicitly around tile base (7, 12)
    col_grow_pct: dict[int, float] = {}
    for c in range(COLS):
        p0 = 93.333 + (c / max(1, COLS - 1)) * 4.5
        col_grow_pct[c] = p0
        p_pre = p0 - 0.02
        p1 = p0 + 0.35
        p2 = p0 + 0.70
        css_rules.append(
            f"@keyframes g{c}{{0%,{pct(p_pre)},{pct(p2)},100%{{transform:none}}"
            f"{pct(p0)}{{transform:translate(7px,12px) scale(.45) translate(-7px,-12px)}}"
            f"{pct(p1)}{{transform:translate(7px,12px) scale(1.14) translate(-7px,-12px)}}}}"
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

    # 2. Shared discrete XY position track for ALL 6 snake segments + Sparkle
    c0, r0 = path[0]
    y0_px = PLOT_Y + r0 * TILE
    x0_px = PLOT_X + c0 * TILE
    c_last, r_last = path[-1]
    y_last_px = PLOT_Y + r_last * TILE
    x_last_px = PLOT_X + c_last * TILE

    pos_kf: list[str] = []
    rot_head_kf: list[str] = []
    rot_body_kf: list[str] = []
    rot_tail_kf: list[str] = []
    body_vis_kf: list[str] = []
    sparkle_vis_kf: list[str] = []

    corner_types = {"TURN_LD": [], "TURN_LU": [], "TURN_TR": [], "TURN_BR": []}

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

        in_dir = vec_dir((c0 - 1, r0), path[0]) if i == 0 else vec_dir(path[i - 1], cell)
        out_dir = vec_dir(path[-1], (c_last + 1, r_last)) if i == n_steps - 1 else vec_dir(cell, path[i + 1])

        # Head connects behind to in_dir; Tail connects ahead to out_dir; Body checks turn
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

        # Corner bend check for body segments s1..s4
        is_corner = in_dir != out_dir
        if is_corner != prev_corner:
            body_vis_kf.append(f"{pct(p)}{{opacity:{0 if is_corner else 1}}}")
            prev_corner = is_corner

        if is_corner:
            turn_id = None
            if in_dir == (1, 0) and out_dir == (0, 1):
                turn_id = "TURN_LD"
            elif in_dir == (1, 0) and out_dir == (0, -1):
                turn_id = "TURN_LU"
            elif in_dir == (0, 1) and out_dir == (1, 0):
                turn_id = "TURN_TR"
            elif in_dir == (0, -1) and out_dir == (1, 0):
                turn_id = "TURN_BR"
            if turn_id:
                corner_types[turn_id].append((i, px, py))

        is_eating = bool(grid[c][r] and grid[c][r] > 0)
        if is_eating != prev_eating:
            sparkle_vis_kf.append(f"{pct(p)}{{opacity:{1 if is_eating else 0}}}")
            prev_eating = is_eating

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
    pos_kf.append(f"{pct(p_hide)}{{transform:translate({x0_px - 5 * TILE}px,{y0_px}px);opacity:0}}")

    pre_steps = 5
    for k in range(pre_steps, 0, -1):
        p = 100.0 - k * dt_pct
        ix = x0_px - k * TILE
        pos_kf.append(f"{pct(p)}{{transform:translate({ix}px,{y0_px}px);opacity:1}}")
    # Re-entry moves straight right (0deg) until arriving at step 0
    for rkf in (rot_head_kf, rot_body_kf, rot_tail_kf):
        rkf.append(f"{pct(100.0 - pre_steps * dt_pct)}{{transform:rotate(0deg)}}")
    pos_kf.append(f"100%{{transform:translate({x0_px}px,{y0_px}px);opacity:1}}")

    css_rules.append(f"@keyframes pos-track{{{''.join(pos_kf)}}}")
    css_rules.append(f"@keyframes rh{{{''.join(rot_head_kf)}}}")
    css_rules.append(f"@keyframes rb{{{''.join(rot_body_kf)}}}")
    css_rules.append(f"@keyframes rt{{{''.join(rot_tail_kf)}}}")
    css_rules.append(f"@keyframes bv{{0%,100%{{opacity:1}}{''.join(body_vis_kf)}}}")
    css_rules.append(f"@keyframes sp-vis{{{''.join(sparkle_vis_kf)}99.9%,100%{{opacity:0}}}}")

    # Independent single-element corner keyframes (never 2 segments of same corner type simultaneously)
    turn_els: list[str] = []
    for t_idx, (turn_id, occurrences) in enumerate(corner_types.items()):
        if not occurrences:
            continue
        tkf: list[str] = ["0%{opacity:0}"]
        for step_i, tx, ty in occurrences:
            p_on = ((step_i + 1) / n_steps) * (SWEEP_SECONDS / LOOP_SECONDS) * 100.0
            p_off = ((step_i + 5) / n_steps) * (SWEEP_SECONDS / LOOP_SECONDS) * 100.0
            tkf.append(f"{pct(p_on)}{{transform:translate({tx}px,{ty}px);opacity:1}}")
            tkf.append(f"{pct(p_off)}{{opacity:0}}")
        tkf.append("100%{opacity:0}")
        cls = f"tc{t_idx}"
        css_rules.append(f"@keyframes ktc{t_idx}{{{''.join(tkf)}}}.{cls}{{animation:ktc{t_idx} 30s steps(1,end) infinite;opacity:0}}")
        turn_els.append(f'<use href="#{turn_id}" class="{cls}"/>')

    sp_frame_sec = max(0.05, dt_sec)
    css_rules.append("@keyframes hd-on{0%{opacity:1}50%{opacity:0}}")
    css_rules.append("@keyframes hd-off{0%{opacity:0}50%{opacity:1}}")
    css_rules.append("@keyframes sp1{0%{opacity:1}50%{opacity:0}}")
    css_rules.append("@keyframes sp2{0%{opacity:0}50%{opacity:1}}")

    seg_delays = []
    for s_idx in range(6):
        delay = 0.0 if s_idx == 0 else -(LOOP_SECONDS - s_idx * dt_sec)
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
        ".hd-a{animation:hd-on 0.72s steps(1,end) infinite}"
        ".hd-b{animation:hd-off 0.72s steps(1,end) infinite}"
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
        '<g class="pos s5"><g class="rot r-t s5"><use href="#SNAKE_TAIL"/></g></g>'
        '<g class="pos s4"><g class="rot r-b s4"><use href="#SNAKE_BODY_B"/></g></g>'
        '<g class="pos s3"><g class="rot r-b s3"><use href="#SNAKE_BODY_A"/></g></g>'
        '<g class="pos s2"><g class="rot r-b s2"><use href="#SNAKE_BODY_B"/></g></g>'
        '<g class="pos s1"><g class="rot r-b s1"><use href="#SNAKE_BODY_A"/></g></g>'
        f'{"".join(turn_els)}'
        '<g class="pos s0"><g class="rot r-h s0">'
        '<use href="#SNAKE_HEAD_1" class="hd-a"/>'
        '<use href="#SNAKE_HEAD_2" class="hd-b"/>'
        "</g></g>"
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
    validate_turn_sprites()
    title = f"{total} contributions"
    desc = (
        f"GitHub contribution graph rendered as a pixel farm: a green python sweeps the rows "
        f"eating crops, which regrow across the year. {total} contributions in the last year."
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
        "TURN_LD",
        "TURN_LU",
        "TURN_TR",
        "TURN_BR",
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

    path = build_sweep_path(grid)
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
            if (c, r) in crop_classes:
                crop_parts.append(
                    f'<g transform="translate({px},{py})"><g class="{crop_classes[(c, r)]}">'
                    f'<use href="#CROP_{lvl}"/></g></g>'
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

    # Keep all 3 static decorations clear of the y=86..184 right exit corridor
    deco_parts = [
        '<use href="#DECO_FLOWER" x="798" y="72"/>',
        '<use href="#DECO_GRASS" x="798" y="184"/>',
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
