#!/usr/bin/env python3
"""
Lakeside Park ASCII — Real-Time 2.5D Atmospheric Generative Landscape
=====================================================================
A pure-Python (standard-library only) 24-bit True Color ANSI terminal engine
recreating a serene lakeside park pixel-art composition in living, high-density
directional ASCII art:

  - Swaying left-foreground tree trunk, forked branches & multi-layer canopy
    casting shifting dappled shadows across a wildflower meadow
  - Iconic 3/4-perspective slatted cedar wooden park bench on concrete footings
  - Sparkling lake water with animated wave glints, sandbar pier & pilings,
    gliding sailboat, and gently bobbing teal crane/excavator barge
  - Distant misty mountain ridges with shore buildings that illuminate at dusk
  - Fluffy drifting cumulus clouds, stars & crescent moon reflection at night
  - Beat-synced 12-mood Time-of-Day & Climate Light Wave sweeping diagonally
    across the scene behind an incandescent wavefront
  - Dual render modes:
      * lakeside (default): rich atmospheric cell-tinted high-contrast ASCII
      * void              : pitch-black (#000000) glowing phosphor ASCII

Usage:
  python3 lakeside_ascii.py
  python3 lakeside_ascii.py --mode void --fps 30
  python3 lakeside_ascii.py --mood golden-hour --beat 5.0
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


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 == e0:
        return 0.0
    t = clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def mix(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def mix_rgb(
    a: tuple[int, int, int],
    b: tuple[int, int, int],
    t: float,
) -> tuple[float, float, float]:
    return (
        a[0] + (b[0] - a[0]) * t,
        a[1] + (b[1] - a[1]) * t,
        a[2] + (b[2] - a[2]) * t,
    )


def hash2(ix: int, iy: int) -> float:
    n = (ix * 374761393 + iy * 668265263) ^ 0x5BF03635
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


# 12 curated lakeside atmospheric time-of-day & climate moods.
# Mood 0 ("Lakeside Noon") matches the exact measured RGB swatches of the
# reference lakeside pixel-art scene.
ATMOSPHERES: tuple[dict[str, object], ...] = (
    {
        "key": "lakeside-noon",
        "name": "Lakeside Noon",
        "swatch": ("#a6dce0", "#9ed068"),
        "sky_top": (196, 224, 224),
        "sky_mid": (224, 238, 228),
        "sky_hor": (249, 241, 222),
        "cloud_lit": (253, 246, 230),
        "cloud_shd": (212, 226, 224),
        "mtn_far": (176, 208, 212),
        "mtn_near": (132, 178, 192),
        "lake_top": (208, 230, 224),
        "lake_bot": (182, 216, 214),
        "lake_glint": (252, 250, 236),
        "sandbar": (210, 208, 186),
        "leaf_dk": (44, 76, 70),
        "leaf_md": (66, 126, 86),
        "leaf_lt": (164, 198, 126),
        "bark_dk": (70, 58, 50),
        "bark_lt": (128, 114, 90),
        "grass_sun": (186, 210, 102),
        "grass_fg": (138, 184, 74),
        "grass_shd": (68, 134, 76),
        "wood_dk": (82, 52, 40),
        "wood_md": (146, 86, 58),
        "wood_lt": (188, 122, 82),
        "iron": (44, 54, 62),
        "concrete_dk": (104, 118, 108),
        "concrete_lt": (154, 166, 152),
        "barge_teal": (48, 156, 150),
        "wavefront": (255, 252, 232),
        "night": 0.0,
        "firefly": 0.0,
        "star": 0.0,
        "city_glow": 0.0,
    },
    {
        "key": "sunlit-breeze",
        "name": "Sunlit Breeze",
        "swatch": ("#68c6f2", "#b8e06a"),
        "sky_top": (122, 198, 236),
        "sky_mid": (182, 226, 240),
        "sky_hor": (244, 246, 232),
        "cloud_lit": (255, 253, 244),
        "cloud_shd": (184, 214, 228),
        "mtn_far": (142, 192, 214),
        "mtn_near": (96, 156, 186),
        "lake_top": (166, 218, 236),
        "lake_bot": (124, 194, 218),
        "lake_glint": (255, 255, 244),
        "sandbar": (214, 210, 182),
        "leaf_dk": (34, 74, 66),
        "leaf_md": (58, 134, 82),
        "leaf_lt": (176, 214, 118),
        "bark_dk": (66, 54, 44),
        "bark_lt": (132, 112, 84),
        "grass_sun": (192, 220, 96),
        "grass_fg": (132, 192, 72),
        "grass_shd": (58, 130, 74),
        "wood_dk": (86, 50, 36),
        "wood_md": (158, 92, 58),
        "wood_lt": (204, 134, 86),
        "iron": (40, 52, 64),
        "concrete_dk": (106, 120, 114),
        "concrete_lt": (162, 174, 166),
        "barge_teal": (36, 174, 168),
        "wavefront": (240, 255, 255),
        "night": 0.0,
        "firefly": 0.0,
        "star": 0.0,
        "city_glow": 0.0,
    },
    {
        "key": "warm-afternoon",
        "name": "Warm Afternoon",
        "swatch": ("#f2c874", "#70b8b0"),
        "sky_top": (152, 198, 218),
        "sky_mid": (218, 224, 206),
        "sky_hor": (255, 230, 184),
        "cloud_lit": (255, 244, 212),
        "cloud_shd": (208, 204, 192),
        "mtn_far": (162, 188, 194),
        "mtn_near": (118, 154, 168),
        "lake_top": (194, 214, 206),
        "lake_bot": (154, 192, 190),
        "lake_glint": (255, 240, 198),
        "sandbar": (214, 198, 164),
        "leaf_dk": (46, 72, 58),
        "leaf_md": (82, 126, 72),
        "leaf_lt": (194, 204, 108),
        "bark_dk": (76, 56, 44),
        "bark_lt": (144, 114, 80),
        "grass_sun": (206, 206, 92),
        "grass_fg": (154, 178, 66),
        "grass_shd": (74, 124, 68),
        "wood_dk": (96, 52, 34),
        "wood_md": (168, 92, 52),
        "wood_lt": (218, 140, 82),
        "iron": (48, 52, 56),
        "concrete_dk": (116, 118, 104),
        "concrete_lt": (168, 166, 144),
        "barge_teal": (58, 152, 140),
        "wavefront": (255, 242, 196),
        "night": 0.05,
        "firefly": 0.0,
        "star": 0.0,
        "city_glow": 0.05,
    },
    {
        "key": "golden-hour",
        "name": "Golden Hour",
        "swatch": ("#ffaa46", "#ffd97d"),
        "sky_top": (118, 148, 188),
        "sky_mid": (228, 186, 146),
        "sky_hor": (255, 204, 124),
        "cloud_lit": (255, 224, 158),
        "cloud_shd": (188, 148, 134),
        "mtn_far": (156, 144, 156),
        "mtn_near": (112, 114, 134),
        "lake_top": (228, 188, 142),
        "lake_bot": (168, 152, 146),
        "lake_glint": (255, 232, 152),
        "sandbar": (202, 172, 132),
        "leaf_dk": (44, 58, 50),
        "leaf_md": (96, 114, 58),
        "leaf_lt": (224, 188, 86),
        "bark_dk": (68, 44, 34),
        "bark_lt": (152, 102, 62),
        "grass_sun": (212, 182, 74),
        "grass_fg": (152, 146, 56),
        "grass_shd": (64, 96, 62),
        "wood_dk": (94, 44, 28),
        "wood_md": (176, 86, 44),
        "wood_lt": (236, 144, 74),
        "iron": (44, 42, 48),
        "concrete_dk": (112, 102, 92),
        "concrete_lt": (172, 152, 126),
        "barge_teal": (62, 138, 132),
        "wavefront": (255, 234, 168),
        "night": 0.14,
        "firefly": 0.0,
        "star": 0.0,
        "city_glow": 0.18,
    },
    {
        "key": "amber-sunset",
        "name": "Amber Sunset",
        "swatch": ("#ff6638", "#7c468c"),
        "sky_top": (74, 72, 128),
        "sky_mid": (196, 104, 102),
        "sky_hor": (255, 152, 78),
        "cloud_lit": (255, 182, 104),
        "cloud_shd": (132, 78, 106),
        "mtn_far": (118, 86, 122),
        "mtn_near": (78, 64, 98),
        "lake_top": (222, 134, 94),
        "lake_bot": (134, 94, 112),
        "lake_glint": (255, 206, 116),
        "sandbar": (162, 114, 92),
        "leaf_dk": (30, 42, 46),
        "leaf_md": (76, 82, 54),
        "leaf_lt": (214, 138, 72),
        "bark_dk": (52, 32, 30),
        "bark_lt": (136, 76, 52),
        "grass_sun": (184, 126, 62),
        "grass_fg": (118, 102, 54),
        "grass_shd": (44, 64, 56),
        "wood_dk": (74, 34, 28),
        "wood_md": (160, 72, 42),
        "wood_lt": (236, 126, 68),
        "iron": (34, 30, 42),
        "concrete_dk": (92, 78, 78),
        "concrete_lt": (152, 118, 104),
        "barge_teal": (54, 116, 122),
        "wavefront": (255, 216, 156),
        "night": 0.30,
        "firefly": 0.12,
        "star": 0.10,
        "city_glow": 0.45,
    },
    {
        "key": "rose-twilight",
        "name": "Rose Twilight",
        "swatch": ("#f074b4", "#5856a8"),
        "sky_top": (54, 54, 112),
        "sky_mid": (156, 94, 146),
        "sky_hor": (244, 146, 166),
        "cloud_lit": (252, 174, 188),
        "cloud_shd": (106, 72, 118),
        "mtn_far": (98, 78, 124),
        "mtn_near": (62, 58, 96),
        "lake_top": (188, 124, 152),
        "lake_bot": (102, 86, 126),
        "lake_glint": (255, 198, 214),
        "sandbar": (132, 104, 116),
        "leaf_dk": (24, 36, 48),
        "leaf_md": (56, 78, 74),
        "leaf_lt": (166, 122, 138),
        "bark_dk": (44, 30, 38),
        "bark_lt": (110, 74, 80),
        "grass_sun": (128, 116, 92),
        "grass_fg": (82, 96, 72),
        "grass_shd": (34, 54, 62),
        "wood_dk": (62, 32, 38),
        "wood_md": (132, 68, 66),
        "wood_lt": (198, 114, 108),
        "iron": (28, 28, 42),
        "concrete_dk": (80, 74, 88),
        "concrete_lt": (132, 118, 132),
        "barge_teal": (58, 114, 132),
        "wavefront": (255, 206, 232),
        "night": 0.48,
        "firefly": 0.32,
        "star": 0.30,
        "city_glow": 0.72,
    },
    {
        "key": "blue-hour",
        "name": "Blue Hour",
        "swatch": ("#2a54b8", "#74a6ff"),
        "sky_top": (20, 34, 78),
        "sky_mid": (46, 78, 138),
        "sky_hor": (108, 138, 188),
        "cloud_lit": (138, 166, 212),
        "cloud_shd": (44, 66, 112),
        "mtn_far": (52, 76, 122),
        "mtn_near": (32, 52, 92),
        "lake_top": (76, 112, 164),
        "lake_bot": (44, 76, 122),
        "lake_glint": (178, 216, 255),
        "sandbar": (78, 92, 112),
        "leaf_dk": (14, 28, 44),
        "leaf_md": (32, 66, 78),
        "leaf_lt": (86, 136, 146),
        "bark_dk": (28, 28, 42),
        "bark_lt": (68, 72, 92),
        "grass_sun": (68, 108, 104),
        "grass_fg": (44, 86, 82),
        "grass_shd": (18, 42, 56),
        "wood_dk": (44, 30, 38),
        "wood_md": (96, 62, 66),
        "wood_lt": (144, 102, 104),
        "iron": (20, 26, 40),
        "concrete_dk": (56, 68, 86),
        "concrete_lt": (96, 114, 134),
        "barge_teal": (44, 132, 154),
        "wavefront": (186, 230, 255),
        "night": 0.72,
        "firefly": 0.68,
        "star": 0.64,
        "city_glow": 0.92,
    },
    {
        "key": "starlit-night",
        "name": "Starlit Night",
        "swatch": ("#142458", "#ffe47a"),
        "sky_top": (6, 10, 28),
        "sky_mid": (14, 24, 56),
        "sky_hor": (34, 52, 94),
        "cloud_lit": (58, 78, 118),
        "cloud_shd": (18, 28, 56),
        "mtn_far": (24, 38, 70),
        "mtn_near": (14, 24, 48),
        "lake_top": (26, 44, 82),
        "lake_bot": (14, 28, 58),
        "lake_glint": (186, 224, 255),
        "sandbar": (46, 56, 72),
        "leaf_dk": (8, 18, 28),
        "leaf_md": (22, 48, 56),
        "leaf_lt": (64, 114, 116),
        "bark_dk": (18, 18, 28),
        "bark_lt": (50, 54, 70),
        "grass_sun": (38, 74, 72),
        "grass_fg": (24, 58, 58),
        "grass_shd": (10, 26, 38),
        "wood_dk": (32, 22, 28),
        "wood_md": (74, 48, 50),
        "wood_lt": (118, 82, 78),
        "iron": (14, 18, 28),
        "concrete_dk": (38, 48, 62),
        "concrete_lt": (74, 88, 106),
        "barge_teal": (36, 128, 146),
        "wavefront": (196, 238, 255),
        "night": 1.0,
        "firefly": 1.0,
        "star": 1.0,
        "city_glow": 1.0,
    },
    {
        "key": "moonlit-mist",
        "name": "Moonlit Mist",
        "swatch": ("#4090b8", "#d2f6ff"),
        "sky_top": (12, 24, 46),
        "sky_mid": (32, 58, 86),
        "sky_hor": (86, 124, 148),
        "cloud_lit": (132, 174, 194),
        "cloud_shd": (38, 64, 88),
        "mtn_far": (48, 82, 106),
        "mtn_near": (28, 54, 76),
        "lake_top": (74, 122, 146),
        "lake_bot": (40, 82, 108),
        "lake_glint": (224, 252, 255),
        "sandbar": (82, 104, 112),
        "leaf_dk": (12, 28, 36),
        "leaf_md": (34, 74, 80),
        "leaf_lt": (106, 168, 168),
        "bark_dk": (24, 28, 36),
        "bark_lt": (68, 82, 92),
        "grass_sun": (68, 118, 108),
        "grass_fg": (42, 90, 82),
        "grass_shd": (16, 44, 52),
        "wood_dk": (38, 32, 36),
        "wood_md": (88, 66, 66),
        "wood_lt": (142, 116, 108),
        "iron": (18, 26, 36),
        "concrete_dk": (56, 74, 84),
        "concrete_lt": (108, 134, 144),
        "barge_teal": (54, 166, 178),
        "wavefront": (224, 255, 255),
        "night": 0.85,
        "firefly": 0.82,
        "star": 0.84,
        "city_glow": 0.88,
    },
    {
        "key": "first-light",
        "name": "First Light",
        "swatch": ("#5c78c8", "#ffbe9e"),
        "sky_top": (48, 68, 126),
        "sky_mid": (132, 136, 176),
        "sky_hor": (246, 192, 162),
        "cloud_lit": (255, 214, 186),
        "cloud_shd": (118, 116, 152),
        "mtn_far": (112, 126, 162),
        "mtn_near": (78, 98, 136),
        "lake_top": (176, 168, 174),
        "lake_bot": (114, 136, 162),
        "lake_glint": (255, 224, 194),
        "sandbar": (148, 140, 136),
        "leaf_dk": (28, 48, 56),
        "leaf_md": (62, 96, 82),
        "leaf_lt": (164, 166, 132),
        "bark_dk": (48, 38, 42),
        "bark_lt": (112, 92, 86),
        "grass_sun": (136, 154, 104),
        "grass_fg": (94, 132, 82),
        "grass_shd": (42, 78, 70),
        "wood_dk": (64, 38, 36),
        "wood_md": (132, 76, 62),
        "wood_lt": (194, 122, 96),
        "iron": (32, 36, 48),
        "concrete_dk": (86, 92, 98),
        "concrete_lt": (138, 140, 142),
        "barge_teal": (54, 136, 142),
        "wavefront": (255, 232, 206),
        "night": 0.34,
        "firefly": 0.16,
        "star": 0.22,
        "city_glow": 0.42,
    },
    {
        "key": "morning-mist",
        "name": "Morning Mist",
        "swatch": ("#b8e4f0", "#ffd4d8"),
        "sky_top": (162, 206, 226),
        "sky_mid": (222, 228, 234),
        "sky_hor": (255, 228, 220),
        "cloud_lit": (255, 244, 240),
        "cloud_shd": (198, 210, 222),
        "mtn_far": (170, 198, 214),
        "mtn_near": (134, 170, 192),
        "lake_top": (218, 226, 228),
        "lake_bot": (184, 210, 218),
        "lake_glint": (255, 244, 240),
        "sandbar": (204, 198, 188),
        "leaf_dk": (42, 74, 72),
        "leaf_md": (74, 128, 96),
        "leaf_lt": (168, 202, 146),
        "bark_dk": (68, 56, 54),
        "bark_lt": (128, 114, 102),
        "grass_sun": (176, 206, 124),
        "grass_fg": (130, 180, 94),
        "grass_shd": (68, 128, 86),
        "wood_dk": (82, 52, 46),
        "wood_md": (144, 86, 68),
        "wood_lt": (192, 126, 98),
        "iron": (44, 52, 64),
        "concrete_dk": (108, 118, 118),
        "concrete_lt": (158, 168, 166),
        "barge_teal": (54, 158, 160),
        "wavefront": (255, 244, 248),
        "night": 0.06,
        "firefly": 0.0,
        "star": 0.0,
        "city_glow": 0.08,
    },
    {
        "key": "spring-clear",
        "name": "Spring Clear",
        "swatch": ("#88e0d8", "#a8e67a"),
        "sky_top": (146, 218, 224),
        "sky_mid": (202, 238, 232),
        "sky_hor": (244, 248, 230),
        "cloud_lit": (254, 252, 240),
        "cloud_shd": (194, 224, 224),
        "mtn_far": (158, 206, 210),
        "mtn_near": (112, 174, 186),
        "lake_top": (190, 232, 228),
        "lake_bot": (156, 214, 214),
        "lake_glint": (254, 255, 242),
        "sandbar": (212, 212, 188),
        "leaf_dk": (38, 78, 68),
        "leaf_md": (62, 136, 86),
        "leaf_lt": (174, 214, 128),
        "bark_dk": (68, 58, 48),
        "bark_lt": (128, 118, 92),
        "grass_sun": (184, 218, 108),
        "grass_fg": (132, 192, 82),
        "grass_shd": (60, 134, 78),
        "wood_dk": (80, 52, 38),
        "wood_md": (148, 88, 56),
        "wood_lt": (194, 128, 84),
        "iron": (42, 54, 62),
        "concrete_dk": (104, 120, 112),
        "concrete_lt": (156, 170, 158),
        "barge_teal": (40, 170, 162),
        "wavefront": (236, 255, 244),
        "night": 0.0,
        "firefly": 0.0,
        "star": 0.0,
        "city_glow": 0.0,
    },
)


@dataclass
class AmbientSpark:
    kind: str  # "glint" | "leaf" | "firefly" | "bird"
    x: float
    y: float
    vx: float
    vy: float
    age: float
    max_age: float
    phase: float
    glyph: str


class AtmosphereWaveEngine:
    """
    Beat-synced diagonal light wave that propagates smoothly across the
    lakeside landscape, transitioning between 12 time-of-day moods behind an
    incandescent wavefront.
    """

    def __init__(self, start_mood: int = 0, beat_interval: float = 5.5) -> None:
        self.prev_idx = start_mood % len(ATMOSPHERES)
        self.cur_idx = self.prev_idx
        self.beat_interval = beat_interval
        self.beat_timer = 0.0
        self.beat_count = 1
        self.wave_pos = 2.2
        self.wave_active = False
        self.wave_speed = 0.72

    def trigger_beat(self) -> None:
        self.prev_idx = self.cur_idx
        self.cur_idx = (self.cur_idx + 1) % len(ATMOSPHERES)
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
            if self.wave_pos >= 1.95:
                self.wave_active = False
                self.prev_idx = self.cur_idx
        return hit

    def sample_blend(self, u: float, v: float) -> tuple[float, float]:
        """Return (blend_t, wavefront_glow) for normalized diagonal coord."""
        if not self.wave_active:
            return (1.0, 0.0)
        diag = u * 0.72 + v * 0.42
        dist = self.wave_pos - diag
        blend = smoothstep(-0.14, 0.14, dist)
        front = math.exp(-((dist / 0.085) ** 2))
        return (blend, front)


# Procedural canopy leaf clusters matching the uploaded pixel art silhouette
# (cx, cy, rx, ry, tone_bias, sway_phase) in normalized reference coordinates.
TREE_CANOPY_CLUSTERS: tuple[tuple[float, float, float, float, float, float], ...] = (
    (0.03, 0.04, 0.11, 0.070, 0.55, 0.1),
    (0.14, 0.03, 0.13, 0.075, 0.65, 0.7),
    (0.27, 0.02, 0.13, 0.072, 0.75, 1.3),
    (0.39, 0.04, 0.10, 0.062, 0.82, 2.0),
    (0.05, 0.12, 0.11, 0.074, 0.42, 2.6),
    (0.17, 0.10, 0.12, 0.078, 0.52, 3.2),
    (0.29, 0.11, 0.11, 0.072, 0.68, 3.8),
    (0.41, 0.11, 0.08, 0.055, 0.76, 4.4),
    (0.03, 0.20, 0.09, 0.060, 0.48, 5.0),
    (0.13, 0.19, 0.10, 0.066, 0.35, 5.5),
    (0.24, 0.18, 0.10, 0.065, 0.45, 0.4),
    (0.35, 0.19, 0.09, 0.062, 0.65, 1.1),
    (0.07, 0.27, 0.07, 0.048, 0.62, 1.8),
    (0.16, 0.27, 0.06, 0.042, 0.38, 2.5),
    (0.29, 0.26, 0.07, 0.050, 0.52, 3.1),
    (0.37, 0.25, 0.06, 0.042, 0.72, 3.9),
    (0.26, 0.34, 0.052, 0.044, 0.58, 4.6),
    (0.30, 0.38, 0.038, 0.036, 0.66, 5.2),
    (0.02, 0.29, 0.045, 0.036, 0.64, 5.9),
    (0.12, 0.31, 0.040, 0.030, 0.50, 0.9),
)

# Cumulus cloud puffs: (base_x, y, rx, ry, speed, shade_bias)
CLOUD_PUFFS: tuple[tuple[float, float, float, float, float, float], ...] = (
    (0.56, 0.06, 0.09, 0.045, 0.0045, 0.85),
    (0.64, 0.08, 0.08, 0.040, 0.0045, 0.75),
    (0.84, 0.12, 0.11, 0.068, 0.0062, 0.92),
    (0.94, 0.08, 0.12, 0.080, 0.0062, 0.96),
    (0.99, 0.16, 0.09, 0.062, 0.0062, 0.78),
    (0.76, 0.34, 0.10, 0.048, 0.0036, 0.82),
    (0.88, 0.32, 0.12, 0.056, 0.0036, 0.88),
    (0.97, 0.36, 0.11, 0.052, 0.0036, 0.72),
    (0.54, 0.37, 0.12, 0.044, 0.0031, 0.76),
    (0.22, 0.36, 0.11, 0.042, 0.0031, 0.70),
)


class LakesideSimulation:
    """
    Real-time animated 2.5D lakeside park simulation with harmonic wind gusts,
    drifting clouds, shimmering lake ripples, gliding sailboat, bobbing teal
    crane barge, swaying tree canopy, dappled grass shadow, and ambient sparks.
    """

    def __init__(
        self,
        mood_idx: int = 0,
        beat_interval: float = 5.5,
        seed: int | None = None,
    ) -> None:
        self.rng = random.Random(seed)
        self.sim_time = 0.0
        self.wind_gust = 0.0
        self.wind_phase = 0.0
        self.sailboat_x = 0.018
        self.barge_x = 0.244
        self.atmosphere = AtmosphereWaveEngine(start_mood=mood_idx, beat_interval=beat_interval)
        self.sparks: list[AmbientSpark] = []
        self.spark_acc = 0.0
        self.layer_count = 9

        self.stars: list[tuple[float, float, float, str]] = []
        for _ in range(72):
            self.stars.append(
                (
                    self.rng.uniform(0.02, 0.98),
                    self.rng.uniform(0.02, 0.39),
                    self.rng.uniform(0.0, TAU),
                    self.rng.choice((".", "*", "+", "'")),
                )
            )

    def trigger_gust(self) -> None:
        self.wind_gust = min(1.8, self.wind_gust + 1.15)
        for _ in range(10):
            self.sparks.append(
                AmbientSpark(
                    kind="leaf",
                    x=self.rng.uniform(0.04, 0.38),
                    y=self.rng.uniform(0.08, 0.36),
                    vx=self.rng.uniform(0.045, 0.11),
                    vy=self.rng.uniform(0.025, 0.075),
                    age=0.0,
                    max_age=self.rng.uniform(2.0, 4.2),
                    phase=self.rng.uniform(0.0, TAU),
                    glyph=self.rng.choice(("~", ",", "'", "*", "/")),
                )
            )

    def step(self, dt: float) -> None:
        dt = min(dt, 0.05)
        self.sim_time += dt
        self.wind_phase += dt * (1.35 + self.wind_gust * 0.85)
        self.wind_gust *= math.exp(-1.1 * dt)

        # Gentle breeze pulsing naturally
        beat_hit = self.atmosphere.update(dt)
        if beat_hit:
            self.wind_gust = min(1.4, self.wind_gust + 0.55)

        # Sailboat glides quietly across the far left-to-right horizon
        self.sailboat_x += dt * 0.0042
        if self.sailboat_x > 1.06:
            self.sailboat_x = -0.05

        # Teal crane barge holds station near left-center with gentle tidal sway
        self.barge_x = 0.244 + 0.008 * math.sin(self.sim_time * 0.22)

        self._update_sparks(dt, beat_hit)

    def _update_sparks(self, dt: float, beat_hit: bool) -> None:
        mood = ATMOSPHERES[self.atmosphere.cur_idx]
        firefly_lvl = float(mood["firefly"])
        spawn_rate = 14.0 + self.wind_gust * 14.0 + firefly_lvl * 10.0
        self.spark_acc += dt * spawn_rate + (8.0 if beat_hit else 0.0)

        while self.spark_acc >= 1.0 and len(self.sparks) < 92:
            self.spark_acc -= 1.0
            roll = self.rng.random()
            if firefly_lvl > 0.25 and roll < 0.36:
                self.sparks.append(
                    AmbientSpark(
                        kind="firefly",
                        x=self.rng.uniform(0.06, 0.94),
                        y=self.rng.uniform(0.64, 0.95),
                        vx=self.rng.uniform(-0.018, 0.018),
                        vy=self.rng.uniform(-0.018, 0.008),
                        age=0.0,
                        max_age=self.rng.uniform(2.2, 4.6),
                        phase=self.rng.uniform(0.0, TAU),
                        glyph=self.rng.choice(("*", "+", "o", ".")),
                    )
                )
            elif roll < 0.72:
                self.sparks.append(
                    AmbientSpark(
                        kind="glint",
                        x=self.rng.uniform(0.04, 0.96),
                        y=self.rng.uniform(0.515, 0.645),
                        vx=self.rng.uniform(-0.006, 0.012),
                        vy=0.0,
                        age=0.0,
                        max_age=self.rng.uniform(0.55, 1.45),
                        phase=self.rng.uniform(0.0, TAU),
                        glyph=self.rng.choice(("*", "+", ".", "'")),
                    )
                )
            elif roll < 0.95 or float(mood["night"]) >= 0.45:
                self.sparks.append(
                    AmbientSpark(
                        kind="leaf",
                        x=self.rng.uniform(0.02, 0.40),
                        y=self.rng.uniform(0.08, 0.38),
                        vx=self.rng.uniform(0.025, 0.075) * (1.0 + self.wind_gust * 0.7),
                        vy=self.rng.uniform(0.022, 0.058),
                        age=0.0,
                        max_age=self.rng.uniform(2.4, 4.8),
                        phase=self.rng.uniform(0.0, TAU),
                        glyph=self.rng.choice(("~", ",", "'", "*")),
                    )
                )
            else:
                self.sparks.append(
                    AmbientSpark(
                        kind="bird",
                        x=-0.02 if self.rng.random() < 0.6 else 1.02,
                        y=self.rng.uniform(0.10, 0.34),
                        vx=0.048 if self.rng.random() < 0.6 else -0.044,
                        vy=self.rng.uniform(-0.004, 0.004),
                        age=0.0,
                        max_age=self.rng.uniform(8.0, 14.0),
                        phase=self.rng.uniform(0.0, TAU),
                        glyph="v",
                    )
                )

        alive: list[AmbientSpark] = []
        for s in self.sparks:
            s.age += dt
            if s.age >= s.max_age:
                continue
            if s.kind == "leaf":
                s.x += (s.vx + 0.018 * math.sin(self.sim_time * 3.1 + s.phase)) * dt
                s.y += (s.vy + 0.012 * math.cos(self.sim_time * 2.4 + s.phase)) * dt
                if s.y > 0.96:
                    continue
            elif s.kind == "firefly":
                s.x += (s.vx + 0.016 * math.sin(self.sim_time * 1.9 + s.phase)) * dt
                s.y += (s.vy + 0.014 * math.cos(self.sim_time * 2.3 + s.phase)) * dt
            elif s.kind == "bird":
                s.x += s.vx * dt
                s.y += (s.vy + 0.006 * math.sin(self.sim_time * 4.5 + s.phase)) * dt
                s.glyph = "v" if math.sin(self.sim_time * 7.2 + s.phase) > 0.0 else "^"
                if s.x < -0.06 or s.x > 1.06:
                    continue
            else:
                s.x += s.vx * dt
            alive.append(s)
        self.sparks = alive

    @staticmethod
    def mountain_far_y(u: float) -> float:
        return (
            0.464
            - 0.024 * math.cos((u - 0.14) * 5.4)
            - 0.016 * math.sin(u * 11.2 + 0.5)
            - 0.018 * math.exp(-((u - 0.96) / 0.18) ** 2)
            + 0.014 * math.exp(-((u - 0.44) / 0.14) ** 2)
        )

    @staticmethod
    def mountain_near_y(u: float) -> float:
        left_hill = 0.068 * math.exp(-((u - 0.06) / 0.22) ** 2)
        right_hill = 0.056 * math.exp(-((u - 0.98) / 0.15) ** 2)
        return 0.486 - left_hill - right_hill - 0.006 * math.sin(u * 18.0)

    @staticmethod
    def shore_grass_y(u: float) -> float:
        return (
            0.618
            + 0.036 * smoothstep(0.24, 0.88, u)
            - 0.014 * math.exp(-((u - 0.62) / 0.14) ** 2)
            + 0.005 * math.sin(u * 23.0 + 0.8)
        )

    @staticmethod
    def hedge_left_y(u: float) -> float:
        if u > 0.285:
            return 1.0
        taper = smoothstep(0.285, 0.21, u)
        return 0.612 - 0.036 * taper - 0.012 * math.sin(u * 38.0) - 0.007 * math.cos(u * 67.0)

    @staticmethod
    def bush_right_y(u: float) -> float:
        if u < 0.895:
            return 1.0
        rise = smoothstep(0.895, 0.955, u)
        return 0.720 - 0.072 * rise - 0.010 * math.sin(u * 48.0)


class LakesideAsciiRenderer:
    """
    High-density double-buffered 24-bit True Color ANSI terminal renderer for
    the Lakeside Park landscape. Supports both atmospheric tinted ASCII
    (`lakeside`) and pure pitch-black glowing phosphor ASCII (`void`).
    """

    def __init__(self, cols: int, rows: int, mode: str = "lakeside") -> None:
        self.cols = cols
        self.rows = rows
        self.mode = mode
        self.prev_cells: list[str] = []

    def resize(self, cols: int, rows: int) -> None:
        self.cols = cols
        self.rows = rows
        self.prev_cells = []

    def _blend_mood_rgb(
        self,
        m0: dict[str, object],
        m1: dict[str, object],
        key: str,
        t: float,
    ) -> tuple[float, float, float]:
        return mix_rgb(m0[key], m1[key], t)  # type: ignore[arg-type]

    def render_frame(self, sim: LakesideSimulation) -> str:
        cols, rows = self.cols, self.rows
        m0 = ATMOSPHERES[sim.atmosphere.prev_idx]
        m1 = ATMOSPHERES[sim.atmosphere.cur_idx]
        t_now = sim.sim_time
        wind = math.sin(sim.wind_phase) * (0.007 + 0.014 * sim.wind_gust)
        is_void = self.mode == "void"

        # Pre-index active sparks into grid cells
        spark_map: dict[tuple[int, int], AmbientSpark] = {}
        for sp in sim.sparks:
            sx = int(sp.x * cols)
            sy = int(sp.y * rows)
            if 0 <= sx < cols and 0 <= sy < rows:
                spark_map[(sx, sy)] = sp

        # Pre-index stars when visible
        star_map: dict[tuple[int, int], tuple[float, str]] = {}
        for sx_u, sy_v, ph, g in sim.stars:
            gx = int(sx_u * cols)
            gy = int(sy_v * rows)
            if 0 <= gx < cols and 0 <= gy < rows:
                star_map[(gx, gy)] = (ph, g)

        cells: list[str] = [""] * (cols * rows)
        for y in range(rows):
            v = (y + 0.5) / rows
            row_off = y * cols
            for x in range(cols):
                u = (x + 0.5) / cols
                bt, wf = sim.atmosphere.sample_blend(u, v)
                night_amt = mix(float(m0["night"]), float(m1["night"]), bt)
                city_amt = mix(float(m0["city_glow"]), float(m1["city_glow"]), bt)
                star_amt = mix(float(m0["star"]), float(m1["star"]), bt)

                n_cell = hash2(x, y)
                glyph = "."
                fr, fg, fb = 0.0, 0.0, 0.0
                br, bg, bb = 0.0, 0.0, 0.0

                # 1. Sky & Drifting Cumulus Clouds
                sky_t = clamp(v / 0.48, 0.0, 1.0)
                if sky_t < 0.52:
                    s_col = mix_rgb(
                        tuple(int(c) for c in self._blend_mood_rgb(m0, m1, "sky_top", bt)),  # type: ignore[arg-type]
                        tuple(int(c) for c in self._blend_mood_rgb(m0, m1, "sky_mid", bt)),  # type: ignore[arg-type]
                        sky_t / 0.52,
                    )
                else:
                    s_col = mix_rgb(
                        tuple(int(c) for c in self._blend_mood_rgb(m0, m1, "sky_mid", bt)),  # type: ignore[arg-type]
                        tuple(int(c) for c in self._blend_mood_rgb(m0, m1, "sky_hor", bt)),  # type: ignore[arg-type]
                        (sky_t - 0.52) / 0.48,
                    )
                br, bg, bb = s_col
                fr, fg, fb = s_col[0] * 1.08, s_col[1] * 1.08, s_col[2] * 1.08
                glyph = "." if (x + y) % 2 == 0 else (":" if n_cell > 0.62 else " ")

                # Stars & Crescent Moon at night
                if star_amt > 0.08 and v < 0.41:
                    st = star_map.get((x, y))
                    if st is not None:
                        tw = 0.45 + 0.55 * math.sin(t_now * 2.6 + st[0])
                        if tw * star_amt > 0.28:
                            glyph = st[1]
                            fr = mix(fr, 255.0, tw * star_amt)
                            fg = mix(fg, 248.0, tw * star_amt)
                            fb = mix(fb, 224.0, tw * star_amt)
                    md = math.hypot((u - 0.72) * 1.5, v - 0.13)
                    md_cut = math.hypot((u - 0.735) * 1.5, v - 0.118)
                    if md < 0.036 and md_cut > 0.028:
                        glyph = "@" if md < 0.022 else "("
                        fr = mix(fr, 255.0, star_amt)
                        fg = mix(fg, 250.0, star_amt)
                        fb = mix(fb, 218.0, star_amt)

                # Clouds
                if v < 0.44:
                    cloud_d = 0.0
                    cloud_shade = 0.7
                    for bx, cy, rx, ry, spd, sb in CLOUD_PUFFS:
                        cx = (bx + t_now * spd) % 1.24 - 0.12
                        dx = (u - cx) / rx
                        dy = (v - cy) / ry
                        d2 = dx * dx + dy * dy
                        if d2 < 1.0:
                            val = (1.0 - d2) * (0.76 + 0.24 * math.sin(u * 26.0 + v * 14.0))
                            if val > cloud_d:
                                cloud_d = val
                                cloud_shade = clamp(sb - dy * 0.28, 0.15, 1.0)
                    if cloud_d > 0.14:
                        c_shd = self._blend_mood_rgb(m0, m1, "cloud_shd", bt)
                        c_lit = self._blend_mood_rgb(m0, m1, "cloud_lit", bt)
                        cm = smoothstep(0.14, 0.75, cloud_d) * cloud_shade
                        br = mix(br, mix(c_shd[0], c_lit[0], cm), smoothstep(0.14, 0.45, cloud_d))
                        bg = mix(bg, mix(c_shd[1], c_lit[1], cm), smoothstep(0.14, 0.45, cloud_d))
                        bb = mix(bb, mix(c_shd[2], c_lit[2], cm), smoothstep(0.14, 0.45, cloud_d))
                        fr, fg, fb = br * 1.06, bg * 1.06, bb * 1.06
                        glyph = "@" if cloud_d > 0.68 else ("#" if cloud_d > 0.46 else ("=" if cloud_d > 0.28 else ":"))

                # 2. Distant Mountains & Shore City Lights
                m_far_y = sim.mountain_far_y(u)
                m_near_y = sim.mountain_near_y(u)
                if m_far_y <= v < 0.508:
                    mc = self._blend_mood_rgb(m0, m1, "mtn_far", bt)
                    br, bg, bb = mc
                    fr, fg, fb = mc[0] * 1.08, mc[1] * 1.08, mc[2] * 1.08
                    glyph = "^" if abs(v - m_far_y) < 0.012 else (":" if n_cell > 0.45 else ";")
                if m_near_y <= v < 0.508:
                    mc = self._blend_mood_rgb(m0, m1, "mtn_near", bt)
                    br, bg, bb = mc
                    fr, fg, fb = mc[0] * 1.12, mc[1] * 1.12, mc[2] * 1.12
                    glyph = "/" if n_cell > 0.65 else ("\\" if n_cell < 0.30 else "=")
                if 0.494 <= v <= 0.508 and u > 0.34:
                    # Distant shoreline buildings (bright white by day, warm twinkling lights at dusk/night)
                    if hash2(x, 7) > 0.52:
                        if city_amt > 0.22:
                            tw = 0.65 + 0.35 * math.sin(t_now * 3.0 + x * 1.7)
                            fr = mix(244.0, 255.0, tw)
                            fg = mix(226.0, 214.0, city_amt)
                            fb = mix(220.0, 128.0, city_amt)
                            glyph = "*" if tw > 0.8 else ":"
                        else:
                            fr, fg, fb = 246.0, 246.0, 240.0
                            glyph = "=" if n_cell > 0.5 else ":"

                # 3. Sparkling Lake Water
                grass_y = sim.shore_grass_y(u)
                if 0.508 <= v < grass_y:
                    wt = clamp((v - 0.508) / max(0.01, grass_y - 0.508), 0.0, 1.0)
                    lt = self._blend_mood_rgb(m0, m1, "lake_top", bt)
                    lb = self._blend_mood_rgb(m0, m1, "lake_bot", bt)
                    lg = self._blend_mood_rgb(m0, m1, "lake_glint", bt)
                    rip = 0.5 + 0.5 * math.sin(u * 48.0 - t_now * 2.1 + math.sin(v * 64.0 + t_now * 1.3) * 1.5)
                    shimmer = smoothstep(0.68, 0.98, rip) * (0.45 + 0.55 * math.exp(-((u - 0.66) / 0.32) ** 2))
                    br = mix(lt[0], lb[0], wt)
                    bg = mix(lt[1], lb[1], wt)
                    bb = mix(lt[2], lb[2], wt)
                    fr = mix(br * 0.92, lg[0], shimmer)
                    fg = mix(bg * 0.94, lg[1], shimmer)
                    fb = mix(bb * 0.98, lg[2], shimmer)
                    glyph = "=" if shimmer > 0.62 else ("~" if rip > 0.54 else ("-" if n_cell > 0.35 else "."))

                    # Sandbar / breakwater pier + pilings + two tiny left shore tufts
                    sb_thick = 0.012 if u < 0.38 else 0.0065
                    if abs(v - 0.548) <= sb_thick * 0.5:
                        sc = self._blend_mood_rgb(m0, m1, "sandbar", bt)
                        br, bg, bb = sc
                        fr, fg, fb = sc[0] * 1.05, sc[1] * 1.05, sc[2] * 1.05
                        glyph = "=" if u < 0.38 else "-"
                    for tu_u, tu_rx, tu_ry in ((0.068, 0.014, 0.011), (0.114, 0.022, 0.017)):
                        if math.hypot((u - tu_u) / tu_rx, (v - 0.538) / tu_ry) < 1.0 and v <= 0.548:
                            l_md = self._blend_mood_rgb(m0, m1, "leaf_md", bt)
                            l_lt = self._blend_mood_rgb(m0, m1, "leaf_lt", bt)
                            br, bg, bb = l_md
                            fr, fg, fb = l_lt
                            glyph = "w" if v < 0.538 else "#"
                    for px_u in (0.335, 0.435, 0.505, 0.625, 0.785):
                        if abs(u - px_u) < 0.0045 and 0.548 <= v <= 0.576:
                            fr, fg, fb = 62.0, 74.0, 82.0
                            br, bg, bb = 42.0, 52.0, 60.0
                            glyph = "|"
                    # Subtle rippled water reflections beneath the sailboat and teal crane barge
                    if 0.542 <= v <= 0.588 and abs(u - sim.barge_x) < 0.032:
                        ref_rip = 0.5 + 0.5 * math.sin(v * 140.0 + t_now * 4.0)
                        if ref_rip > 0.45:
                            teal = self._blend_mood_rgb(m0, m1, "barge_teal", bt)
                            br = mix(br, teal[0] * 0.68, 0.42)
                            bg = mix(bg, teal[1] * 0.68, 0.42)
                            bb = mix(bb, teal[2] * 0.68, 0.42)
                            fr, fg, fb = mix(fr, teal[0], 0.5), mix(fg, teal[1], 0.5), mix(fb, teal[2], 0.5)
                            glyph = "~"

                # 4. Distant Sailboat & Iconic Teal Crane Barge
                sb_bob = 0.004 * math.sin(t_now * 2.2 + 0.4)
                sb_x = sim.sailboat_x
                if abs(u - sb_x) < 0.022 and 0.455 + sb_bob <= v <= 0.545 + sb_bob:
                    rel_y = (v - (0.458 + sb_bob)) / 0.075
                    if 0.0 <= rel_y <= 0.82 and abs(u - sb_x) <= 0.018 * rel_y:
                        fr, fg, fb = 250.0, 248.0, 242.0
                        br, bg, bb = 222.0, 228.0, 232.0
                        glyph = "/" if u < sb_x else ("\\" if u > sb_x + 0.003 else "|")
                    elif 0.82 < rel_y <= 1.02 and abs(u - sb_x) <= 0.020:
                        fr, fg, fb = 92.0, 102.0, 114.0
                        br, bg, bb = 68.0, 76.0, 88.0
                        glyph = "="

                bg_bob = 0.0035 * math.sin(t_now * 1.75)
                bx = sim.barge_x
                if abs(u - bx) < 0.042 and 0.478 + bg_bob <= v <= 0.544 + bg_bob:
                    teal = self._blend_mood_rgb(m0, m1, "barge_teal", bt)
                    # Pontoon hull
                    if 0.522 + bg_bob <= v <= 0.538 + bg_bob and abs(u - bx) <= 0.038:
                        fr, fg, fb = 148.0, 108.0, 82.0
                        br, bg, bb = 96.0, 68.0, 54.0
                        glyph = "#"
                    # Cabin on right of pontoon
                    elif 0.502 + bg_bob <= v <= 0.524 + bg_bob and 0.004 <= (u - bx) <= 0.026:
                        fr, fg, fb = 188.0, 146.0, 96.0
                        br, bg, bb = 128.0, 96.0, 66.0
                        glyph = "[" if (u - bx) < 0.012 else "]"
                    # Articulated teal excavator boom angled left
                    elif 0.482 + bg_bob <= v <= 0.526 + bg_bob and -0.028 <= (u - bx) <= 0.010:
                        boom_y = 0.486 + bg_bob + abs((u - bx) + 0.010) * 1.85
                        if abs(v - boom_y) < 0.012:
                            fr, fg, fb = teal[0] * 1.2, teal[1] * 1.2, teal[2] * 1.2
                            br, bg, bb = teal
                            glyph = "/" if (u - bx) < -0.010 else "\\"

                # 5. Foreground Grass Meadow, Bushes & Dappled Tree Shadow
                hedge_y = sim.hedge_left_y(u)
                bush_y = sim.bush_right_y(u)
                if v >= grass_y or v >= hedge_y or v >= bush_y:
                    g_sun = self._blend_mood_rgb(m0, m1, "grass_sun", bt)
                    g_fg = self._blend_mood_rgb(m0, m1, "grass_fg", bt)
                    g_shd = self._blend_mood_rgb(m0, m1, "grass_shd", bt)
                    l_dk = self._blend_mood_rgb(m0, m1, "leaf_dk", bt)
                    l_md = self._blend_mood_rgb(m0, m1, "leaf_md", bt)
                    l_lt = self._blend_mood_rgb(m0, m1, "leaf_lt", bt)

                    if v >= hedge_y and v < 0.695 and u < 0.285:
                        ht = clamp((v - hedge_y) / 0.09, 0.0, 1.0)
                        c_h = mix_rgb(tuple(int(c) for c in l_lt), tuple(int(c) for c in l_dk), ht * 0.85)  # type: ignore[arg-type]
                        br, bg, bb = c_h
                        fr, fg, fb = c_h[0] * 1.15, c_h[1] * 1.15, c_h[2] * 1.15
                        glyph = "*" if ht < 0.28 else ("w" if n_cell > 0.45 else "#")
                    elif v >= bush_y and v < 0.785 and u > 0.895:
                        bt_r = clamp((v - bush_y) / 0.11, 0.0, 1.0)
                        c_b = mix_rgb(tuple(int(c) for c in l_lt), tuple(int(c) for c in l_dk), bt_r * 0.88)  # type: ignore[arg-type]
                        br, bg, bb = c_b
                        fr, fg, fb = c_b[0] * 1.14, c_b[1] * 1.14, c_b[2] * 1.14
                        glyph = "+" if bt_r < 0.30 else ("m" if n_cell > 0.5 else "#")
                    else:
                        gt = clamp((v - grass_y) / max(0.01, 1.0 - grass_y), 0.0, 1.0)
                        base_g = (
                            mix(g_sun[0], g_fg[0], gt),
                            mix(g_sun[1], g_fg[1], gt),
                            mix(g_sun[2], g_fg[2], gt),
                        )
                        # Diagonal dappled tree shadow + bench shadow
                        sh_dx = (u - (0.20 + wind * 0.6)) / 0.34
                        sh_dy = (v - 0.81) / 0.125
                        tree_sh = smoothstep(1.15, 0.42, math.hypot(sh_dx, sh_dy))
                        dapple = 0.5 + 0.5 * math.sin((u + wind * 0.7) * 42.0 + v * 28.0)
                        tree_sh *= 0.66 + 0.34 * dapple
                        b_sh = smoothstep(1.05, 0.35, math.hypot((u - 0.57) / 0.21, (v - 0.84) / 0.075))
                        sh_amt = clamp(max(tree_sh, b_sh * 0.88), 0.0, 0.92)
                        br = mix(base_g[0], g_shd[0], sh_amt)
                        bg = mix(base_g[1], g_shd[1], sh_amt)
                        bb = mix(base_g[2], g_shd[2], sh_amt)
                        fr, fg, fb = br * 1.14, bg * 1.14, bb * 1.14
                        grass_sway = math.sin(u * 30.0 - t_now * 2.4 + v * 12.0)
                        if n_cell > 0.965 and v > 0.74:
                            # Tiny pink/cream wildflower clovers
                            fr = mix(248.0, 190.0, night_amt)
                            fg = mix(178.0, 168.0, night_amt)
                            fb = mix(196.0, 210.0, night_amt)
                            glyph = "*" if n_cell > 0.985 else "."
                        else:
                            glyph = "/" if grass_sway > 0.45 else ("," if n_cell > 0.55 else ("'" if n_cell > 0.28 else ";"))

                # 6. Hero 3/4 Slatted Wooden Park Bench (Center Foreground)
                # Concrete pedestal blocks
                for bx0, bx1, by0, by1 in ((0.402, 0.454, 0.788, 0.850), (0.640, 0.692, 0.818, 0.892)):
                    if bx0 <= u <= bx1 and by0 <= v <= by1:
                        c_dk = self._blend_mood_rgb(m0, m1, "concrete_dk", bt)
                        c_lt = self._blend_mood_rgb(m0, m1, "concrete_lt", bt)
                        side_t = smoothstep(bx0, bx1, u)
                        br = mix(c_dk[0], c_lt[0], side_t)
                        bg = mix(c_dk[1], c_lt[1], side_t)
                        bb = mix(c_dk[2], c_lt[2], side_t)
                        fr, fg, fb = br * 1.12, bg * 1.12, bb * 1.12
                        glyph = "H" if side_t > 0.52 else "#"

                # Slatted wooden backrest + seat lip + 3 dark iron straps
                if 0.376 <= u <= 0.716:
                    bu = clamp((u - 0.376) / (0.692 - 0.376), 0.0, 1.0)
                    top_y = mix(0.667, 0.696, bu)
                    bot_y = mix(0.768, 0.798, bu)
                    if u <= 0.694 and top_y <= v <= bot_y:
                        bv = (v - top_y) / max(0.001, bot_y - top_y)
                        strap_hit = False
                        for su in (0.10, 0.47, 0.89):
                            if abs(bu - (su + bv * 0.032)) < 0.022:
                                strap_hit = True
                                break
                        if strap_hit:
                            ic = self._blend_mood_rgb(m0, m1, "iron", bt)
                            br, bg, bb = ic
                            fr, fg, fb = ic[0] + 46.0, ic[1] + 54.0, ic[2] + 64.0
                            glyph = "|"
                        else:
                            w_dk = self._blend_mood_rgb(m0, m1, "wood_dk", bt)
                            w_md = self._blend_mood_rgb(m0, m1, "wood_md", bt)
                            w_lt = self._blend_mood_rgb(m0, m1, "wood_lt", bt)
                            slat_f = (bv * 4.0) % 1.0
                            if slat_f > 0.84:
                                br, bg, bb = w_dk
                                fr, fg, fb = w_dk[0] * 1.1, w_dk[1] * 1.1, w_dk[2] * 1.1
                                glyph = "_"
                            elif slat_f < 0.22:
                                br, bg, bb = w_lt
                                fr, fg, fb = w_lt[0] * 1.12, w_lt[1] * 1.12, w_lt[2] * 1.12
                                glyph = "="
                            else:
                                br, bg, bb = w_md
                                fr, fg, fb = w_md[0] * 1.12, w_md[1] * 1.12, w_md[2] * 1.12
                                glyph = "#" if n_cell > 0.45 else "-"
                    elif u > 0.686 and 0.774 <= v <= 0.806:
                        w_lt = self._blend_mood_rgb(m0, m1, "wood_lt", bt)
                        br, bg, bb = w_lt
                        fr, fg, fb = w_lt[0] * 1.15, w_lt[1] * 1.15, w_lt[2] * 1.15
                        glyph = "="

                # 7. Hero Left-Foreground Tree Trunk, Forked Boughs & Swaying Leaf Canopy
                trunk_cx = 0.182 + 0.005 * math.sin(v * 7.5) + wind * max(0.0, 0.72 - v) * 0.45
                trunk_half = 0.011 + 0.008 * smoothstep(0.60, 0.73, v)
                b_dk = self._blend_mood_rgb(m0, m1, "bark_dk", bt)
                b_lt = self._blend_mood_rgb(m0, m1, "bark_lt", bt)
                if 0.27 <= v <= 0.728 and abs(u - trunk_cx) <= trunk_half:
                    side_b = clamp((u - (trunk_cx - trunk_half)) / max(0.001, 2.0 * trunk_half), 0.0, 1.0)
                    br = mix(b_dk[0], b_lt[0], side_b)
                    bg = mix(b_dk[1], b_lt[1], side_b)
                    bb = mix(b_dk[2], b_lt[2], side_b)
                    fr, fg, fb = br * 1.18, bg * 1.18, bb * 1.18
                    glyph = "|" if side_b > 0.55 else ("#" if n_cell > 0.4 else "I")
                # Forked upper branches visible under the canopy
                elif 0.14 <= v <= 0.34 and 0.03 <= u <= 0.34:
                    for x0, y0, x1, y1, bw in (
                        (0.180, 0.315, 0.075, 0.220, 0.0070),
                        (0.184, 0.300, 0.290, 0.210, 0.0065),
                        (0.178, 0.270, 0.130, 0.165, 0.0055),
                        (0.186, 0.255, 0.245, 0.155, 0.0052),
                    ):
                        dx_b, dy_b = x1 - x0, y1 - y0
                        seg2 = dx_b * dx_b + dy_b * dy_b
                        t_b = clamp(((u - (x0 + wind * 0.4)) * dx_b + (v - y0) * dy_b) / seg2, 0.0, 1.0)
                        px_b = x0 + wind * 0.4 + dx_b * t_b
                        py_b = y0 + dy_b * t_b
                        if math.hypot((u - px_b) * 1.4, v - py_b) < bw:
                            br, bg, bb = b_dk
                            fr, fg, fb = b_lt
                            glyph = "\\" if dx_b < 0.0 else "/"
                            break

                # Swaying multi-cluster leaf canopy
                if u < 0.54 and v < 0.44:
                    canopy_d = 0.0
                    canopy_lit = 0.5
                    for cx0, cy0, rx, ry, tb, sph in TREE_CANOPY_CLUSTERS:
                        sway_x = wind * (1.1 + 0.35 * math.sin(t_now * 2.1 + sph))
                        sway_y = abs(wind) * 0.22 * math.cos(t_now * 2.3 + sph)
                        dx = (u - (cx0 + sway_x)) / rx
                        dy = (v - (cy0 + sway_y)) / ry
                        d2 = dx * dx + dy * dy
                        if d2 < 1.12:
                            jitter = 0.82 + 0.28 * math.sin(u * 55.0 + v * 48.0 + sph)
                            val = (1.12 - d2) * jitter
                            if val > canopy_d:
                                canopy_d = val
                                canopy_lit = clamp(tb + dx * 0.25 - dy * 0.30, 0.0, 1.0)
                    if canopy_d > 0.24:
                        l_dk = self._blend_mood_rgb(m0, m1, "leaf_dk", bt)
                        l_md = self._blend_mood_rgb(m0, m1, "leaf_md", bt)
                        l_lt = self._blend_mood_rgb(m0, m1, "leaf_lt", bt)
                        if canopy_lit < 0.48:
                            t_l = canopy_lit / 0.48
                            lc = (mix(l_dk[0], l_md[0], t_l), mix(l_dk[1], l_md[1], t_l), mix(l_dk[2], l_md[2], t_l))
                        else:
                            t_l = (canopy_lit - 0.48) / 0.52
                            lc = (mix(l_md[0], l_lt[0], t_l), mix(l_md[1], l_lt[1], t_l), mix(l_md[2], l_lt[2], t_l))
                        br, bg, bb = lc
                        fr, fg, fb = lc[0] * 1.18, lc[1] * 1.18, lc[2] * 1.18
                        glyph = "*" if canopy_lit > 0.72 else ("@" if canopy_d > 0.84 else ("#" if canopy_d > 0.56 else ("w" if n_cell > 0.45 else "+")))

                # 8. Incandescent Beat-Synced Atmospheric Wavefront Highlight
                if wf > 0.04:
                    wfc = self._blend_mood_rgb(m0, m1, "wavefront", bt)
                    fr = mix(fr, wfc[0], wf * 0.85)
                    fg = mix(fg, wfc[1], wf * 0.85)
                    fb = mix(fb, wfc[2], wf * 0.85)
                    if wf > 0.55 and glyph in (" ", ".", ":"):
                        glyph = "+" if wf > 0.78 else "*"

                # 9. Ambient Sparks (Water Glints, Drifting Leaves, Fireflies, Distant Birds)
                sp = spark_map.get((x, y))
                if sp is not None:
                    life = sp.age / max(0.01, sp.max_age)
                    fade = math.sin(life * math.pi)
                    tw = 0.55 + 0.45 * math.sin(t_now * 7.5 + sp.phase)
                    if sp.kind == "firefly":
                        fr, fg, fb = 255.0, 246.0, 142.0
                        glyph = sp.glyph
                    elif sp.kind == "glint":
                        lg = self._blend_mood_rgb(m0, m1, "lake_glint", bt)
                        fr = mix(fr, lg[0], clamp(fade * tw, 0.0, 1.0))
                        fg = mix(fg, lg[1], clamp(fade * tw, 0.0, 1.0))
                        fb = mix(fb, lg[2], clamp(fade * tw, 0.0, 1.0))
                        glyph = sp.glyph
                    elif sp.kind == "leaf":
                        l_lt = self._blend_mood_rgb(m0, m1, "leaf_lt", bt)
                        fr, fg, fb = l_lt[0] * 1.15, l_lt[1] * 1.15, l_lt[2] * 1.15
                        glyph = sp.glyph
                    elif sp.kind == "bird":
                        fr, fg, fb = 54.0, 68.0, 82.0 if night_amt < 0.5 else 196.0
                        glyph = sp.glyph

                # Compose ANSI cell (lakeside tinted backdrop vs pitch-black void glow)
                r_f = int(clamp(fr, 0.0, 255.0))
                g_f = int(clamp(fg, 0.0, 255.0))
                b_f = int(clamp(fb, 0.0, 255.0))
                if is_void:
                    cells[row_off + x] = f"\033[48;2;0;0;0m\033[38;2;{r_f};{g_f};{b_f}m{glyph}"
                else:
                    r_b = int(clamp(br * 0.66, 0.0, 255.0))
                    g_b = int(clamp(bg * 0.66, 0.0, 255.0))
                    b_b = int(clamp(bb * 0.66, 0.0, 255.0))
                    cells[row_off + x] = f"\033[48;2;{r_b};{g_b};{b_b}m\033[38;2;{r_f};{g_f};{b_f}m{glyph}"

        # Differential terminal update
        out: list[str] = []
        if len(self.prev_cells) != len(cells):
            for y in range(rows):
                out.append(f"\033[{y + 1};1H")
                out.extend(cells[y * cols : (y + 1) * cols])
        else:
            for y in range(rows):
                off = y * cols
                x = 0
                while x < cols:
                    idx = off + x
                    if cells[idx] != self.prev_cells[idx]:
                        out.append(f"\033[{y + 1};{x + 1}H")
                        while x < cols and cells[off + x] != self.prev_cells[off + x]:
                            out.append(cells[off + x])
                            x += 1
                    else:
                        x += 1
        self.prev_cells = cells
        return "".join(out)


def run_animation(
    mode: str = "lakeside",
    fps: float = 30.0,
    mood_key: str = "lakeside-noon",
    beat_interval: float = 5.5,
    seed: int | None = None,
    max_frames: int | None = None,
) -> None:
    """Run the fullscreen double-buffered 24-bit True Color Lakeside ASCII animation."""
    mood_idx = next((i for i, m in enumerate(ATMOSPHERES) if m["key"] == mood_key), 0)
    frame_interval = 1.0 / max(1.0, fps)

    term = shutil.get_terminal_size((128, 38))
    cols = max(56, term.columns)
    rows = max(20, term.lines)

    sim = LakesideSimulation(mood_idx=mood_idx, beat_interval=beat_interval, seed=seed)
    renderer = LakesideAsciiRenderer(cols=cols, rows=rows, mode=mode)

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
        description="Real-time 2.5D atmospheric ASCII Lakeside Park animation"
    )
    parser.add_argument(
        "--mode",
        choices=("lakeside", "void"),
        default="lakeside",
        help="Render mode: lakeside (atmospheric tinted ASCII, default) or void (pitch-black glow)",
    )
    parser.add_argument("--fps", type=float, default=30.0, help="Target frame rate (default: 30)")
    parser.add_argument(
        "--mood",
        choices=tuple(str(m["key"]) for m in ATMOSPHERES),
        default="lakeside-noon",
        help="Starting atmospheric mood key (default: lakeside-noon)",
    )
    parser.add_argument(
        "--beat",
        type=float,
        default=5.5,
        help="Seconds between beat-synced atmospheric light waves (default: 5.5)",
    )
    parser.add_argument("--seed", type=int, default=None, help="Optional RNG seed")
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = parse_args()
    run_animation(
        mode=args.mode,
        fps=args.fps,
        mood_key=args.mood,
        beat_interval=args.beat,
        seed=args.seed,
    )
