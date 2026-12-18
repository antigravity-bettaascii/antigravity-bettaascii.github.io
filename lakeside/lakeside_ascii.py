#!/usr/bin/env python3
"""
Lakeside & Tokyo Pixel — Hand-Crafted 16-bit / 32-bit Japanese Retro RPG Engine
===============================================================================
A pure-Python (standard-library only) 24-bit True Color half-block (▀)
terminal engine rendering two iconic Japanese retro RPG pixel-art scenes on a
strict uniform square pixel grid with zero anti-aliasing and zero blur:

  [1] LAKESIDE : Sunlit lakeside park with swaying 3-8px clustered tree canopy,
                 3/4-perspective slatted cedar bench on concrete footings,
                 sparkling lake water, sailboat, teal crane barge, and hills.
  [2] TOKYO    : Illuminated Tokyo Tower rising above the multi-layered Tokyo
                 skyline, glass skyscrapers, coral-lavender twilight sky band,
                 diagonal contrail, twinkling office windows, and park canopy.

Both scenes cycle automatically every 5.0 seconds across 12 curated 47-color
hue-shifted atmospheric palettes using a crisp 4x4 ordered-Bayer transition wave.

Usage:
  python3 lakeside_ascii.py                        # Lakeside Park (default)
  python3 lakeside_ascii.py --scene tokyo          # Tokyo Tower Twilight
  python3 lakeside_ascii.py --scene tokyo --beat 5.0 --fps 30
"""

from __future__ import annotations

import argparse
import math
import random
import shutil
import signal
import sys
import time
from dataclasses import dataclass

TAU = math.tau

# Classic 4x4 ordered Bayer matrix (applied ONLY to selective sky/water dithering & wave)
BAYER4: tuple[tuple[int, int, int, int], ...] = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 == e0:
        return 0.0
    t = clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def hash2(ix: int, iy: int) -> float:
    n = (ix * 374761393 + iy * 668265263) ^ 0x5BF03635
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


# 12 curated retro RPG atmospheric palettes (~47 quantized hue-shifted colors each).
# Mood 0 ("Lakeside Noon") matches the sunny park reference; Mood 5 ("Tokyo Twilight")
# matches the iconic magic-hour Tokyo Tower photograph.
MOOD_PALETTES: tuple[dict[str, object], ...] = (
    {
        "key": "lakeside-noon",
        "name": "Lakeside Noon",
        "swatch": ("#9ed4da", "#b8d868"),
        "sky": ((184, 218, 224), (206, 228, 226), (226, 238, 226), (242, 242, 224), (250, 244, 222)),
        "cloud": ((196, 216, 222), (226, 234, 228), (244, 242, 226), (253, 248, 232)),
        "mtn": ((166, 200, 210), (132, 174, 190), (104, 152, 174)),
        "city": ((248, 248, 238), (226, 234, 230)),
        "lake": ((148, 196, 206), (174, 212, 216), (198, 226, 224), (224, 240, 232), (252, 250, 236)),
        "sand": ((170, 172, 154), (206, 204, 182), (82, 92, 98)),
        "leaf": ((34, 66, 70), (48, 96, 78), (72, 134, 82), (124, 178, 86), (186, 214, 118)),
        "bark": ((60, 52, 50), (96, 82, 66), (136, 122, 94)),
        "grass": ((42, 104, 76), (64, 134, 78), (102, 166, 72), (144, 190, 74), (188, 214, 98), (220, 230, 130)),
        "flower": ((236, 164, 176), (248, 244, 210)),
        "wood": ((72, 42, 36), (118, 68, 46), (162, 96, 62), (206, 138, 88)),
        "iron": ((34, 44, 54), (72, 86, 98)),
        "concrete": ((94, 110, 108), (130, 144, 134), (168, 178, 164)),
        "vessel": ((248, 248, 238), (190, 208, 214), (116, 78, 56), (184, 138, 84), (40, 156, 150), (92, 204, 192)),
        "tower": ((156, 36, 32), (222, 68, 38), (248, 244, 236), (255, 224, 156)),
        "glass": ((74, 112, 166), (108, 150, 202), (166, 204, 236)),
        "bldg": ((142, 162, 184), (176, 190, 204), (212, 218, 224), (242, 238, 224)),
        "wave": (255, 252, 236),
        "night": 0.0, "star": 0.0, "firefly": 0.0, "city_lit": 0.0,
    },
    {
        "key": "sunlit-breeze",
        "name": "Sunlit Breeze",
        "swatch": ("#6ac4ee", "#c6e26a"),
        "sky": ((118, 192, 232), (154, 212, 238), (192, 228, 238), (228, 242, 234), (246, 248, 232)),
        "cloud": ((176, 208, 224), (214, 230, 236), (242, 246, 238), (255, 254, 244)),
        "mtn": ((136, 188, 212), (102, 158, 188), (74, 132, 166)),
        "city": ((252, 252, 246), (218, 234, 240)),
        "lake": ((104, 176, 208), (138, 198, 222), (176, 220, 236), (216, 240, 244), (255, 255, 244)),
        "sand": ((172, 174, 150), (214, 210, 180), (74, 88, 98)),
        "leaf": ((28, 66, 68), (44, 102, 78), (68, 144, 80), (132, 188, 84), (198, 226, 114)),
        "bark": ((58, 50, 48), (96, 80, 62), (140, 120, 88)),
        "grass": ((38, 102, 76), (60, 134, 76), (100, 172, 70), (144, 198, 70), (192, 222, 92), (228, 240, 128)),
        "flower": ((244, 168, 182), (254, 248, 216)),
        "wood": ((76, 44, 34), (124, 70, 46), (170, 102, 62), (216, 146, 90)),
        "iron": ((34, 44, 58), (68, 86, 102)),
        "concrete": ((96, 114, 114), (134, 150, 144), (174, 186, 176)),
        "vessel": ((254, 254, 246), (186, 210, 222), (118, 76, 54), (192, 144, 84), (32, 170, 166), (86, 216, 208)),
        "tower": ((162, 34, 30), (232, 66, 36), (254, 252, 246), (255, 232, 166)),
        "glass": ((54, 108, 174), (92, 152, 214), (164, 212, 248)),
        "bldg": ((124, 156, 186), (168, 192, 212), (210, 224, 234), (248, 246, 234)),
        "wave": (244, 255, 254),
        "night": 0.0, "star": 0.0, "firefly": 0.0, "city_lit": 0.0,
    },
    {
        "key": "warm-afternoon",
        "name": "Warm Afternoon",
        "swatch": ("#f0ca76", "#74b8ae"),
        "sky": ((142, 190, 214), (178, 208, 214), (214, 224, 206), (242, 232, 194), (254, 232, 182)),
        "cloud": ((196, 198, 192), (228, 224, 208), (248, 238, 210), (255, 248, 220)),
        "mtn": ((156, 182, 192), (122, 154, 170), (92, 128, 148)),
        "city": ((252, 244, 220), (226, 220, 204)),
        "lake": ((132, 176, 182), (162, 196, 196), (194, 214, 204), (232, 232, 204), (255, 244, 202)),
        "sand": ((172, 162, 136), (212, 198, 164), (78, 84, 88)),
        "leaf": ((36, 62, 58), (58, 96, 68), (88, 134, 70), (146, 176, 76), (206, 212, 108)),
        "bark": ((64, 48, 42), (106, 82, 60), (150, 120, 82)),
        "grass": ((46, 96, 68), (74, 128, 68), (118, 162, 64), (160, 184, 66), (204, 206, 88), (236, 226, 122)),
        "flower": ((242, 168, 164), (255, 242, 198)),
        "wood": ((82, 44, 32), (132, 72, 42), (178, 100, 56), (226, 148, 86)),
        "iron": ((40, 44, 52), (76, 84, 92)),
        "concrete": ((104, 110, 100), (140, 144, 128), (178, 176, 152)),
        "vessel": ((252, 246, 224), (194, 200, 196), (122, 76, 52), (196, 144, 80), (48, 152, 142), (96, 196, 180)),
        "tower": ((166, 38, 28), (236, 82, 34), (255, 228, 178), (255, 236, 144)),
        "glass": ((64, 96, 138), (104, 136, 174), (178, 198, 210)),
        "bldg": ((128, 136, 154), (168, 170, 174), (212, 206, 192), (250, 236, 198)),
        "wave": (255, 244, 204),
        "night": 0.05, "star": 0.0, "firefly": 0.0, "city_lit": 0.08,
    },
    {
        "key": "golden-hour",
        "name": "Golden Hour",
        "swatch": ("#ffa848", "#ffdc7c"),
        "sky": ((108, 138, 182), (162, 156, 172), (218, 176, 146), (248, 196, 128), (255, 214, 126)),
        "cloud": ((176, 138, 134), (218, 174, 144), (248, 208, 148), (255, 232, 170)),
        "mtn": ((148, 136, 154), (114, 112, 136), (84, 88, 116)),
        "city": ((255, 226, 166), (220, 188, 158)),
        "lake": ((136, 134, 146), (172, 154, 144), (216, 180, 140), (246, 210, 144), (255, 238, 162)),
        "sand": ((156, 132, 108), (202, 172, 132), (68, 66, 74)),
        "leaf": ((32, 50, 52), (58, 82, 56), (98, 116, 56), (164, 158, 66), (228, 196, 92)),
        "bark": ((58, 38, 34), (104, 68, 48), (156, 108, 64)),
        "grass": ((40, 76, 60), (68, 104, 60), (114, 132, 56), (158, 154, 56), (208, 184, 74), (244, 212, 106)),
        "flower": ((248, 164, 148), (255, 232, 168)),
        "wood": ((78, 38, 28), (132, 64, 38), (182, 92, 48), (238, 148, 76)),
        "iron": ((36, 36, 46), (72, 70, 82)),
        "concrete": ((98, 92, 88), (136, 124, 110), (178, 158, 132)),
        "vessel": ((255, 234, 186), (186, 168, 162), (116, 66, 46), (202, 136, 74), (52, 136, 132), (106, 184, 170)),
        "tower": ((164, 34, 24), (242, 92, 28), (255, 168, 52), (255, 238, 136)),
        "glass": ((52, 66, 108), (88, 100, 142), (162, 148, 164)),
        "bldg": ((96, 94, 118), (138, 126, 136), (186, 162, 148), (242, 206, 148)),
        "wave": (255, 236, 174),
        "night": 0.14, "star": 0.0, "firefly": 0.0, "city_lit": 0.34,
    },
    {
        "key": "amber-sunset",
        "name": "Amber Sunset",
        "swatch": ("#ff6438", "#74448e"),
        "sky": ((62, 62, 118), (124, 78, 118), (192, 102, 102), (238, 134, 86), (255, 164, 84)),
        "cloud": ((118, 72, 106), (172, 98, 108), (234, 142, 98), (255, 190, 112)),
        "mtn": ((112, 82, 120), (84, 66, 104), (58, 50, 86)),
        "city": ((255, 214, 124), (255, 176, 108)),
        "lake": ((98, 76, 108), (138, 94, 110), (194, 120, 98), (238, 164, 102), (255, 212, 124)),
        "sand": ((120, 88, 78), (166, 118, 94), (52, 48, 62)),
        "leaf": ((24, 36, 46), (44, 60, 52), (82, 86, 54), (144, 112, 60), (214, 146, 76)),
        "bark": ((44, 28, 32), (86, 52, 42), (140, 80, 54)),
        "grass": ((30, 52, 54), (52, 74, 56), (92, 94, 54), (130, 110, 56), (182, 132, 64), (226, 168, 90)),
        "flower": ((248, 152, 146), (255, 212, 144)),
        "wood": ((64, 30, 28), (112, 52, 36), (164, 76, 44), (232, 128, 70)),
        "iron": ((28, 26, 40), (60, 56, 74)),
        "concrete": ((80, 70, 76), (116, 98, 94), (156, 124, 108)),
        "vessel": ((252, 206, 154), (156, 122, 132), (98, 54, 44), (186, 114, 68), (44, 114, 122), (94, 162, 162)),
        "tower": ((156, 26, 28), (242, 84, 24), (255, 156, 36), (255, 236, 128)),
        "glass": ((34, 46, 92), (64, 76, 124), (126, 112, 148)),
        "bldg": ((68, 66, 102), (104, 92, 120), (148, 122, 132), (206, 162, 142)),
        "wave": (255, 216, 156),
        "night": 0.30, "star": 0.14, "firefly": 0.16, "city_lit": 0.62,
    },
    {
        "key": "tokyo-twilight",
        "name": "Tokyo Twilight",
        "swatch": ("#8aa2f4", "#ff7428"),
        "sky": ((104, 138, 238), (156, 174, 242), (198, 198, 238), (228, 164, 184), (152, 142, 202)),
        "cloud": ((142, 136, 196), (192, 152, 188), (234, 162, 178), (248, 194, 202)),
        "mtn": ((124, 126, 182), (92, 102, 156), (64, 78, 132)),
        "city": ((255, 224, 132), (178, 224, 255)),
        "lake": ((86, 96, 156), (118, 118, 176), (168, 132, 172), (224, 162, 182), (255, 214, 222)),
        "sand": ((104, 94, 118), (144, 126, 142), (48, 48, 72)),
        "leaf": ((30, 32, 42), (56, 48, 52), (88, 66, 62), (126, 86, 74), (174, 126, 116)),
        "bark": ((40, 28, 40), (74, 52, 62), (118, 84, 88)),
        "grass": ((28, 46, 60), (46, 70, 70), (74, 92, 78), (104, 112, 88), (140, 130, 106), (184, 158, 134)),
        "flower": ((248, 168, 196), (255, 218, 226)),
        "wood": ((58, 30, 38), (98, 50, 54), (142, 76, 72), (204, 122, 114)),
        "iron": ((26, 28, 46), (58, 62, 86)),
        "concrete": ((72, 70, 92), (106, 102, 124), (146, 138, 158)),
        "vessel": ((244, 206, 216), (146, 130, 164), (86, 52, 58), (164, 106, 98), (50, 118, 140), (100, 168, 184)),
        "tower": ((150, 22, 28), (236, 72, 22), (255, 148, 28), (255, 236, 116)),
        "glass": ((24, 48, 112), (54, 78, 138), (98, 116, 166)),
        "bldg": ((58, 68, 112), (92, 96, 138), (136, 130, 158), (178, 168, 186)),
        "wave": (255, 210, 232),
        "night": 0.46, "star": 0.28, "firefly": 0.30, "city_lit": 0.86,
    },
    {
        "key": "blue-hour",
        "name": "Blue Hour",
        "swatch": ("#2a54b8", "#78acff"),
        "sky": ((18, 30, 72), (32, 54, 106), (52, 82, 140), (84, 114, 168), (116, 146, 194)),
        "cloud": ((38, 58, 104), (66, 92, 142), (104, 134, 182), (144, 174, 218)),
        "mtn": ((48, 72, 118), (34, 54, 96), (22, 38, 74)),
        "city": ((255, 218, 124), (164, 228, 255)),
        "lake": ((32, 56, 98), (48, 78, 124), (74, 108, 158), (118, 156, 204), (186, 222, 255)),
        "sand": ((58, 70, 90), (84, 98, 118), (30, 38, 56)),
        "leaf": ((12, 24, 40), (22, 44, 58), (38, 70, 80), (64, 106, 114), (96, 144, 152)),
        "bark": ((24, 24, 38), (46, 48, 66), (74, 78, 98)),
        "grass": ((14, 34, 48), (24, 54, 62), (38, 76, 76), (54, 96, 90), (76, 118, 110), (110, 152, 144)),
        "flower": ((196, 152, 196), (206, 226, 236)),
        "wood": ((38, 26, 36), (68, 44, 52), (100, 66, 70), (148, 106, 108)),
        "iron": ((18, 22, 36), (42, 52, 72)),
        "concrete": ((48, 60, 78), (74, 88, 108), (104, 122, 142)),
        "vessel": ((196, 212, 232), (108, 126, 156), (64, 46, 54), (124, 92, 86), (38, 126, 150), (86, 178, 196)),
        "tower": ((148, 20, 28), (242, 76, 22), (255, 154, 30), (255, 240, 124)),
        "glass": ((16, 32, 78), (34, 58, 112), (76, 112, 166)),
        "bldg": ((32, 44, 78), (52, 66, 104), (82, 96, 134), (122, 136, 166)),
        "wave": (190, 232, 255),
        "night": 0.74, "star": 0.70, "firefly": 0.74, "city_lit": 0.96,
    },
    {
        "key": "starlit-night",
        "name": "Starlit Night",
        "swatch": ("#142458", "#ffe47a"),
        "sky": ((6, 10, 26), (10, 18, 44), (16, 28, 62), (24, 42, 80), (36, 56, 98)),
        "cloud": ((16, 26, 52), (28, 42, 76), (44, 62, 98), (64, 86, 126)),
        "mtn": ((22, 36, 68), (16, 26, 52), (10, 18, 38)),
        "city": ((255, 224, 126), (156, 230, 255)),
        "lake": ((10, 20, 44), (18, 32, 64), (28, 48, 86), (56, 86, 130), (204, 236, 255)),
        "sand": ((34, 44, 60), (50, 62, 80), (20, 26, 40)),
        "leaf": ((6, 16, 26), (14, 32, 42), (24, 52, 60), (44, 84, 90), (72, 122, 124)),
        "bark": ((16, 16, 26), (32, 34, 48), (54, 58, 74)),
        "grass": ((8, 22, 34), (14, 36, 44), (24, 54, 56), (34, 70, 68), (48, 86, 82), (76, 118, 108)),
        "flower": ((166, 138, 178), (184, 212, 224)),
        "wood": ((28, 18, 26), (50, 34, 40), (78, 52, 54), (120, 86, 82)),
        "iron": ((12, 16, 26), (32, 40, 56)),
        "concrete": ((32, 42, 56), (52, 64, 80), (78, 94, 112)),
        "vessel": ((176, 194, 216), (92, 110, 138), (52, 36, 42), (104, 78, 72), (32, 120, 142), (78, 172, 190)),
        "tower": ((156, 24, 26), (248, 82, 20), (255, 162, 32), (255, 244, 134)),
        "glass": ((10, 20, 48), (22, 42, 82), (56, 94, 142)),
        "bldg": ((18, 26, 50), (32, 42, 70), (52, 64, 92), (82, 94, 122)),
        "wave": (204, 240, 255),
        "night": 1.0, "star": 1.0, "firefly": 1.0, "city_lit": 1.0,
    },
    {
        "key": "moonlit-mist",
        "name": "Moonlit Mist",
        "swatch": ("#3e8eb4", "#d6f8ff"),
        "sky": ((12, 24, 44), (22, 42, 68), (38, 66, 94), (62, 98, 124), (92, 132, 154)),
        "cloud": ((34, 58, 82), (58, 90, 116), (94, 132, 156), (138, 180, 200)),
        "mtn": ((44, 76, 102), (30, 56, 80), (20, 40, 60)),
        "city": ((255, 228, 148), (176, 244, 255)),
        "lake": ((28, 62, 86), (46, 86, 112), (76, 124, 148), (128, 180, 198), (228, 254, 255)),
        "sand": ((58, 78, 88), (88, 112, 120), (28, 42, 52)),
        "leaf": ((10, 24, 34), (20, 48, 56), (38, 80, 84), (70, 124, 124), (112, 174, 172)),
        "bark": ((20, 24, 34), (42, 52, 64), (72, 86, 98)),
        "grass": ((12, 36, 46), (24, 58, 62), (40, 86, 82), (58, 108, 98), (80, 132, 118), (120, 172, 154)),
        "flower": ((184, 172, 204), (212, 244, 244)),
        "wood": ((34, 28, 34), (62, 48, 52), (94, 72, 70), (146, 120, 112)),
        "iron": ((16, 24, 34), (42, 56, 68)),
        "concrete": ((48, 66, 76), (78, 100, 112), (114, 140, 150)),
        "vessel": ((214, 238, 244), (124, 156, 172), (62, 52, 54), (128, 106, 94), (46, 158, 172), (102, 210, 218)),
        "tower": ((142, 34, 42), (224, 88, 44), (252, 172, 76), (255, 242, 168)),
        "glass": ((18, 40, 62), (38, 70, 96), (88, 132, 156)),
        "bldg": ((28, 48, 66), (48, 72, 92), (78, 104, 122), (118, 144, 158)),
        "wave": (228, 255, 255),
        "night": 0.86, "star": 0.86, "firefly": 0.84, "city_lit": 0.90,
    },
    {
        "key": "first-light",
        "name": "First Light",
        "swatch": ("#5c78c8", "#ffbe9e"),
        "sky": ((44, 62, 118), (82, 92, 146), (138, 134, 174), (206, 168, 170), (248, 196, 162)),
        "cloud": ((108, 106, 144), (156, 142, 164), (218, 182, 174), (255, 220, 190)),
        "mtn": ((108, 122, 158), (82, 100, 138), (58, 76, 112)),
        "city": ((255, 226, 168), (222, 228, 240)),
        "lake": ((92, 116, 148), (124, 142, 164), (176, 170, 174), (226, 202, 186), (255, 228, 198)),
        "sand": ((116, 112, 116), (152, 144, 138), (50, 56, 70)),
        "leaf": ((24, 42, 52), (42, 68, 68), (68, 102, 82), (114, 136, 104), (172, 174, 134)),
        "bark": ((42, 34, 40), (76, 62, 64), (118, 96, 88)),
        "grass": ((32, 64, 64), (52, 92, 72), (82, 120, 78), (112, 144, 88), (146, 164, 108), (188, 192, 138)),
        "flower": ((246, 178, 182), (255, 228, 204)),
        "wood": ((58, 34, 34), (96, 56, 48), (138, 80, 64), (198, 126, 98)),
        "iron": ((28, 32, 46), (60, 66, 82)),
        "concrete": ((78, 84, 92), (108, 112, 118), (144, 144, 146)),
        "vessel": ((252, 232, 218), (168, 170, 186), (92, 62, 56), (168, 120, 92), (46, 132, 140), (96, 180, 182)),
        "tower": ((156, 36, 36), (232, 84, 48), (252, 186, 138), (255, 236, 186)),
        "glass": ((42, 58, 102), (76, 92, 138), (138, 138, 172)),
        "bldg": ((74, 82, 118), (114, 114, 142), (162, 152, 164), (214, 192, 182)),
        "wave": (255, 234, 210),
        "night": 0.34, "star": 0.24, "firefly": 0.16, "city_lit": 0.48,
    },
    {
        "key": "morning-mist",
        "name": "Morning Mist",
        "swatch": ("#b8e4f0", "#ffd4d8"),
        "sky": ((156, 202, 224), (190, 218, 230), (222, 228, 232), (244, 230, 226), (255, 230, 220)),
        "cloud": ((192, 206, 220), (222, 226, 232), (246, 238, 236), (255, 246, 242)),
        "mtn": ((166, 194, 212), (136, 170, 192), (108, 148, 174)),
        "city": ((254, 248, 244), (228, 234, 238)),
        "lake": ((156, 190, 206), (186, 210, 218), (218, 226, 228), (240, 238, 236), (255, 246, 242)),
        "sand": ((172, 170, 166), (206, 200, 190), (78, 86, 94)),
        "leaf": ((36, 68, 70), (54, 100, 84), (78, 134, 96), (128, 174, 114), (178, 208, 148)),
        "bark": ((60, 52, 52), (96, 84, 78), (134, 118, 104)),
        "grass": ((48, 106, 82), (72, 134, 88), (106, 164, 90), (140, 186, 98), (180, 208, 124), (214, 228, 152)),
        "flower": ((248, 176, 190), (255, 244, 230)),
        "wood": ((74, 46, 42), (114, 68, 56), (150, 90, 70), (196, 130, 102)),
        "iron": ((38, 46, 58), (74, 86, 98)),
        "concrete": ((98, 110, 114), (130, 142, 144), (164, 174, 172)),
        "vessel": ((254, 250, 246), (196, 210, 220), (112, 76, 66), (180, 136, 102), (48, 154, 158), (96, 198, 198)),
        "tower": ((160, 44, 42), (226, 76, 52), (252, 244, 240), (255, 228, 202)),
        "glass": ((78, 112, 156), (116, 148, 186), (178, 202, 224)),
        "bldg": ((136, 156, 178), (174, 188, 202), (214, 218, 224), (246, 238, 234)),
        "wave": (255, 246, 248),
        "night": 0.06, "star": 0.0, "firefly": 0.0, "city_lit": 0.08,
    },
    {
        "key": "spring-clear",
        "name": "Spring Clear",
        "swatch": ("#86e0d8", "#a8e678"),
        "sky": ((140, 214, 222), (174, 228, 230), (206, 238, 232), (232, 246, 230), (246, 250, 230)),
        "cloud": ((188, 220, 222), (220, 236, 234), (244, 248, 238), (254, 253, 242)),
        "mtn": ((152, 202, 208), (116, 176, 188), (88, 150, 168)),
        "city": ((252, 254, 246), (220, 238, 236)),
        "lake": ((128, 196, 202), (158, 214, 216), (192, 232, 228), (226, 246, 238), (254, 255, 242)),
        "sand": ((172, 176, 154), (212, 212, 188), (76, 90, 96)),
        "leaf": ((32, 70, 66), (48, 104, 78), (68, 140, 86), (126, 186, 96), (184, 220, 128)),
        "bark": ((60, 52, 46), (96, 86, 68), (134, 122, 96)),
        "grass": ((42, 108, 76), (64, 138, 80), (100, 172, 80), (138, 196, 82), (186, 220, 106), (222, 238, 138)),
        "flower": ((244, 172, 186), (254, 248, 218)),
        "wood": ((72, 46, 36), (116, 70, 46), (156, 92, 58), (200, 132, 86)),
        "iron": ((36, 48, 56), (72, 88, 98)),
        "concrete": ((96, 114, 108), (130, 146, 138), (164, 178, 164)),
        "vessel": ((252, 254, 244), (190, 214, 216), (114, 78, 56), (184, 140, 86), (36, 168, 162), (88, 214, 204)),
        "tower": ((156, 34, 30), (228, 66, 36), (252, 252, 244), (255, 232, 166)),
        "glass": ((62, 114, 168), (102, 156, 204), (168, 214, 238)),
        "bldg": ((132, 160, 180), (174, 194, 206), (212, 224, 230), (246, 246, 234)),
        "wave": (238, 255, 246),
        "night": 0.0, "star": 0.0, "firefly": 0.0, "city_lit": 0.0,
    },
)


@dataclass
class PixelSpark:
    kind: str  # "glint" | "leaf" | "firefly" | "bird"
    x: float
    y: float
    vx: float
    vy: float
    age: float
    max_age: float
    phase: float


class MoodWaveCycle:
    """
    Automatic 5.0-second atmospheric cycle sweeping diagonally across the
    pixel grid using a crisp 4x4 ordered-dither transition band.
    """

    def __init__(self, start_mood: int = 0, beat_interval: float = 5.0) -> None:
        self.prev_idx = start_mood % len(MOOD_PALETTES)
        self.cur_idx = self.prev_idx
        self.beat_interval = beat_interval
        self.beat_timer = 0.0
        self.beat_count = 1
        self.wave_pos = 2.4
        self.wave_active = False
        self.wave_speed = 0.92

    def trigger_beat(self) -> None:
        self.prev_idx = self.cur_idx
        self.cur_idx = (self.cur_idx + 1) % len(MOOD_PALETTES)
        self.wave_pos = -0.18
        self.wave_active = True
        self.beat_timer = 0.0
        self.beat_count += 1

    def jump_to_mood(self, idx: int) -> None:
        self.prev_idx = self.cur_idx
        self.cur_idx = idx % len(MOOD_PALETTES)
        self.wave_pos = -0.18
        self.wave_active = True
        self.beat_timer = 0.0
        self.beat_count += 1

    def update(self, dt: float) -> bool:
        hit = False
        self.beat_timer += dt
        if self.beat_timer >= self.beat_interval:
            self.trigger_beat()
            hit = True
        if self.wave_active:
            self.wave_pos += dt * self.wave_speed
            if self.wave_pos >= 2.08:
                self.wave_active = False
                self.prev_idx = self.cur_idx
        return hit

    def pick_mood_for_pixel(self, sx: float, sy: float, px: int, py: int) -> tuple[int, bool]:
        if not self.wave_active:
            return (self.cur_idx, False)
        diag = sx * 0.72 + sy * 0.44
        diff = self.wave_pos - diag
        if diff >= 0.09:
            return (self.cur_idx, False)
        if diff <= -0.09:
            return (self.prev_idx, False)
        if abs(diff) < 0.011:
            return (self.cur_idx, True)
        t = (diff + 0.09) / 0.18
        bayer = (BAYER4[py & 3][px & 3] + 0.5) / 16.0
        return (self.cur_idx if t > bayer else self.prev_idx, False)


# Tokyo skyline block definitions: (x0, x1, top_y, tier [0=far, 1=mid, 2=near], has_beacon)
TOKYO_BUILDINGS: tuple[tuple[float, float, float, int, bool], ...] = (
    (0.02, 0.05, 0.58, 0, False),
    (0.06, 0.09, 0.61, 0, False),
    (0.10, 0.14, 0.59, 0, False),
    (0.20, 0.23, 0.55, 0, True),
    (0.28, 0.32, 0.60, 0, False),
    (0.32, 0.36, 0.56, 0, True),
    (0.43, 0.48, 0.55, 1, True),
    (0.49, 0.53, 0.62, 0, False),
    (0.64, 0.68, 0.64, 0, False),
    (0.84, 0.88, 0.59, 0, False),
    (0.89, 0.94, 0.62, 0, False),
    (0.95, 0.99, 0.57, 0, True),
    # Midground urban mass
    (0.14, 0.21, 0.74, 1, False),
    (0.22, 0.29, 0.72, 1, False),
    (0.29, 0.36, 0.76, 1, False),
    (0.38, 0.44, 0.70, 2, False),
    (0.42, 0.49, 0.82, 2, False),
    (0.49, 0.55, 0.78, 1, False),
    (0.55, 0.62, 0.80, 1, False),
    (0.79, 0.85, 0.74, 1, False),
    (0.86, 0.94, 0.76, 2, False),
    (0.93, 1.00, 0.70, 2, False),
    # Foreground left office tower
    (0.00, 0.055, 0.72, 2, False),
    (0.04, 0.165, 0.79, 2, False),
)


class DualScenePixelSimulation:
    """
    Shared 16-bit / 32-bit retro RPG simulation driving both Lakeside Park
    and Tokyo Tower Twilight with automatic 5.0-second mood shifts.
    """

    def __init__(
        self,
        scene: str = "lakeside",
        mood_idx: int | None = None,
        beat_interval: float = 5.0,
        seed: int | None = None,
    ) -> None:
        self.rng = random.Random(seed)
        self.scene = scene if scene in ("lakeside", "tokyo") else "lakeside"
        start_mood = mood_idx if mood_idx is not None else (5 if self.scene == "tokyo" else 0)
        self.sim_time = 0.0
        self.wind_gust = 0.0
        self.wind_phase = 0.0
        self.sailboat_x = 0.018
        self.barge_x = 0.252
        self.contrail_drift = 0.0
        self.cycle = MoodWaveCycle(start_mood=start_mood, beat_interval=beat_interval)
        self.sparks: list[PixelSpark] = []
        self.spark_acc = 0.0

    def trigger_gust(self) -> None:
        self.wind_gust = min(1.8, self.wind_gust + 1.2)

    def step(self, dt: float) -> None:
        dt = min(dt, 0.05)
        self.sim_time += dt
        self.wind_phase += dt * (1.28 + self.wind_gust * 0.85)
        self.wind_gust *= math.exp(-1.15 * dt)
        self.contrail_drift = (self.contrail_drift + dt * 0.0025) % 0.18
        beat_hit = self.cycle.update(dt)
        if beat_hit:
            self.wind_gust = min(1.25, self.wind_gust + 0.45)

        self.sailboat_x += dt * 0.0040
        if self.sailboat_x > 1.06:
            self.sailboat_x = -0.05
        self.barge_x = 0.252 + 0.007 * math.sin(self.sim_time * 0.22)


class DualSceneHalfBlockRenderer:
    """
    True-Color Unicode half-block (▀) terminal renderer supporting both
    [1] Lakeside Park and [2] Tokyo Tower Twilight on a strict square pixel grid.
    """

    def __init__(self, cols: int, rows: int) -> None:
        self.cols = cols
        self.rows = rows
        self.px_w = cols
        self.px_h = rows * 2
        self.prev_cells: list[str] = []

    def resize(self, cols: int, rows: int) -> None:
        self.cols = cols
        self.rows = rows
        self.px_w = cols
        self.px_h = rows * 2
        self.prev_cells = []

    def _sample_tokyo(self, sim: DualScenePixelSimulation, x: int, y: int) -> tuple[int, int, int]:
        w, h = self.px_w, self.px_h
        u = (x + 0.5) / w
        v = (y + 0.5) / h
        t = sim.sim_time
        bayer = (BAYER4[y & 3][x & 3] + 0.5) / 16.0

        mood_idx, is_front = sim.cycle.pick_mood_for_pixel(u, v, x, y)
        pal = MOOD_PALETTES[mood_idx]
        if is_front:
            return pal["wave"]  # type: ignore[return-value]

        sky_r: tuple[tuple[int, int, int], ...] = pal["sky"]  # type: ignore[assignment]
        cloud_r: tuple[tuple[int, int, int], ...] = pal["cloud"]  # type: ignore[assignment]
        tower_r: tuple[tuple[int, int, int], ...] = pal["tower"]  # type: ignore[assignment]
        glass_r: tuple[tuple[int, int, int], ...] = pal["glass"]  # type: ignore[assignment]
        bldg_r: tuple[tuple[int, int, int], ...] = pal["bldg"]  # type: ignore[assignment]
        city_r: tuple[tuple[int, int, int], ...] = pal["city"]  # type: ignore[assignment]
        leaf_r: tuple[tuple[int, int, int], ...] = pal["leaf"]  # type: ignore[assignment]
        city_lit = float(pal["city_lit"])

        # 1. Twilight sky gradient with selective ordered Bayer dithering
        sky_f = clamp(v / 0.62, 0.0, 0.999) * 4.0
        si = min(3, int(sky_f))
        rgb = sky_r[si + (1 if (sky_f - si) > bayer else 0)]

        # 2. Coral-rose twilight cloud band streaming across mid-horizon
        if 0.34 <= v <= 0.53:
            ribbon = math.exp(-((v - (0.445 + 0.014 * math.sin(u * 5.0))) / 0.042) ** 2)
            if ribbon > 0.32:
                rgb = cloud_r[3 if ribbon > 0.70 else 2]

        # 3. Diagonal pink airplane contrail upper-left of Tokyo Tower
        if 0.64 <= u <= 0.752 and 0.13 <= v <= 0.25:
            cy = 0.240 - (u - 0.655) * 0.98
            if abs(v - cy) < 0.008:
                rgb = cloud_r[3]

        # 4. City skyline buildings & Atago dark-blue glass tower
        if 0.550 <= u <= 0.626 and 0.435 <= v <= 0.80:
            notch = abs(u - 0.588) < 0.012 and v < 0.452
            if not notch:
                rgb = glass_r[0] if u < 0.578 else (glass_r[2] if u > 0.614 else glass_r[1])
                if city_lit > 0.20 and (y & 1) == 0 and hash2(x >> 1, y >> 1) > 0.68:
                    rgb = city_r[1] if (x & 2) else city_r[0]
        else:
            for bx0, bx1, top_y, tier, _beacon in TOKYO_BUILDINGS:
                if bx0 <= u <= bx1 and v >= top_y:
                    rgb = bldg_r[min(3, tier + (1 if u > (bx0 + bx1) * 0.62 else 0))]
                    if city_lit > 0.20 and v > top_y + 0.02 and (y & 1) == 0 and hash2(x >> 1, y >> 1) > 0.72:
                        rgb = city_r[0] if hash2(x, y) > 0.35 else city_r[1]

        # 5. Hero Tokyo Tower (xCenter = 0.753, sweeping Eiffel legs, Main & Top Decks, spire)
        tx = 0.753
        du = abs(u - tx)
        if 0.018 <= v <= 0.985 and du < 0.115:
            if v < 0.245:
                hw = 0.003 if v < 0.115 else 0.0065
                if du <= hw:
                    rgb = (255, 72, 68) if (v < 0.04 and math.sin(t * 5.0) > 0.0) else (tower_r[2] if v > 0.15 else tower_r[1])
            elif v < 0.285:
                if du <= 0.015:
                    rgb = tower_r[0] if (v < 0.258 or v > 0.275) else tower_r[3]
            elif v < 0.605:
                st = (v - 0.285) / 0.320
                hw = 0.009 + 0.018 * (st ** 1.35)
                if du <= hw:
                    band = int(st * 5.0) & 1
                    is_edge = du >= hw - 0.0045
                    is_truss = ((x + y) % 4 == 0) or ((x - y) % 4 == 0)
                    if is_edge or is_truss:
                        rgb = tower_r[2] if (city_lit > 0.45 and du < hw * 0.55) else (tower_r[1] if band == 0 else tower_r[2])
            elif v < 0.665:
                if du <= 0.027:
                    rgb = tower_r[0] if v < 0.622 else (tower_r[3] if (0.630 <= v <= 0.648 and (x & 1) == 0) else tower_r[1])
            else:
                lt = (v - 0.665) / 0.320
                hw = 0.024 + 0.084 * (lt ** 1.72)
                arch_hw = 0.056 * (max(0.0, (v - 0.765) / 0.220) ** 1.15)
                if du <= hw and du >= arch_hw:
                    is_outer = du >= hw - 0.006 or du <= arch_hw + 0.005
                    is_truss = ((x + y) % 4 == 0) or ((x - y) % 4 == 0)
                    if is_outer or is_truss or city_lit > 0.4:
                        if city_lit > 0.40:
                            glow = clamp(lt * 1.15 + (1.0 - du / max(0.001, hw)) * 0.45, 0.0, 1.0)
                            rgb = tower_r[3] if glow > 0.85 else (tower_r[2] if glow > 0.50 else tower_r[1])
                        else:
                            rgb = tower_r[1] if (int(lt * 4.0) & 1) == 0 else tower_r[2]

        # 6. Bottom foreground park treetops
        if v >= 0.92 and 0.36 <= u <= 0.98:
            can_y = 0.945 - 0.020 * math.sin(u * 28.0)
            if v >= can_y:
                rgb = leaf_r[0 if v > 0.965 else 2]

        return rgb

    def _sample_lakeside(self, sim: DualScenePixelSimulation, x: int, y: int) -> tuple[int, int, int]:
        w, h = self.px_w, self.px_h
        u = (x + 0.5) / w
        v = (y + 0.5) / h
        t = sim.sim_time
        bayer = (BAYER4[y & 3][x & 3] + 0.5) / 16.0

        mood_idx, is_front = sim.cycle.pick_mood_for_pixel(u, v, x, y)
        pal = MOOD_PALETTES[mood_idx]
        if is_front:
            return pal["wave"]  # type: ignore[return-value]

        sky_r: tuple[tuple[int, int, int], ...] = pal["sky"]  # type: ignore[assignment]
        mtn_r: tuple[tuple[int, int, int], ...] = pal["mtn"]  # type: ignore[assignment]
        lake_r: tuple[tuple[int, int, int], ...] = pal["lake"]  # type: ignore[assignment]
        sand_r: tuple[tuple[int, int, int], ...] = pal["sand"]  # type: ignore[assignment]
        grass_r: tuple[tuple[int, int, int], ...] = pal["grass"]  # type: ignore[assignment]
        wood_r: tuple[tuple[int, int, int], ...] = pal["wood"]  # type: ignore[assignment]
        iron_r: tuple[tuple[int, int, int], ...] = pal["iron"]  # type: ignore[assignment]
        conc_r: tuple[tuple[int, int, int], ...] = pal["concrete"]  # type: ignore[assignment]
        bark_r: tuple[tuple[int, int, int], ...] = pal["bark"]  # type: ignore[assignment]
        leaf_r: tuple[tuple[int, int, int], ...] = pal["leaf"]  # type: ignore[assignment]

        sky_f = clamp(v / 0.46, 0.0, 0.999) * 4.0
        si = min(3, int(sky_f))
        rgb = sky_r[si + (1 if (sky_f - si) > bayer else 0)]

        m_far = 0.454 - 0.020 * math.cos((u - 0.14) * 5.0)
        if m_far <= v < 0.506:
            rgb = mtn_r[0]
        grass_y = 0.618 + 0.036 * smoothstep(0.24, 0.88, u)
        if 0.506 <= v < grass_y:
            wt = clamp((v - 0.506) / max(0.01, grass_y - 0.506), 0.0, 1.0)
            rip = 0.5 + 0.5 * math.sin(u * 38.0 - t * 2.0 + math.sin(v * 58.0 + t * 1.3) * 1.4)
            wf = clamp((1.0 - wt) * 2.2 + rip * 1.5, 0.0, 3.99)
            wi = min(3, int(wf))
            rgb = lake_r[wi + (1 if (wf - wi) > bayer else 0)]
            if abs(v - 0.546) <= 0.005:
                rgb = sand_r[1]
        elif v >= grass_y:
            patch = hash2(x // 4, y // 2)
            in_sh = math.hypot((u - 0.22) / 0.34, (v - 0.81) / 0.13) < 0.95
            rgb = grass_r[0 if in_sh else (4 if patch > 0.55 else 3)]

        # Wooden park bench & concrete footings
        for bx0, bx1, by0, by1 in ((0.402, 0.454, 0.770, 0.850), (0.640, 0.692, 0.798, 0.890)):
            if bx0 <= u <= bx1 and by0 <= v <= by1:
                rgb = conc_r[1 if u > (bx0 + bx1) * 0.45 else 0]
        if 0.376 <= u <= 0.694:
            bu = clamp((u - 0.376) / 0.316, 0.0, 1.0)
            top_y = 0.667 + 0.029 * bu
            bot_y = 0.766 + 0.030 * bu
            if top_y <= v <= bot_y:
                bv = (v - top_y) / max(0.001, bot_y - top_y)
                if any(abs(bu - (su + bv * 0.032)) < 0.018 for su in (0.10, 0.47, 0.89)):
                    rgb = iron_r[0]
                else:
                    sf = (bv * 4.0) % 1.0
                    rgb = wood_r[0] if sf > 0.85 else (wood_r[3] if sf < 0.22 else wood_r[2])

        # Hero tree trunk & canopy silhouette
        if 0.25 <= v <= 0.73 and abs(u - 0.182) <= 0.012:
            rgb = bark_r[1]
        if u < 0.44 and v < 0.36 and math.hypot((u - 0.17) / 0.25, (v - 0.14) / 0.20) < 1.0:
            rgb = leaf_r[3 if v < 0.12 else 1]

        return rgb

    def render_frame(self, sim: DualScenePixelSimulation) -> str:
        cols, rows = self.cols, self.rows
        sampler = self._sample_tokyo if sim.scene == "tokyo" else self._sample_lakeside
        cells: list[str] = [""] * (cols * rows)
        for ry in range(rows):
            y_top = ry * 2
            y_bot = y_top + 1
            off = ry * cols
            for x in range(cols):
                tr, tg, tb = sampler(sim, x, y_top)
                br, bg, bb = sampler(sim, x, y_bot)
                cells[off + x] = f"\033[38;2;{tr};{tg};{tb}m\033[48;2;{br};{bg};{bb}m\u2580"

        out: list[str] = []
        if len(self.prev_cells) != len(cells):
            for ry in range(rows):
                out.append(f"\033[{ry + 1};1H")
                out.extend(cells[ry * cols : (ry + 1) * cols])
        else:
            for ry in range(rows):
                off = ry * cols
                x = 0
                while x < cols:
                    idx = off + x
                    if cells[idx] != self.prev_cells[idx]:
                        out.append(f"\033[{ry + 1};{x + 1}H")
                        while x < cols and cells[off + x] != self.prev_cells[off + x]:
                            out.append(cells[off + x])
                            x += 1
                    else:
                        x += 1
        self.prev_cells = cells
        return "".join(out)


def run_animation(
    scene: str = "lakeside",
    fps: float = 30.0,
    mood_key: str | None = None,
    beat_interval: float = 5.0,
    seed: int | None = None,
    max_frames: int | None = None,
) -> None:
    """Run the fullscreen double-buffered 24-bit True Color half-block RPG pixel animation."""
    mood_idx = next((i for i, m in enumerate(MOOD_PALETTES) if m["key"] == mood_key), None) if mood_key else None
    frame_interval = 1.0 / max(1.0, fps)

    term = shutil.get_terminal_size((128, 38))
    cols = max(56, term.columns)
    rows = max(20, term.lines)

    sim = DualScenePixelSimulation(scene=scene, mood_idx=mood_idx, beat_interval=beat_interval, seed=seed)
    renderer = DualSceneHalfBlockRenderer(cols=cols, rows=rows)

    running = True

    def _handle_signal(_signum: int, _frame: object) -> None:
        nonlocal running
        running = False

    prev_sigterm = signal.signal(signal.SIGTERM, _handle_signal)
    stdout = sys.stdout
    try:
        stdout.write("\033[?1049h\033[?25l\033[48;2;0;0;0m\033[2J\033[H")
        stdout.flush()

        last_time = time.perf_counter()
        frames_done = 0
        while running:
            now = time.perf_counter()
            dt = now - last_time
            last_time = now

            cur_term = shutil.get_terminal_size((cols, rows))
            new_cols = max(56, cur_term.columns)
            new_rows = max(20, cur_term.lines)
            if new_cols != cols or new_rows != rows:
                cols, rows = new_cols, new_rows
                renderer.resize(cols, rows)
                stdout.write("\033[48;2;0;0;0m\033[2J")

            sim.step(dt if dt > 0.0 else frame_interval)
            stdout.write(renderer.render_frame(sim))
            stdout.flush()

            frames_done += 1
            if max_frames is not None and frames_done >= max_frames:
                break

            sleep_time = frame_interval - (time.perf_counter() - now)
            if sleep_time > 0.0:
                time.sleep(sleep_time)
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(signal.SIGTERM, prev_sigterm)
        stdout.write("\033[0m\033[?25h\033[?1049l")
        stdout.flush()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Real-time 16-bit / 32-bit Japanese retro RPG pixel-art Lakeside & Tokyo Tower animation"
    )
    parser.add_argument(
        "--scene",
        choices=("lakeside", "tokyo"),
        default="lakeside",
        help="Scene mode: lakeside (default) or tokyo (Tokyo Tower twilight)",
    )
    parser.add_argument("--fps", type=float, default=30.0, help="Target frame rate (default: 30)")
    parser.add_argument(
        "--mood",
        choices=tuple(str(m["key"]) for m in MOOD_PALETTES),
        default=None,
        help="Optional starting atmospheric mood key",
    )
    parser.add_argument(
        "--beat",
        type=float,
        default=5.0,
        help="Seconds between automatic atmospheric transitions (default: 5.0)",
    )
    parser.add_argument("--seed", type=int, default=None, help="Optional RNG seed")
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = parse_args()
    run_animation(
        scene=args.scene,
        fps=args.fps,
        mood_key=args.mood,
        beat_interval=args.beat,
        seed=args.seed,
    )
