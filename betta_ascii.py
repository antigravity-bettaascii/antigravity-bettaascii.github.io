#!/usr/bin/env python3
"""
Luminescent Generative Betta Fish (闘魚) Terminal ASCII Art Animation.

横向きプロファイル構図のハーフムーン・ベタを、多関節 3D スパイン物理と
流体追従シルクヒレ格子、3D 陰影＋指向性モノスペース文字（/, \\, :, ;, #, $, @, 8）で
リアルタイム描画します。

ウォームアンバーゴールドとメタリックブロンズの立体ボディから、
ディープコバルトブルーと発光エレクトリックシアンの透けるヒレ先へ遷移する
マルチストップ 24bit True Color シェーダーを漆黒背景（#000000）上に描画します。

標準ライブラリのみ（math, time, sys, shutil, random, signal, argparse）で動作します。
"""

from __future__ import annotations

import argparse
import math
import random
import shutil
import signal
import sys
import time
from collections import deque

TAU = math.tau

# マルチストップ発光パレット（デフォルト: Amber Gold & Metallic Bronze -> Deep Cobalt -> Electric Cyan）
PALETTES: list[dict[str, object]] = [
    {
        "key": "amber-cobalt",
        "name": "Amber × Cobalt",
        "shadow":   (72.0, 26.0, 6.0),
        "bronze":   (206.0, 98.0, 18.0),
        "amber":    (255.0, 178.0, 36.0),
        "gold":     (255.0, 236.0, 146.0),
        "deepBlue": (14.0, 52.0, 188.0),
        "cobalt":   (22.0, 98.0, 255.0),
        "electric": (0.0, 224.0, 255.0),
        "ice":      (148.0, 252.0, 255.0),
    },
    {
        "key": "solar-copper",
        "name": "Solar Copper × Cyan",
        "shadow":   (64.0, 20.0, 6.0),
        "bronze":   (196.0, 74.0, 16.0),
        "amber":    (255.0, 150.0, 32.0),
        "gold":     (255.0, 226.0, 134.0),
        "deepBlue": (12.0, 44.0, 174.0),
        "cobalt":   (20.0, 86.0, 245.0),
        "electric": (22.0, 236.0, 255.0),
        "ice":      (176.0, 254.0, 255.0),
    },
    {
        "key": "antique-gold",
        "name": "Antique Gold × Sapphire",
        "shadow":   (58.0, 28.0, 6.0),
        "bronze":   (208.0, 126.0, 22.0),
        "amber":    (255.0, 204.0, 58.0),
        "gold":     (255.0, 246.0, 182.0),
        "deepBlue": (12.0, 40.0, 164.0),
        "cobalt":   (18.0, 84.0, 236.0),
        "electric": (0.0, 212.0, 255.0),
        "ice":      (134.0, 248.0, 255.0),
    },
    {
        "key": "cobalt-gold",
        "name": "Cobalt × Molten Gold",
        "shadow":   (12.0, 28.0, 82.0),
        "bronze":   (24.0, 96.0, 235.0),
        "amber":    (18.0, 210.0, 255.0),
        "gold":     (168.0, 250.0, 255.0),
        "deepBlue": (128.0, 46.0, 12.0),
        "cobalt":   (210.0, 102.0, 22.0),
        "electric": (255.0, 186.0, 42.0),
        "ice":      (255.0, 240.0, 168.0),
    },
]

BG_PRESETS: dict[str, tuple[int, int, int]] = {
    "void":  (0, 0, 0),   # 漆黒（デフォルト）
    "black": (0, 0, 0),   # 互換エイリアス
    "abyss": (2, 5, 12),  # 極暗い深海紺
    "navy":  (3, 6, 15),  # 互換エイリアス
}

BODY_PEAK_GLYPHS = ("@", "8", "$", "@", "#")
BODY_LIT_GLYPHS = ("8", "$", "#", "@", "8", "$")
BODY_MID_GLYPHS = ("#", "$", "8", "#", "%", "&")
BODY_SHADE_GLYPHS = ("#", "=", "+", ";", ":", "*")


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge0 == edge1:
        return 0.0
    t = clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def wrap_angle(a: float) -> float:
    return (a + math.pi) % TAU - math.pi


def mix_rgb(
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    t: float,
) -> tuple[float, float, float]:
    return (
        a[0] + (b[0] - a[0]) * t,
        a[1] + (b[1] - a[1]) * t,
        a[2] + (b[2] - a[2]) * t,
    )


def betta_body_profile(t: float, length: float) -> tuple[float, float, float, float]:
    """
    横向きプロファイル（ハーフムーン・ベタ）の胴体断面プロファイル。
    Returns: (dorsal_height, ventral_depth, lateral_half_width, snout_lift)
    """
    if t <= 0.0:
        return (0.0, 0.0, 0.0, -0.028 * length)
    if t < 0.30:
        u = t / 0.30
        h_up = length * 0.132 * (math.sin(u * math.pi * 0.5) ** 0.86)
        h_dn = length * 0.168 * (math.sin(u * math.pi * 0.5) ** 0.68)
    else:
        u = (t - 0.30) / 0.70
        back_arch = max(0.0, 1.0 - u) ** 1.24
        belly_taper = max(0.0, 1.0 - u) ** 1.48
        ped = 0.044 * (u ** 0.72)
        h_up = length * (0.132 * back_arch + ped)
        h_dn = length * (0.168 * belly_taper + ped)
    snout_lift = -0.030 * length * (max(0.0, 1.0 - t / 0.32) ** 1.55)
    h_lat = (h_up + h_dn) * 0.28
    return (h_up, h_dn, h_lat, snout_lift)


def pick_directional_glyph(dx: float, dy: float, dense: bool) -> str:
    """スクリーン座標系の流れ方向ベクトル (dx, dy) に一致するモノスペース文字を選択する。"""
    adx = abs(dx)
    ady = abs(dy)
    if adx + ady < 1e-5:
        return "#" if dense else ":"
    if ady < adx * 0.26:
        return "=" if dense else "-"
    if adx < ady * 0.26:
        return "|" if dense else ":"
    return "/" if (dx * dy < 0.0) else "\\"


class FinRibbonMesh3D:
    """曲線状のたなびきと 3D 波打ちを持つ流体追従ヒレメッシュ。"""

    def __init__(
        self,
        fin_id: int,
        num_rays: int,
        num_segs: int,
        ray_density: float,
        wave_freq: float,
        wave_speed: float,
        wave_amp_z: float,
        wave_amp_y: float,
        stiffness: float,
        ray_count_visual: float,
        translucency: float,
        tip_glow: float,
        scallop_freq: float = 22.0,
        scallop_amp: float = 0.024,
        cyan_start: float = 0.28,
        is_pectoral: bool = False,
    ) -> None:
        self.fin_id = fin_id
        self.num_rays = num_rays
        self.num_segs = num_segs
        self.ray_density = ray_density
        self.wave_freq = wave_freq
        self.wave_speed = wave_speed
        self.wave_amp_z = wave_amp_z
        self.wave_amp_y = wave_amp_y
        self.stiffness = stiffness
        self.ray_count_visual = ray_count_visual
        self.translucency = translucency
        self.tip_glow = tip_glow
        self.scallop_freq = scallop_freq
        self.scallop_amp = scallop_amp
        self.cyan_start = cyan_start
        self.is_pectoral = is_pectoral

        self.px = [[0.0] * num_segs for _ in range(num_rays)]
        self.py = [[0.0] * num_segs for _ in range(num_rays)]
        self.pz = [[0.0] * num_segs for _ in range(num_rays)]
        self.ps = [[0.0] * num_segs for _ in range(num_rays)]
        self.initialized = False

    def reset_to_pose(self, anchors: list[dict[str, float]]) -> None:
        k_max = self.num_segs - 1
        for m, a in enumerate(anchors):
            seg_len = a["len"] / k_max
            s_reach = min(1.0 - a["baseS"], 0.48)
            cx, cy, cz = a["x"], a["y"], a["z"]
            self.px[m][0] = cx
            self.py[m][0] = cy
            self.pz[m][0] = cz
            self.ps[m][0] = a["baseS"]
            for k in range(1, self.num_segs):
                frac = k / k_max
                bend = a["bend"] * frac
                dx = a["dx"] + a["bx"] * bend
                dy = a["dy"] + a["by"] * bend
                dz = a["dz"] + a["bz"] * bend
                inv = 1.0 / max(1e-6, math.sqrt(dx * dx + dy * dy + dz * dz))
                cx += dx * inv * seg_len
                cy += dy * inv * seg_len
                cz += dz * inv * seg_len
                self.px[m][k] = cx
                self.py[m][k] = cy
                self.pz[m][k] = cz
                self.ps[m][k] = clamp(a["baseS"] + frac * s_reach, 0.0, 1.0)
        self.initialized = True

    def update(
        self,
        anchors: list[dict[str, float]],
        dt: float,
        sim_time: float,
        flow_boost: float = 1.0,
    ) -> None:
        if not self.initialized:
            self.reset_to_pose(anchors)
            return

        k_max = self.num_segs - 1
        inv_k = 1.0 / k_max
        inv_m = 1.0 / max(1, self.num_rays - 1)
        w_freq = self.wave_freq
        w_speed = self.wave_speed
        w_az = self.wave_amp_z * flow_boost
        w_ay = self.wave_amp_y * flow_boost
        base_stiff = self.stiffness

        for m, a in enumerate(anchors):
            rx = self.px[m]
            ry = self.py[m]
            rz = self.pz[m]
            rs = self.ps[m]
            rx[0] = a["x"]
            ry[0] = a["y"]
            rz[0] = a["z"]
            rs[0] = a["baseS"]

            seg_len = a["len"] * inv_k
            ray_phase = (m * inv_m) * 6.4 + self.fin_id * 1.9
            s_reach = min(1.0 - a["baseS"], 0.48)
            adx, ady, adz = a["dx"], a["dy"], a["dz"]
            abx, aby, abz = a["bx"], a["by"], a["bz"]
            anx, any_, anz = a["nx"], a["ny"], a["nz"]
            atx, aty, atz = a["tx"], a["ty"], a["tz"]
            a_bend = a["bend"]

            for k in range(1, self.num_segs):
                frac = k * inv_k
                rs[k] = clamp(a["baseS"] + frac * s_reach, 0.0, 1.0)

                prev_x, prev_y, prev_z = rx[k - 1], ry[k - 1], rz[k - 1]
                bend = a_bend * frac
                rdx = adx + abx * bend
                rdy = ady + aby * bend
                rdz = adz + abz * bend
                inv_r = 1.0 / max(1e-6, math.sqrt(rdx * rdx + rdy * rdy + rdz * rdz))
                rdx *= inv_r
                rdy *= inv_r
                rdz *= inv_r

                wave_z = (
                    math.sin(frac * w_freq - sim_time * w_speed + ray_phase)
                    + 0.42 * math.sin(frac * (w_freq * 1.8) - sim_time * (w_speed * 1.35) + ray_phase * 1.65)
                )
                wave_y = (
                    math.sin(frac * (w_freq * 0.92) - sim_time * (w_speed * 0.85) + ray_phase * 1.15)
                    + 0.35 * math.cos(frac * (w_freq * 1.55) - sim_time * (w_speed * 1.15) + ray_phase * 2.1)
                )

                tip_pow = frac ** 1.28
                off_n = wave_z * w_az * seg_len * tip_pow
                off_t = wave_y * w_ay * seg_len * tip_pow

                tx = prev_x + rdx * seg_len + anx * off_n + atx * off_t
                ty = prev_y + rdy * seg_len + any_ * off_n + aty * off_t
                tz = prev_z + rdz * seg_len + anz * off_n + atz * off_t

                stiff_k = base_stiff * (1.0 - 0.72 * (frac ** 0.82))
                blend = 1.0 - math.exp(-stiff_k * dt)

                cx = rx[k] + (tx - rx[k]) * blend
                cy = ry[k] + (ty - ry[k]) * blend
                cz = rz[k] + (tz - rz[k]) * blend

                dx = cx - prev_x
                dy = cy - prev_y
                dz = cz - prev_z
                dist = math.sqrt(dx * dx + dy * dy + dz * dz)
                if dist > 1e-6:
                    sc = seg_len / dist
                    rx[k] = prev_x + dx * sc
                    ry[k] = prev_y + dy * sc
                    rz[k] = prev_z + dz * sc
                else:
                    rx[k] = tx
                    ry[k] = ty
                    rz[k] = tz

        if self.num_rays >= 3:
            for k in range(2, self.num_segs):
                smooth_k = 0.08 * (k * inv_k)
                txs = [self.px[m][k] for m in range(self.num_rays)]
                tys = [self.py[m][k] for m in range(self.num_rays)]
                tzs = [self.pz[m][k] for m in range(self.num_rays)]
                for m in range(1, self.num_rays - 1):
                    self.px[m][k] += (0.5 * (txs[m - 1] + txs[m + 1]) - txs[m]) * smooth_k
                    self.py[m][k] += (0.5 * (tys[m - 1] + tys[m + 1]) - tys[m]) * smooth_k
                    self.pz[m][k] += (0.5 * (tzs[m - 1] + tzs[m + 1]) - tzs[m]) * smooth_k


class LuminescentColorEngine:
    """ウォームアンバー／ブロンズ -> ディープコバルト -> エレクトリックシアン発光カラーエンジン。"""

    def __init__(self, palette_idx: int = 0) -> None:
        self.palette_idx = palette_idx % len(PALETTES)
        self.cur = PALETTES[self.palette_idx]
        self.shimmer_energy = 0.0
        self.wave_duration = 1.65
        self.history: deque[tuple[float, float]] = deque(maxlen=260)
        self.history.append((0.0, 0.0))
        self.lut_size = 64
        self.shimmer_lut = [0.0] * (self.lut_size + 1)

    def pulse_shimmer(self, amount: float = 0.95) -> None:
        self.shimmer_energy = max(self.shimmer_energy, amount)

    def update(self, dt: float, sim_time: float, yaw_rate: float, max_curv: float) -> None:
        bend_int = clamp((max_curv - 0.04) * 4.2, 0.0, 1.0)
        turn_int = clamp((abs(yaw_rate) - 0.35) * 0.85, 0.0, 1.0)
        target = max(bend_int, turn_int)
        rate = 7.0 if target > self.shimmer_energy else 1.9
        self.shimmer_energy = lerp(self.shimmer_energy, target, min(1.0, dt * rate))

        self.history.append((sim_time, self.shimmer_energy))
        cutoff = sim_time - (self.wave_duration + 0.5)
        while len(self.history) > 2 and self.history[1][0] < cutoff:
            self.history.popleft()

        for i in range(self.lut_size + 1):
            qt = sim_time - (i / self.lut_size) * self.wave_duration
            self.shimmer_lut[i] = self._sample_history(qt)

    def _sample_history(self, qt: float) -> float:
        hist = self.history
        if not hist or qt <= hist[0][0]:
            return hist[0][1]
        if qt >= hist[-1][0]:
            return hist[-1][1]
        lo, hi = 0, len(hist) - 1
        while lo + 1 < hi:
            mid = (lo + hi) >> 1
            if hist[mid][0] <= qt:
                lo = mid
            else:
                hi = mid
        a, b = hist[lo], hist[hi]
        span = b[0] - a[0]
        frac = (qt - a[0]) / span if span > 1e-6 else 0.0
        return lerp(a[1], b[1], frac)

    def sample_shimmer(self, s: float) -> float:
        return self.shimmer_lut[int(clamp(s, 0.0, 1.0) * self.lut_size)]

    def sample_body_rgb(
        self,
        t_body: float,
        d_vert: float,
        light: float,
        rim: float,
        scale_glint: float,
        s_prop: float,
    ) -> tuple[float, float, float]:
        p = self.cur
        wave_shim = self.sample_shimmer(s_prop)
        lv = clamp(light + scale_glint * 0.14 + wave_shim * 0.12, 0.0, 1.0)

        if lv < 0.30:
            col = mix_rgb(p["shadow"], p["bronze"], lv / 0.30)  # type: ignore[arg-type]
        elif lv < 0.68:
            col = mix_rgb(p["bronze"], p["amber"], (lv - 0.30) / 0.38)  # type: ignore[arg-type]
        else:
            col = mix_rgb(p["amber"], p["gold"], (lv - 0.68) / 0.32)  # type: ignore[arg-type]

        ventral_rim = smoothstep(0.45, 0.98, d_vert) * rim * smoothstep(0.32, 0.72, t_body)
        blue_mix = clamp(ventral_rim * 0.42 + wave_shim * rim * 0.22, 0.0, 0.52)
        if blue_mix > 0.01:
            rim_col = mix_rgb(p["cobalt"], p["electric"], clamp(rim * 0.70 + wave_shim * 0.30, 0.0, 1.0))  # type: ignore[arg-type]
            col = mix_rgb(col, rim_col, blue_mix)
        return col

    def sample_fin_rgb(
        self,
        v: float,
        ray_rib: float,
        pleat: float,
        rim_band: float,
        s_prop: float,
        cyan_start: float,
    ) -> tuple[float, float, float]:
        p = self.cur
        wave_shim = self.sample_shimmer(s_prop)
        v_adj = v - ray_rib * 0.13
        warm_end = cyan_start + 0.16

        if v_adj < cyan_start:
            wl = clamp(0.30 + 0.48 * ray_rib + 0.24 * pleat + 0.14 * wave_shim, 0.0, 1.0)
            if wl < 0.44:
                r, g, b = mix_rgb(p["bronze"], p["amber"], wl / 0.44)  # type: ignore[arg-type]
            else:
                r, g, b = mix_rgb(p["amber"], p["gold"], (wl - 0.44) / 0.56)  # type: ignore[arg-type]
        elif v_adj < warm_end:
            t = smoothstep(cyan_start, warm_end, v_adj)
            warm_col = mix_rgb(p["bronze"], p["amber"], clamp(0.35 + 0.55 * ray_rib, 0.0, 1.0))  # type: ignore[arg-type]
            cool_col = mix_rgb(p["deepBlue"], p["cobalt"], clamp(0.40 + 0.45 * ray_rib + 0.22 * pleat, 0.0, 1.0))  # type: ignore[arg-type]
            r, g, b = mix_rgb(warm_col, cool_col, t)
            g *= 1.0 - 0.26 * math.sin(t * math.pi)
        else:
            edge_prog = smoothstep(warm_end, 0.86, v_adj)
            cyan_f = clamp(
                edge_prog * 0.72 + rim_band * 1.08 + ray_rib * edge_prog * 0.36 + wave_shim * 0.24,
                0.0,
                1.0,
            )
            if cyan_f < 0.30:
                r, g, b = mix_rgb(p["deepBlue"], p["cobalt"], cyan_f / 0.30)  # type: ignore[arg-type]
            elif cyan_f < 0.74:
                r, g, b = mix_rgb(p["cobalt"], p["electric"], (cyan_f - 0.30) / 0.44)  # type: ignore[arg-type]
            else:
                r, g, b = mix_rgb(p["electric"], p["ice"], (cyan_f - 0.74) / 0.26)  # type: ignore[arg-type]

        lum = clamp(0.56 + 0.36 * ray_rib + 0.20 * pleat + 0.42 * rim_band + 0.16 * wave_shim, 0.36, 1.26)
        return (clamp(r * lum, 0.0, 255.0), clamp(g * lum, 0.0, 255.0), clamp(b * lum, 0.0, 255.0))


class BettaSimulation3D:
    """横向きプロファイルで優雅に泳ぎ、3D 旋回するベタの物理シミュレーション。"""

    NUM_NODES = 18

    def __init__(
        self,
        world_w: float,
        world_h: float,
        palette_idx: int = 0,
        seed: int | None = None,
    ) -> None:
        self.rng = random.Random(seed)
        self.world_w = world_w
        self.world_h = world_h
        self.sim_time = 0.0

        self.body_len = self._compute_body_length(world_w, world_h)
        self.seg_len = self.body_len / (self.NUM_NODES - 1)

        self.yaw = 0.03
        self.yaw_rate = 0.0
        self.pitch = -0.04
        self.facing_dir = 1.0

        self.speed = self.body_len * 0.17
        self.swim_phase = 0.0
        self.wander_a = self.rng.uniform(0.0, TAU)
        self.wander_b = self.rng.uniform(0.0, TAU)
        self.turn_cooldown = 10.5
        self.turning = False
        self.turn_side = 1.0

        head_x = world_w * 0.50 + self.body_len * 0.52
        head_y = world_h * 0.49
        self.nx = [head_x - i * self.seg_len * math.cos(self.yaw) for i in range(self.NUM_NODES)]
        self.ny = [head_y - i * self.seg_len * math.sin(self.pitch) for i in range(self.NUM_NODES)]
        self.nz = [-i * self.seg_len * math.sin(self.yaw) for i in range(self.NUM_NODES)]
        self.nyaw = [self.yaw] * self.NUM_NODES
        self.npitch = [self.pitch] * self.NUM_NODES
        self.ncurv = [0.0] * self.NUM_NODES
        self.max_curvature = 0.0

        self.colors = LuminescentColorEngine(palette_idx=palette_idx)

        self.fin_caudal = FinRibbonMesh3D(
            fin_id=0, num_rays=26, num_segs=9,
            ray_density=0.84, wave_freq=4.8, wave_speed=3.1, wave_amp_z=0.88, wave_amp_y=0.36,
            stiffness=3.5, ray_count_visual=16.0, translucency=0.88, tip_glow=0.78,
            scallop_freq=26.0, scallop_amp=0.026, cyan_start=0.28,
        )
        self.fin_dorsal = FinRibbonMesh3D(
            fin_id=1, num_rays=20, num_segs=8,
            ray_density=0.82, wave_freq=4.6, wave_speed=3.3, wave_amp_z=0.76, wave_amp_y=0.32,
            stiffness=4.2, ray_count_visual=12.0, translucency=0.86, tip_glow=0.74,
            scallop_freq=20.0, scallop_amp=0.024, cyan_start=0.28,
        )
        self.fin_anal = FinRibbonMesh3D(
            fin_id=2, num_rays=20, num_segs=8,
            ray_density=0.82, wave_freq=4.6, wave_speed=3.0, wave_amp_z=0.78, wave_amp_y=0.32,
            stiffness=4.1, ray_count_visual=13.0, translucency=0.86, tip_glow=0.74,
            scallop_freq=22.0, scallop_amp=0.024, cyan_start=0.28,
        )
        self.fin_pelvic_l = FinRibbonMesh3D(
            fin_id=3, num_rays=6, num_segs=7,
            ray_density=0.78, wave_freq=4.2, wave_speed=3.6, wave_amp_z=0.52, wave_amp_y=0.30,
            stiffness=4.8, ray_count_visual=3.5, translucency=0.82, tip_glow=0.70,
            scallop_freq=8.0, scallop_amp=0.018, cyan_start=0.34,
        )
        self.fin_pelvic_r = FinRibbonMesh3D(
            fin_id=4, num_rays=6, num_segs=7,
            ray_density=0.78, wave_freq=4.2, wave_speed=3.6, wave_amp_z=0.52, wave_amp_y=0.30,
            stiffness=4.8, ray_count_visual=3.5, translucency=0.82, tip_glow=0.70,
            scallop_freq=8.0, scallop_amp=0.018, cyan_start=0.34,
        )
        self.fin_pec_l = FinRibbonMesh3D(
            fin_id=5, num_rays=8, num_segs=5,
            ray_density=0.58, wave_freq=4.0, wave_speed=4.8, wave_amp_z=0.42, wave_amp_y=0.22,
            stiffness=8.2, ray_count_visual=6.5, translucency=0.68, tip_glow=0.62,
            scallop_freq=12.0, scallop_amp=0.022, cyan_start=0.40, is_pectoral=True,
        )
        self.fin_pec_r = FinRibbonMesh3D(
            fin_id=6, num_rays=8, num_segs=5,
            ray_density=0.58, wave_freq=4.0, wave_speed=4.8, wave_amp_z=0.42, wave_amp_y=0.22,
            stiffness=8.2, ray_count_visual=6.5, translucency=0.68, tip_glow=0.62,
            scallop_freq=12.0, scallop_amp=0.022, cyan_start=0.40, is_pectoral=True,
        )
        self.all_fins = (
            self.fin_caudal,
            self.fin_dorsal,
            self.fin_anal,
            self.fin_pelvic_l,
            self.fin_pelvic_r,
            self.fin_pec_l,
            self.fin_pec_r,
        )
        self._update_fins(0.016)

    @staticmethod
    def _compute_body_length(world_w: float, world_h: float) -> float:
        return clamp(min(world_w * 0.31, world_h * 0.42), 7.5, 42.0)

    def resize(self, new_w: float, new_h: float) -> None:
        if abs(new_w - self.world_w) < 0.2 and abs(new_h - self.world_h) < 0.2:
            return
        sx = new_w / max(1.0, self.world_w)
        sy = new_h / max(1.0, self.world_h)
        self.world_w = new_w
        self.world_h = new_h
        self.body_len = self._compute_body_length(new_w, new_h)
        self.seg_len = self.body_len / (self.NUM_NODES - 1)
        for i in range(self.NUM_NODES):
            self.nx[i] *= sx
            self.ny[i] *= sy
        self.nx[0] = clamp(self.nx[0], new_w * 0.28, new_w * 0.72)
        self.ny[0] = clamp(self.ny[0], new_h * 0.28, new_h * 0.72)
        self._enforce_spine_constraints(0.0)
        for fin in self.all_fins:
            fin.initialized = False
        self._update_fins(0.016)

    def sample_spine(self, t: float) -> tuple[float, float, float, float, float, float]:
        f = clamp(t, 0.0, 1.0) * (self.NUM_NODES - 1)
        i0 = int(f)
        i1 = min(self.NUM_NODES - 1, i0 + 1)
        u = f - i0
        x = lerp(self.nx[i0], self.nx[i1], u)
        y = lerp(self.ny[i0], self.ny[i1], u)
        z = lerp(self.nz[i0], self.nz[i1], u)
        yaw = self.nyaw[i0] + wrap_angle(self.nyaw[i1] - self.nyaw[i0]) * u
        pitch = lerp(self.npitch[i0], self.npitch[i1], u)
        curv = lerp(self.ncurv[i0], self.ncurv[i1], u)
        return (x, y, z, yaw, pitch, curv)

    @staticmethod
    def _spine_frame(yaw: float, pitch: float) -> tuple[float, float, float, float, float, float, float, float, float]:
        cp, sp = math.cos(pitch), math.sin(pitch)
        cy, sy = math.cos(yaw), math.sin(yaw)
        fx, fy, fz = cy * cp, sp, sy * cp
        ux, uy, uz = -cy * sp, -cp, -sy * sp
        lx, ly, lz = -sy, 0.0, cy
        return (fx, fy, fz, ux, uy, uz, lx, ly, lz)

    def _update_steering(self, dt: float) -> None:
        t = self.sim_time
        hx, hy = self.nx[0], self.ny[0]
        right_turn_x = min(self.world_w * 0.72, self.world_w - self.body_len * 0.55)
        left_turn_x = max(self.world_w * 0.28, self.body_len * 0.55)

        self.turn_cooldown -= dt
        if not self.turning:
            if self.facing_dir > 0 and hx > right_turn_x:
                self.facing_dir = -1.0
                self.turn_side = 1.0 if self.rng.random() < 0.65 else -1.0
                self.turning = True
                self.turn_cooldown = 9.0
                self.colors.pulse_shimmer(0.95)
            elif self.facing_dir < 0 and hx < left_turn_x:
                self.facing_dir = 1.0
                self.turn_side = 1.0 if self.rng.random() < 0.65 else -1.0
                self.turning = True
                self.turn_cooldown = 9.0
                self.colors.pulse_shimmer(0.95)
            elif self.turn_cooldown <= 0.0 and self.world_w * 0.38 < hx < self.world_w * 0.62:
                self.facing_dir = -self.facing_dir
                self.turn_side = -self.turn_side
                self.turning = True
                self.turn_cooldown = 11.0 + self.rng.uniform(0.0, 5.0)
                self.colors.pulse_shimmer(0.90)

        micro_yaw = 0.05 * math.sin(t * 0.48 + self.wander_a)
        desired_yaw = (0.0 if self.facing_dir > 0 else math.pi) + micro_yaw
        yaw_diff = wrap_angle(desired_yaw - self.yaw)
        if self.turning and abs(yaw_diff) > 1.7:
            yaw_diff = self.turn_side * abs(yaw_diff)
        if self.turning and abs(yaw_diff) < 0.14:
            self.turning = False

        max_rate = 1.45 if self.turning else 0.62
        target_rate = clamp(yaw_diff * 1.42, -max_rate, max_rate)
        self.yaw_rate = lerp(self.yaw_rate, target_rate, min(1.0, dt * 3.4))
        self.yaw = wrap_angle(self.yaw + self.yaw_rate * dt)

        desired_y = self.world_h * (
            0.49 + 0.07 * math.sin(t * 0.34 + self.wander_b) + 0.025 * math.cos(t * 0.72 + self.wander_a)
        )
        target_pitch = clamp((desired_y - hy) * 0.05, -0.26, 0.26)
        self.pitch = lerp(self.pitch, target_pitch, min(1.0, dt * 2.2))

        glide_pulse = 1.0 + 0.13 * math.sin(self.swim_phase)
        turn_factor = 0.72 if self.turning else 1.0
        target_speed = self.body_len * 0.15 * glide_pulse * turn_factor
        self.speed = lerp(self.speed, target_speed, min(1.0, dt * 2.4))
        self.swim_phase += dt * (2.2 + 0.65 * clamp(self.speed / max(1.0, self.body_len * 0.18), 0.6, 1.5))

        cp = math.cos(self.pitch)
        fx, fy, fz = math.cos(self.yaw) * cp, math.sin(self.pitch), math.sin(self.yaw) * cp

        ideal_head_x = self.world_w * 0.50 + self.facing_dir * self.body_len * 0.42
        center_pull_x = clamp((ideal_head_x - hx) * 0.12, -self.body_len * 0.10, self.body_len * 0.10)

        self.nx[0] = clamp(self.nx[0] + (fx * self.speed + center_pull_x) * dt, self.world_w * 0.20, self.world_w * 0.80)
        self.ny[0] = clamp(self.ny[0] + fy * self.speed * dt, self.world_h * 0.26, self.world_h * 0.74)
        self.nz[0] = lerp(self.nz[0] + fz * self.speed * dt, 0.0, min(1.0, dt * 0.55))
        self.nyaw[0] = self.yaw
        self.npitch[0] = self.pitch

    def _enforce_spine_constraints(self, dt: float) -> None:
        seg_len = self.seg_len
        n = self.NUM_NODES
        wave_amp = 0.064
        max_curv = 0.0

        for i in range(1, n):
            px, py, pz = self.nx[i - 1], self.ny[i - 1], self.nz[i - 1]
            cx, cy, cz = self.nx[i], self.ny[i], self.nz[i]
            frac = i / (n - 1)

            if dt > 0.0:
                p_yaw = self.nyaw[i - 1]
                lat_x, lat_z = -math.sin(p_yaw), math.cos(p_yaw)
                wave_push = math.sin(self.swim_phase - i * 0.42) * wave_amp * (frac ** 1.32) * seg_len * (dt * 24.0)
                vert_push = math.sin(self.swim_phase * 0.50 - i * 0.34) * 0.016 * (frac ** 1.25) * seg_len * (dt * 20.0)
                cx += lat_x * wave_push
                cz += lat_z * wave_push
                cy += vert_push

            bx, by, bz = cx - px, cy - py, cz - pz
            horiz = math.hypot(bx, bz)
            parent_back_yaw = wrap_angle(self.nyaw[i - 1] + math.pi)
            cur_back_yaw = math.atan2(bz, bx) if horiz > 1e-6 else parent_back_yaw
            rel_yaw = wrap_angle(cur_back_yaw - parent_back_yaw)

            max_bend = 0.082 + 0.145 * (frac ** 0.88)
            clamped_yaw = clamp(rel_yaw, -max_bend, max_bend)
            final_back_yaw = wrap_angle(parent_back_yaw + clamped_yaw)

            cur_back_pitch = math.atan2(by, max(1e-6, horiz))
            parent_back_pitch = -self.npitch[i - 1]
            rel_pitch = clamp(cur_back_pitch - parent_back_pitch, -0.09, 0.09)
            final_back_pitch = clamp(parent_back_pitch + rel_pitch, -0.46, 0.46)

            cp = math.cos(final_back_pitch)
            self.nx[i] = px + math.cos(final_back_yaw) * cp * seg_len
            self.ny[i] = py + math.sin(final_back_pitch) * seg_len
            self.nz[i] = pz + math.sin(final_back_yaw) * cp * seg_len
            self.nyaw[i] = wrap_angle(final_back_yaw + math.pi)
            self.npitch[i] = -final_back_pitch
            self.ncurv[i] = clamped_yaw
            if abs(clamped_yaw) > max_curv:
                max_curv = abs(clamped_yaw)

        self.ncurv[0] = self.ncurv[1] * 0.5
        self.max_curvature = max_curv

    def _update_fins(self, dt: float) -> None:
        L = self.body_len
        t = self.sim_time
        flare = 1.0 + 0.12 * clamp(self.max_curvature * 4.0, 0.0, 1.0)
        flow_boost = 0.94 + 0.34 * clamp(self.speed / max(1.0, L * 0.18), 0.6, 1.5)

        # 1. Halfmoon Caudal Veil
        tx, ty, tz, t_yaw, t_pitch, t_curv = self.sample_spine(0.985)
        fx, fy, fz, ux, uy, uz, lx, ly, lz = self._spine_frame(t_yaw, t_pitch)
        h_up, h_dn, _, _ = betta_body_profile(0.97, L)
        ped_h = (h_up + h_dn) * 0.54
        fan_half = 1.30 * flare
        mc = self.fin_caudal.num_rays
        caudal_anchors: list[dict[str, float]] = []
        for m in range(mc):
            u = m / (mc - 1)
            c = (u - 0.5) * 2.0
            phi = c * fan_half
            c_phi, s_phi = math.cos(phi), math.sin(phi)
            dx = -fx * c_phi - ux * s_phi + lx * (t_curv * 0.55)
            dy = -fy * c_phi - uy * s_phi
            dz = -fz * c_phi - uz * s_phi + lz * (t_curv * 0.55)
            inv = 1.0 / max(1e-6, math.sqrt(dx * dx + dy * dy + dz * dz))
            dx *= inv; dy *= inv; dz *= inv
            halfmoon_arc = 1.18 - 0.14 * (abs(c) ** 1.9) + 0.04 * math.sin((u - 0.15) * TAU)
            fine_ripple = 1.0 + 0.022 * math.sin(u * math.pi * 11.0 + t * 0.45)
            caudal_anchors.append({
                "x": tx - ux * (s_phi * ped_h * 0.78),
                "y": ty - uy * (s_phi * ped_h * 0.78),
                "z": tz - uz * (s_phi * ped_h * 0.78),
                "dx": dx, "dy": dy, "dz": dz,
                "bx": -fx * 0.45 - ux * (c * 0.72 + 0.22),
                "by": -fy * 0.45 - uy * (c * 0.72 + 0.22),
                "bz": -fz * 0.45 - uz * (c * 0.72 + 0.22),
                "bend": 0.22 + 0.14 * abs(c),
                "nx": lx, "ny": ly, "nz": lz,
                "tx": -ux, "ty": -uy, "tz": -uz,
                "len": L * halfmoon_arc * fine_ripple * (0.96 + 0.05 * flare),
                "baseS": 0.52,
            })
        self.fin_caudal.update(caudal_anchors, dt, t, flow_boost)

        # 2. Tall Arching Dorsal Sail
        md = self.fin_dorsal.num_rays
        dorsal_anchors: list[dict[str, float]] = []
        for m in range(md):
            u = m / (md - 1)
            spine_t = lerp(0.38, 0.80, u)
            sx, sy, sz, s_yaw, s_pitch, s_curv = self.sample_spine(spine_t)
            fx, fy, fz, ux, uy, uz, lx, ly, lz = self._spine_frame(s_yaw, s_pitch)
            h_up, _, _, lift = betta_body_profile(spine_t, L)
            sweep = lerp(-0.08, 0.78, u ** 0.85)
            dx = ux * math.cos(sweep) - fx * math.sin(sweep) + lx * (-s_curv * 0.48)
            dy = uy * math.cos(sweep) - fy * math.sin(sweep)
            dz = uz * math.cos(sweep) - fz * math.sin(sweep) + lz * (-s_curv * 0.48)
            inv = 1.0 / max(1e-6, math.sqrt(dx * dx + dy * dy + dz * dz))
            dx *= inv; dy *= inv; dz *= inv
            arch = (math.sin((0.12 + 0.82 * u) * math.pi) ** 0.52) * (0.84 + 0.34 * u)
            dorsal_anchors.append({
                "x": sx + ux * (h_up * 0.86 - lift),
                "y": sy + uy * (h_up * 0.86 - lift),
                "z": sz + uz * (h_up * 0.86 - lift),
                "dx": dx, "dy": dy, "dz": dz,
                "bx": -fx * 0.82 + ux * 0.48,
                "by": -fy * 0.82 + uy * 0.48,
                "bz": -fz * 0.82 + uz * 0.48,
                "bend": lerp(0.34, 0.48, u),
                "nx": lx, "ny": ly, "nz": lz,
                "tx": -fx, "ty": -fy, "tz": -fz,
                "len": L * (0.28 + 0.68 * arch) * flare,
                "baseS": spine_t * 0.50,
            })
        self.fin_dorsal.update(dorsal_anchors, dt, t + 0.9, flow_boost)

        # 3. Flowing Anal Fin Skirt
        ma = self.fin_anal.num_rays
        anal_anchors: list[dict[str, float]] = []
        for m in range(ma):
            u = m / (ma - 1)
            spine_t = lerp(0.42, 0.84, u)
            sx, sy, sz, s_yaw, s_pitch, s_curv = self.sample_spine(spine_t)
            fx, fy, fz, ux, uy, uz, lx, ly, lz = self._spine_frame(s_yaw, s_pitch)
            _, h_dn, _, lift = betta_body_profile(spine_t, L)
            sweep = lerp(-0.04, 0.74, u ** 0.86)
            dx = -ux * math.cos(sweep) - fx * math.sin(sweep) + lx * (s_curv * 0.46)
            dy = -uy * math.cos(sweep) - fy * math.sin(sweep)
            dz = -uz * math.cos(sweep) - fz * math.sin(sweep) + lz * (s_curv * 0.46)
            inv = 1.0 / max(1e-6, math.sqrt(dx * dx + dy * dy + dz * dz))
            dx *= inv; dy *= inv; dz *= inv
            arch = (math.sin((0.12 + 0.80 * u) * math.pi) ** 0.50) * (0.78 + 0.42 * u)
            anal_anchors.append({
                "x": sx - ux * (h_dn * 0.86 + lift),
                "y": sy - uy * (h_dn * 0.86 + lift),
                "z": sz - uz * (h_dn * 0.86 + lift),
                "dx": dx, "dy": dy, "dz": dz,
                "bx": -fx * 0.82 - ux * 0.48,
                "by": -fy * 0.82 - uy * 0.48,
                "bz": -fz * 0.82 - uz * 0.48,
                "bend": lerp(0.32, 0.46, u),
                "nx": lx, "ny": ly, "nz": lz,
                "tx": -fx, "ty": -fy, "tz": -fz,
                "len": L * (0.30 + 0.66 * arch) * flare,
                "baseS": spine_t * 0.50,
            })
        self.fin_anal.update(anal_anchors, dt, t + 2.1, flow_boost)

        # 4. Twin Pelvic Throat Ribbons
        for fin, side in ((self.fin_pelvic_l, 1.0), (self.fin_pelvic_r, -1.0)):
            mv = fin.num_rays
            p_anchors: list[dict[str, float]] = []
            for m in range(mv):
                u = m / (mv - 1)
                spine_t = lerp(0.24, 0.32, u)
                sx, sy, sz, s_yaw, s_pitch, _ = self.sample_spine(spine_t)
                fx, fy, fz, ux, uy, uz, lx, ly, lz = self._spine_frame(s_yaw, s_pitch)
                _, h_dn, h_lat, lift = betta_body_profile(spine_t, L)
                sweep = lerp(0.22, 0.54, u) + 0.08 * math.sin(self.swim_phase * 0.85 + side)
                dx = -ux * math.cos(sweep) - fx * math.sin(sweep) + lx * (side * 0.14)
                dy = -uy * math.cos(sweep) - fy * math.sin(sweep)
                dz = -uz * math.cos(sweep) - fz * math.sin(sweep) + lz * (side * 0.14)
                inv = 1.0 / max(1e-6, math.sqrt(dx * dx + dy * dy + dz * dz))
                dx *= inv; dy *= inv; dz *= inv
                p_anchors.append({
                    "x": sx - ux * (h_dn * 0.88 + lift) + lx * (side * h_lat * 0.34),
                    "y": sy - uy * (h_dn * 0.88 + lift) + ly * (side * h_lat * 0.34),
                    "z": sz - uz * (h_dn * 0.88 + lift) + lz * (side * h_lat * 0.34),
                    "dx": dx, "dy": dy, "dz": dz,
                    "bx": -fx * 0.88 - ux * 0.32,
                    "by": -fy * 0.88 - uy * 0.32,
                    "bz": -fz * 0.88 - uz * 0.32,
                    "bend": 0.72,
                    "nx": lx, "ny": ly, "nz": lz,
                    "tx": -fx, "ty": -fy, "tz": -fz,
                    "len": L * (0.58 - 0.28 * (u ** 1.15)),
                    "baseS": 0.18,
                })
            fin.update(p_anchors, dt, t + (0.3 if side > 0 else 1.4), flow_boost)

        # 5. Translucent Pectoral Wings
        px, py, pz, p_yaw, p_pitch, _ = self.sample_spine(0.29)
        fx, fy, fz, ux, uy, uz, lx, ly, lz = self._spine_frame(p_yaw, p_pitch)
        _, h_dn, h_lat, _ = betta_body_profile(0.29, L)
        for fin, side in ((self.fin_pec_l, 1.0), (self.fin_pec_r, -1.0)):
            mp = fin.num_rays
            flutter = 0.26 * math.sin(self.swim_phase * 1.1 + (0.0 if side > 0 else 0.7))
            bx0 = px - ux * (h_dn * 0.20) + lx * (side * h_lat * 0.94)
            by0 = py - uy * (h_dn * 0.20) + ly * (side * h_lat * 0.94)
            bz0 = pz - uz * (h_dn * 0.20) + lz * (side * h_lat * 0.94)
            pec_anchors: list[dict[str, float]] = []
            for m in range(mp):
                u = m / (mp - 1)
                c = (u - 0.5) * 2.0
                v_fan = c * 0.54 - 0.14
                lat_out = side * (0.40 + flutter)
                dx = -fx * math.cos(v_fan) - ux * math.sin(v_fan) + lx * lat_out
                dy = -fy * math.cos(v_fan) - uy * math.sin(v_fan) + ly * lat_out
                dz = -fz * math.cos(v_fan) - uz * math.sin(v_fan) + lz * lat_out
                inv = 1.0 / max(1e-6, math.sqrt(dx * dx + dy * dy + dz * dz))
                dx *= inv; dy *= inv; dz *= inv
                pec_anchors.append({
                    "x": bx0, "y": by0, "z": bz0,
                    "dx": dx, "dy": dy, "dz": dz,
                    "bx": -fx, "by": -fy, "bz": -fz,
                    "bend": 0.25,
                    "nx": ux, "ny": uy, "nz": uz,
                    "tx": lx * side, "ty": ly * side, "tz": lz * side,
                    "len": L * (0.36 - 0.10 * c * c),
                    "baseS": 0.18,
                })
            fin.update(pec_anchors, dt, t + (0.0 if side > 0 else 1.1), 0.92)

    def step(self, dt: float) -> None:
        dt = min(dt, 0.05)
        self.sim_time += dt
        self._update_steering(dt)
        self._enforce_spine_constraints(dt)
        self.colors.update(dt, self.sim_time, self.yaw_rate, self.max_curvature)
        self._update_fins(dt)


class AsciiRenderer:
    """24bit True Color 指向性モノスペース文字レンダラー（ダブルバッファ＋RLE出力）。"""

    CELL_ASPECT = 2.0

    def __init__(self, cols: int, rows: int, bg_rgb: tuple[int, int, int]) -> None:
        self.bg_rgb = bg_rgb
        self.resize(cols, rows)

    def resize(self, cols: int, rows: int) -> None:
        self.cols = cols
        self.rows = rows
        self.size = cols * rows
        self.density = [0.0] * self.size
        self.zbuf = [-1e9] * self.size
        self.cr = [0.0] * self.size
        self.cg = [0.0] * self.size
        self.cb = [0.0] * self.size
        self.dir_x = [0.0] * self.size
        self.dir_y = [0.0] * self.size
        self.light = [0.0] * self.size
        self.kind = [0] * self.size
        self.fin_tag = [-1] * self.size
        self.ch_override = [0] * self.size

    def _clear(self) -> None:
        n = self.size
        self.density[:] = [0.0] * n
        self.zbuf[:] = [-1e9] * n
        self.cr[:] = [0.0] * n
        self.cg[:] = [0.0] * n
        self.cb[:] = [0.0] * n
        self.dir_x[:] = [0.0] * n
        self.dir_y[:] = [0.0] * n
        self.light[:] = [0.0] * n
        self.kind[:] = [0] * n
        self.fin_tag[:] = [-1] * n
        self.ch_override[:] = [0] * n

    def _rasterize_fin_triangle(
        self,
        x0: float, y0: float, z0: float, u0: float, v0: float, s0: float,
        x1: float, y1: float, z1: float, u1: float, v1: float, s1: float,
        x2: float, y2: float, z2: float, u2: float, v2: float, s2: float,
        flow_dx: float, flow_dy: float,
        fin: FinRibbonMesh3D,
        tag_id: int,
        strip_i: int,
        seg_j: int,
        sim_time: float,
        colors: LuminescentColorEngine,
    ) -> None:
        cols, rows = self.cols, self.rows
        min_x = max(0, int(min(x0, x1, x2)))
        max_x = min(cols - 1, int(max(x0, x1, x2)))
        min_y = max(0, int(min(y0, y1, y2)))
        max_y = min(rows - 1, int(max(y0, y1, y2)))
        if max_x < min_x or max_y < min_y:
            return

        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-5:
            return
        inv_denom = 1.0 / denom
        dw0_dx = (y1 - y2) * inv_denom
        dw0_dy = (x2 - x1) * inv_denom
        dw1_dx = (y2 - y0) * inv_denom
        dw1_dy = (x0 - x2) * inv_denom

        px_s = min_x + 0.5
        py_s = min_y + 0.5
        w0_row = ((y1 - y2) * (px_s - x2) + (x2 - x1) * (py_s - y2)) * inv_denom
        w1_row = ((y2 - y0) * (px_s - x2) + (x0 - x2) * (py_s - y2)) * inv_denom

        density, zbuf = self.density, self.zbuf
        cr, cg, cb = self.cr, self.cg, self.cb
        dir_x, dir_y = self.dir_x, self.dir_y
        light, kind = self.light, self.kind
        fin_tag, ch_override = self.fin_tag, self.ch_override

        fin_id = fin.fin_id
        ray_freq = fin.ray_count_visual * TAU
        base_dens = fin.ray_density
        translucency = fin.translucency
        tip_glow = fin.tip_glow
        scallop_freq = fin.scallop_freq
        scallop_amp = fin.scallop_amp
        cyan_start = fin.cyan_start
        is_pec = fin.is_pectoral
        t_phase = sim_time * 2.6 + fin_id * 1.4
        cos_fn, sin_fn = math.cos, math.sin

        for y in range(min_y, max_y + 1):
            w0, w1 = w0_row, w1_row
            row_off = y * cols
            for x in range(min_x, max_x + 1):
                w2 = 1.0 - w0 - w1
                if w0 >= -0.002 and w1 >= -0.002 and w2 >= -0.002:
                    u = clamp(w0 * u0 + w1 * u1 + w2 * u2, 0.0, 1.0)
                    v = max(0.0, w0 * v0 + w1 * v1 + w2 * v2)
                    edge_lim = (
                        0.945
                        + scallop_amp * sin_fn(u * scallop_freq + t_phase * 0.42)
                        + (scallop_amp * 0.45) * cos_fn(u * (scallop_freq * 2.15) - t_phase * 0.65)
                    )
                    if v < edge_lim:
                        if v > edge_lim - 0.22:
                            ef = (edge_lim - v) / 0.22
                            edge_fade = ef * ef * (3.0 - 2.0 * ef)
                        else:
                            edge_fade = 1.0
                        ray_c = 0.5 + 0.5 * cos_fn(u * ray_freq)
                        ray_rib = (ray_c * ray_c) * (0.30 + 0.70 * ray_c)
                        pleat = 0.5 + 0.5 * sin_fn(u * 14.0 + v * 5.8 - t_phase)
                        radial_body = 1.0 - 0.44 * (v ** 0.84)
                        alpha = base_dens * edge_fade * (0.22 * radial_body + 0.56 * ray_rib + 0.22 * pleat * radial_body)

                        rim_band = 0.0
                        if v > 0.66:
                            rim_u = (v - 0.66) / max(0.05, edge_lim - 0.66)
                            rim_band = sin_fn(rim_u * math.pi) * tip_glow
                            alpha += rim_band * 0.30 * edge_fade

                        if alpha > 0.052:
                            idx = row_off + x
                            z = w0 * z0 + w1 * z1 + w2 * z2
                            prev_tag = fin_tag[idx]
                            if not (prev_tag == -2 and z < zbuf[idx] - 0.14):
                                same_local = False
                                if prev_tag >= 0:
                                    p_fin = prev_tag // 10000
                                    if p_fin == fin_id:
                                        rem = prev_tag - p_fin * 10000
                                        if abs(rem // 100 - strip_i) <= 1 and abs(rem % 100 - seg_j) <= 1:
                                            same_local = True

                                if not same_local or alpha > density[idx]:
                                    s = w0 * s0 + w1 * s1 + w2 * s2
                                    r, g, b = colors.sample_fin_rgb(v, ray_rib, pleat, rim_band, s, cyan_start)
                                    cell_kind = 3 if rim_band > 0.24 else (2 if ray_rib > 0.45 else 1)
                                    old_d = density[idx]

                                    if old_d <= 0.0 or prev_tag == -1 or same_local:
                                        density[idx] = alpha
                                        zbuf[idx] = z
                                        cr[idx] = r; cg[idx] = g; cb[idx] = b
                                        dir_x[idx] = flow_dx; dir_y[idx] = flow_dy
                                        light[idx] = clamp(0.32 + 0.44 * ray_rib + 0.24 * pleat + 0.30 * rim_band, 0.0, 1.0)
                                        kind[idx] = cell_kind
                                        fin_tag[idx] = tag_id
                                        ch_override[idx] = 0
                                    elif prev_tag == -2:
                                        vm = clamp(alpha * (0.58 if is_pec else 0.46), 0.0, 0.62)
                                        cr[idx] = min(255.0, cr[idx] * (1.0 - vm * 0.50) + r * vm)
                                        cg[idx] = min(255.0, cg[idx] * (1.0 - vm * 0.50) + g * vm)
                                        cb[idx] = min(255.0, cb[idx] * (1.0 - vm * 0.50) + b * vm)
                                        density[idx] = min(1.0, old_d + alpha * 0.14)
                                        if is_pec and ray_rib > 0.58 and ch_override[idx] == 0:
                                            dir_x[idx] = flow_dx; dir_y[idx] = flow_dy
                                            kind[idx] = 2
                                    else:
                                        added = alpha * translucency
                                        new_d = min(0.98, old_d + added * (1.0 - old_d * 0.40))
                                        fb = 1.22 if z > zbuf[idx] else 0.84
                                        w_new = (added * fb) / max(1e-4, old_d + added * fb)
                                        w_old = 1.0 - w_new
                                        density[idx] = new_d
                                        if z > zbuf[idx]:
                                            zbuf[idx] = z
                                            dir_x[idx] = flow_dx; dir_y[idx] = flow_dy
                                            kind[idx] = cell_kind
                                        cr[idx] = min(255.0, cr[idx] * w_old + r * w_new + r * 0.20 * added)
                                        cg[idx] = min(255.0, cg[idx] * w_old + g * w_new + g * 0.20 * added)
                                        cb[idx] = min(255.0, cb[idx] * w_old + b * w_new + b * 0.20 * added)
                                        light[idx] = min(1.0, max(light[idx], 0.36 + 0.46 * ray_rib + 0.28 * rim_band) + 0.12)
                                        fin_tag[idx] = tag_id
                w0 += dw0_dx
                w1 += dw1_dx
            w0_row += dw0_dy
            w1_row += dw1_dy

    def _draw_fin(self, fin: FinRibbonMesh3D, sim_time: float, colors: LuminescentColorEngine) -> None:
        m_cnt, k_cnt = fin.num_rays, fin.num_segs
        inv_m = 1.0 / max(1, m_cnt - 1)
        inv_k = 1.0 / max(1, k_cnt - 1)
        aspect = self.CELL_ASPECT
        inv_aspect = 1.0 / aspect
        base_tag = fin.fin_id * 10000

        for m in range(m_cnt - 1):
            u0, u1 = m * inv_m, (m + 1) * inv_m
            rx0, ry0, rz0, rs0 = fin.px[m], fin.py[m], fin.pz[m], fin.ps[m]
            rx1, ry1, rz1, rs1 = fin.px[m + 1], fin.py[m + 1], fin.pz[m + 1], fin.ps[m + 1]
            for k in range(k_cnt - 1):
                v0, v1 = k * inv_k, (k + 1) * inv_k
                ax, ay, az = rx0[k] * aspect, ry0[k], rz0[k]
                bx, by, bz = rx1[k] * aspect, ry1[k], rz1[k]
                cx, cy, cz = rx1[k + 1] * aspect, ry1[k + 1], rz1[k + 1]
                dx, dy, dz = rx0[k + 1] * aspect, ry0[k + 1], rz0[k + 1]
                flow_dx = ((dx - ax) + (cx - bx)) * 0.5 * inv_aspect
                flow_dy = ((dy - ay) + (cy - by)) * 0.5
                tag = base_tag + m * 100 + k

                self._rasterize_fin_triangle(
                    ax, ay, az, u0, v0, rs0[k],
                    bx, by, bz, u1, v0, rs1[k],
                    cx, cy, cz, u1, v1, rs1[k + 1],
                    flow_dx, flow_dy, fin, tag, m, k, sim_time, colors,
                )
                self._rasterize_fin_triangle(
                    ax, ay, az, u0, v0, rs0[k],
                    cx, cy, cz, u1, v1, rs1[k + 1],
                    dx, dy, dz, u0, v1, rs0[k + 1],
                    flow_dx, flow_dy, fin, tag, m, k, sim_time, colors,
                )

    def _draw_body(self, sim: BettaSimulation3D) -> None:
        cols, rows = self.cols, self.rows
        L = sim.body_len
        n_sub = 34
        aspect = self.CELL_ASPECT
        inv_aspect = 1.0 / aspect

        pts: list[tuple[float, float, float, float, float, float, float, float]] = []
        for i in range(n_sub):
            t = i / (n_sub - 1)
            x, y, z, yaw, pitch, _ = sim.sample_spine(t)
            h_up, h_dn, h_lat, lift = betta_body_profile(t, L)
            _, _, _, ux, uy, uz, _, _, _ = sim._spine_frame(yaw, pitch)
            pts.append((x - ux * lift, y - uy * lift, z - uz * lift, t, h_up, h_dn, h_lat, yaw))

        density, zbuf = self.density, self.zbuf
        cr, cg, cb = self.cr, self.cg, self.cb
        dir_x, dir_y = self.dir_x, self.dir_y
        light, kind = self.light, self.kind
        fin_tag, ch_override = self.fin_tag, self.ch_override
        colors = sim.colors
        t_now = sim.sim_time
        lx_l, ly_l, lz_l = 0.16, -0.66, 0.73

        for i in range(n_sub - 1):
            ax, ay, az, ta, up_a, dn_a, lat_a, yaw_a = pts[i]
            bx, by, bz, tb, up_b, dn_b, lat_b, _ = pts[i + 1]
            max_r = max(up_a, up_b, dn_a, dn_b, lat_a, lat_b) + 0.55
            min_x = max(0, int((min(ax, bx) - max_r) * aspect))
            max_x = min(cols - 1, int((max(ax, bx) + max_r) * aspect))
            min_y = max(0, int(min(ay, by) - max_r))
            max_y = min(rows - 1, int(max(ay, by) + max_r))

            abx, aby, abz = bx - ax, by - ay, bz - az
            ab2 = abx * abx + aby * aby
            inv_ab2 = 1.0 / ab2 if ab2 > 1e-6 else 0.0
            t_len = math.hypot(abx, aby)
            tan_x = abx / t_len if t_len > 1e-5 else 1.0
            tan_y = aby / t_len if t_len > 1e-5 else 0.0

            for y in range(min_y, max_y + 1):
                wy = y + 0.5
                row_off = y * cols
                for x in range(min_x, max_x + 1):
                    wx = (x + 0.5) * inv_aspect
                    u = clamp(((wx - ax) * abx + (wy - ay) * aby) * inv_ab2, 0.0, 1.0) if inv_ab2 > 0.0 else 0.5
                    px, py, pz = ax + abx * u, ay + aby * u, az + abz * u
                    t_body = ta + (tb - ta) * u
                    h_up = max(0.24, up_a + (up_b - up_a) * u)
                    h_dn = max(0.24, dn_a + (dn_b - dn_a) * u)
                    h_lat = max(0.20, lat_a + (lat_b - lat_a) * u)

                    dx, dy = wx - px, wy - py
                    ry_rad = h_up if dy < 0.0 else h_dn
                    rx_rad = max(h_lat, abs(math.sin(yaw_a)) * h_lat + 0.25 * (h_up + h_dn) * 0.5)
                    d_vert = dy / ry_rad
                    d_horiz = dx / max(rx_rad, ry_rad * 0.70)
                    d_norm = math.hypot(d_vert, d_horiz * (1.0 if abs(abx) < 0.08 else 0.56))

                    if d_norm < 1.12:
                        edge_cov = clamp((1.12 - d_norm) / 0.12, 0.0, 1.0) if d_norm >= 1.0 else 1.0
                        z_surf = math.sqrt(max(0.0, 1.0 - min(1.0, d_norm * d_norm)))
                        world_z = pz + z_surf * h_lat
                        idx = row_off + x
                        if world_z >= zbuf[idx] - 0.05:
                            nx, ny, nz = d_horiz * 0.42, d_vert * 0.88, max(0.14, z_surf)
                            inv_n = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
                            nnx, nny, nnz = nx * inv_n, ny * inv_n, nz * inv_n
                            ndotl = clamp(nnx * lx_l + nny * ly_l + nnz * lz_l, 0.0, 1.0)
                            spec = clamp(nnx * 0.15 + nny * (-0.52) + nnz * 0.84, 0.0, 1.0) ** 5.0
                            rim = (1.0 - clamp(nnz, 0.0, 1.0)) ** 1.65
                            scale_g = clamp(
                                0.5 + 0.5 * math.sin(t_body * 58.0 + d_vert * 7.2 - t_now * 0.7)
                                * math.cos(t_body * 46.0 - d_vert * 8.0),
                                0.0,
                                1.0,
                            )
                            gill_arc = 0.265 - 0.052 * d_vert * d_vert
                            is_gill = 0.20 < t_body < 0.285 and -0.52 < d_vert < 0.66 and abs(t_body - gill_arc) < 0.011
                            is_gsh = 0.21 < t_body < 0.305 and -0.48 < d_vert < 0.62 and abs(t_body - (gill_arc + 0.018)) < 0.012
                            shade = clamp(0.28 + 0.52 * ndotl + 0.36 * spec + 0.14 * scale_g, 0.10, 1.0)
                            if is_gill:
                                shade = clamp(shade + 0.26, 0.0, 1.0)
                            if is_gsh:
                                shade = clamp(shade * 0.52, 0.08, 1.0)
                            body_d = clamp((0.54 + 0.46 * z_surf + 0.08 * scale_g) * edge_cov, 0.0, 1.0)
                            r, g, b = colors.sample_body_rgb(t_body, d_vert, shade, rim, scale_g, t_body * 0.52)

                            if edge_cov >= 0.96 or density[idx] <= 0.0:
                                density[idx] = body_d
                                zbuf[idx] = world_z
                                cr[idx] = r; cg[idx] = g; cb[idx] = b
                                dir_x[idx] = tan_x; dir_y[idx] = tan_y
                                light[idx] = shade
                                kind[idx] = 4
                                fin_tag[idx] = -2
                                ch_override[idx] = 0
                            else:
                                density[idx] = max(density[idx], body_d)
                                zbuf[idx] = max(zbuf[idx], world_z)
                                cr[idx] = cr[idx] * (1.0 - edge_cov) + r * edge_cov
                                cg[idx] = cg[idx] * (1.0 - edge_cov) + g * edge_cov
                                cb[idx] = cb[idx] * (1.0 - edge_cov) + b * edge_cov
                                dir_x[idx] = tan_x; dir_y[idx] = tan_y
                                light[idx] = max(light[idx], shade * edge_cov)
                                kind[idx] = 4
                                fin_tag[idx] = -2

        # 横向きプロファイルの瞳（手前側のみ描画）
        ex0, ey0, ez0, e_yaw, e_pitch, _ = sim.sample_spine(0.13)
        _, _, _, ux, uy, uz, lx, ly, lz = sim._spine_frame(e_yaw, e_pitch)
        e_up, _, e_lat, e_lift = betta_body_profile(0.13, L)
        if e_up >= 0.65:
            for side in (-1.0, 1.0):
                if lz * side < 0.24:
                    continue
                wx = ex0 + ux * (e_up * 0.22 - e_lift) + lx * (side * e_lat * 0.78)
                wy = ey0 + uy * (e_up * 0.22 - e_lift) + ly * (side * e_lat * 0.78)
                wz = ez0 + uz * (e_up * 0.22 - e_lift) + lz * (side * e_lat * 0.96)
                gx, gy = int(round(wx * aspect)), int(round(wy))
                if 1 <= gx < cols - 1 and 1 <= gy < rows - 1:
                    for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        r_idx = (gy + oy) * cols + (gx + ox)
                        cr[r_idx] *= 0.28; cg[r_idx] *= 0.28; cb[r_idx] *= 0.28
                        ch_override[r_idx] = ord(":")
                        kind[r_idx] = 5
                    e_idx = gy * cols + gx
                    ch_override[e_idx] = ord("@")
                    density[e_idx] = 1.0
                    zbuf[e_idx] = wz + 0.8
                    light[e_idx] = 1.0
                    kind[e_idx] = 5
                    cr[e_idx] = 255.0; cg[e_idx] = 246.0; cb[e_idx] = 198.0

    def _choose_glyph(self, idx: int, x: int, y: int) -> str:
        ov = self.ch_override[idx]
        if ov != 0:
            return chr(ov)
        k = self.kind[idx]
        d = self.density[idx]
        lv = self.light[idx]
        h = ((x * 73856093) ^ (y * 19349663)) & 0xFFFFFFFF

        if k == 4:
            if d < 0.34:
                return pick_directional_glyph(self.dir_x[idx], self.dir_y[idx], False)
            if lv > 0.80:
                return BODY_PEAK_GLYPHS[h % len(BODY_PEAK_GLYPHS)]
            if lv > 0.60:
                return BODY_LIT_GLYPHS[h % len(BODY_LIT_GLYPHS)]
            if lv > 0.38:
                return BODY_MID_GLYPHS[h % len(BODY_MID_GLYPHS)]
            if lv > 0.22:
                return BODY_SHADE_GLYPHS[h % len(BODY_SHADE_GLYPHS)]
            return ";" if (h & 1) else ":"

        slash = pick_directional_glyph(self.dir_x[idx], self.dir_y[idx], d > 0.56)
        if k == 3:
            if d > 0.60:
                return slash if h % 3 == 0 else ("$" if h % 3 == 1 else "#")
            if d > 0.32:
                return slash if h % 2 == 0 else ";"
            return ":" if h % 3 == 0 else (";" if h % 3 == 1 else ".")
        if k == 2:
            if d > 0.78:
                m4 = h % 4
                return "8" if m4 == 0 else ("#" if m4 == 1 else ("$" if m4 == 2 else slash))
            if d > 0.52:
                return "#" if h % 3 == 0 else slash
            if d > 0.28:
                return ";" if h % 3 == 0 else slash
            return ":" if h % 2 == 0 else slash

        if d > 0.64:
            return "#" if h % 3 == 0 else slash
        if d > 0.38:
            return slash if h % 3 == 0 else (";" if h % 3 == 1 else ":")
        if d > 0.16:
            return ":" if h % 2 == 0 else ";"
        return "." if h % 3 == 0 else ":"

    def render_frame(self, sim: BettaSimulation3D) -> str:
        self._clear()
        self._draw_body(sim)
        for fin in sim.all_fins:
            self._draw_fin(fin, sim.sim_time, sim.colors)

        cols, rows = self.cols, self.rows
        density, cr, cg, cb, ch_override = self.density, self.cr, self.cg, self.cb, self.ch_override
        bg_r, bg_g, bg_b = self.bg_rgb

        out: list[str] = [f"\033[?2026h\033[H\033[48;2;{bg_r};{bg_g};{bg_b}m\033[1m"]
        append = out.append
        prev_rgb = (-1, -1, -1)

        for y in range(rows):
            row_off = y * cols
            col_limit = cols - 1 if y == rows - 1 else cols
            space_run = 0
            for x in range(col_limit):
                idx = row_off + x
                if density[idx] <= 0.052 and ch_override[idx] == 0:
                    space_run += 1
                    continue
                if space_run > 0:
                    append(" " * space_run)
                    space_run = 0
                ri = int(clamp(cr[idx], 0.0, 255.0))
                gi = int(clamp(cg[idx], 0.0, 255.0))
                bi = int(clamp(cb[idx], 0.0, 255.0))
                rgb = (ri, gi, bi)
                if rgb != prev_rgb:
                    append(f"\033[38;2;{ri};{gi};{bi}m")
                    prev_rgb = rgb
                append(self._choose_glyph(idx, x, y))
            if space_run > 0:
                append(" " * space_run)
            if y < rows - 1:
                append("\r\n")

        append("\033[?2026l")
        return "".join(out)


def run_animation(
    fps: float = 28.0,
    bg_mode: str = "void",
    palette_key: str = "amber-cobalt",
    seed: int | None = None,
    max_frames: int | None = None,
) -> None:
    """フルスクリーン・ダブルバッファリングで発光ベタ ASCII アニメーションを実行する。"""
    bg_rgb = BG_PRESETS.get(bg_mode, BG_PRESETS["void"])
    palette_idx = next((i for i, p in enumerate(PALETTES) if p["key"] == palette_key), 0)
    frame_interval = 1.0 / max(1.0, fps)

    term = shutil.get_terminal_size((120, 38))
    cols = max(48, term.columns)
    rows = max(18, term.lines)

    sim = BettaSimulation3D(world_w=cols * 0.5, world_h=float(rows), palette_idx=palette_idx, seed=seed)
    for _ in range(60):
        sim.step(1.0 / 30.0)
    renderer = AsciiRenderer(cols=cols, rows=rows, bg_rgb=bg_rgb)

    running = True

    def _handle_signal(_signum: int, _frame: object) -> None:
        nonlocal running
        running = False

    prev_sigterm = signal.signal(signal.SIGTERM, _handle_signal)
    stdout = sys.stdout
    try:
        stdout.write(f"\033[?1049h\033[?25l\033[48;2;{bg_rgb[0]};{bg_rgb[1]};{bg_rgb[2]}m\033[2J\033[H")
        stdout.flush()

        last_time = time.perf_counter()
        frames_done = 0
        while running:
            now = time.perf_counter()
            dt = now - last_time
            last_time = now

            cur_term = shutil.get_terminal_size((cols, rows))
            new_cols = max(48, cur_term.columns)
            new_rows = max(18, cur_term.lines)
            if new_cols != cols or new_rows != rows:
                cols, rows = new_cols, new_rows
                sim.resize(cols * 0.5, float(rows))
                renderer.resize(cols, rows)
                stdout.write(f"\033[48;2;{bg_rgb[0]};{bg_rgb[1]};{bg_rgb[2]}m\033[2J")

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
        description="漆黒空間に発光する横向きプロファイルのベタ（闘魚）ジェネレーティブ ASCII アート"
    )
    parser.add_argument("--fps", type=float, default=28.0, help="目標フレームレート（デフォルト: 28）")
    parser.add_argument(
        "--bg",
        choices=tuple(BG_PRESETS.keys()),
        default="void",
        help="背景色プリセット: void/black（漆黒・デフォルト）または abyss/navy（極暗い紺色）",
    )
    parser.add_argument(
        "--palette",
        choices=tuple(str(p["key"]) for p in PALETTES),
        default="amber-cobalt",
        help="発光カラーパレット（デフォルト: amber-cobalt）",
    )
    parser.add_argument("--ascii-only", action="store_true", help="互換オプション（常に厳密な7bit ASCII文字のみで描画）")
    parser.add_argument("--seed", type=int, default=None, help="乱数シード（再現用・省略可）")
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = parse_args()
    run_animation(
        fps=args.fps,
        bg_mode=args.bg,
        palette_key=args.palette,
        seed=args.seed,
    )
