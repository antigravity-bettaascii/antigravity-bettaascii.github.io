#!/usr/bin/env python3
"""
Generative Betta Fish (闘魚) Terminal ASCII Art Animation.

数式と物理シミュレーションにより、多関節スパイン・流体的にたなびくヒレ・
振り返り時の構造色（イリデッセンス）変色ウェーブを毎フレームリアルタイム計算し、
24bit True Color ANSIエスケープシーケンスでダブルバッファ描画します。

標準ライブラリのみ（math, time, sys, shutil, colorsys, random, signal, argparse）で動作します。
"""

from __future__ import annotations

import argparse
import colorsys
import math
import random
import shutil
import signal
import sys
import time
from collections import deque
from dataclasses import dataclass

# 濃淡マッピング用ASCIIランプ（薄い透け感 -> 密度の高い胴体・頭）
# モナスペースフォントのインク面積順に調整: 空白 -> 淡い縁 -> ヒレの重なり -> 胴体・頭
DENSITY_RAMP = " .,:;-~=+*%#@"
RAMP_LAST = len(DENSITY_RAMP) - 1

# ベタ特有のイリデッセンス（構造色）カラーパレット
# (name, base_hue, tip_hue, saturation, value)
# HSV色相環上で滑らかに遷移するよう設計
BETTA_PALETTE = [
    ("Deep Sapphire", 0.60, 0.51, 0.86, 0.98),   # ルミナスサファイア -> エレクトリックシアン縁
    ("Turquoise",     0.49, 0.41, 0.84, 0.98),   # ターコイズ -> アクアマリン縁
    ("Amber Gold",    0.095, 0.145, 0.90, 1.00), # 琥珀／ゴールド -> シャンパン縁
    ("Crimson Red",   0.985, 0.055, 0.86, 1.00), # ルビークリムゾン -> コーラルスカーレット縁
    ("Royal Violet",  0.77, 0.88, 0.82, 0.98),   # ロイヤルバイオレット -> オーキッドローズ縁
]

BG_PRESETS = {
    "navy": (3, 6, 15),   # 極暗い紺色（水槽の深み＋発光感）
    "black": (0, 0, 0),   # 漆黒
}


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def wrap_angle(a: float) -> float:
    """角度を (-pi, pi] に正規化する。"""
    two_pi = math.tau
    a = (a + math.pi) % two_pi - math.pi
    return a


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_hue(h0: float, h1: float, t: float) -> float:
    """HSV色相環の最短経路で滑らかに補間する。"""
    diff = (h1 - h0 + 0.5) % 1.0 - 0.5
    return (h0 + diff * t) % 1.0


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge0 == edge1:
        return 0.0
    t = clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def body_half_width(t: float, length: float) -> float:
    """
    ベタの流線型ボディの半幅プロファイル（t=0: 吻端, t=1: 尾柄）。
    頭〜鰓蓋（t≈0.25）でふっくらし、尾柄へ向けてしなやかに細くなる。
    """
    if t <= 0.0:
        return 0.0
    if t < 0.25:
        u = t / 0.25
        profile = math.sin(u * math.pi * 0.5) ** 0.78
        return length * 0.108 * profile
    u = (t - 0.25) / 0.75
    taper = (1.0 - u) ** 1.45
    peduncle = 0.20 * (u ** 0.85)
    return length * 0.108 * (0.83 * taper + peduncle)


@dataclass
class Bubble:
    x: float
    y: float
    vx: float
    vy: float
    age: float
    max_age: float
    phase: float
    hue: float
    kind: int  # 0: '.', 1: '°', 2: 'o'


@dataclass
class WaterMote:
    x: float
    y: float
    vx: float
    vy: float
    phase: float
    brightness: float


class FinRibbonMesh:
    """
    ベタ特有の長く揺らぐヒレを、物理的な流体追従フィラメント格子（M本の条 × K個の制御点）
    としてシミュレーションするクラス。
    先端ほど復元力を弱め、位相シフトしたサイン波うねりを与えることで
    進行方向に対して遅れて「ふわっ」とたなびくシルク状の動きを実現する。
    """

    def __init__(
        self,
        fin_id: int,
        num_rays: int,
        num_segs: int,
        ray_density: float,
        wave_freq: float,
        wave_speed: float,
        wave_amp: float,
        stiffness: float,
        ray_count_visual: float,
        translucency: float,
        tip_glow: float,
    ) -> None:
        self.fin_id = fin_id
        self.num_rays = num_rays
        self.num_segs = num_segs
        self.ray_density = ray_density
        self.wave_freq = wave_freq
        self.wave_speed = wave_speed
        self.wave_amp = wave_amp
        self.stiffness = stiffness
        self.ray_count_visual = ray_count_visual
        self.translucency = translucency
        self.tip_glow = tip_glow

        # 各頂点のワールド座標 [ray][seg]
        self.px: list[list[float]] = [[0.0] * num_segs for _ in range(num_rays)]
        self.py: list[list[float]] = [[0.0] * num_segs for _ in range(num_rays)]
        # 各頂点の色伝播座標 s ∈ [0, 1]（頭=0 -> 尾びれ先端=1）
        self.ps: list[list[float]] = [[0.0] * num_segs for _ in range(num_rays)]
        self.initialized = False

    def reset_to_pose(
        self,
        anchors: list[tuple[float, float, float, float, float]],
    ) -> None:
        """初期配置（ジャンプなしで自然開始するため）。"""
        k_max = self.num_segs - 1
        for m, (ax, ay, rest_ang, total_len, base_s) in enumerate(anchors):
            seg_len = total_len / k_max
            ca = math.cos(rest_ang)
            sa = math.sin(rest_ang)
            s_reach = min(1.0 - base_s, 0.44)
            for k in range(self.num_segs):
                frac = k / k_max
                self.px[m][k] = ax + ca * (seg_len * k)
                self.py[m][k] = ay + sa * (seg_len * k)
                self.ps[m][k] = clamp(base_s + frac * s_reach, 0.0, 1.0)
        self.initialized = True

    def update(
        self,
        anchors: list[tuple[float, float, float, float, float]],
        dt: float,
        sim_time: float,
        flow_boost: float = 1.0,
    ) -> None:
        """
        anchors: [(ax, ay, rest_angle, total_len, base_s), ...] (len == num_rays)
        流体慣性＋距離制約＋先端増幅サイン波によりヒレの各条を更新する。
        """
        if not self.initialized:
            self.reset_to_pose(anchors)
            return

        k_max = self.num_segs - 1
        inv_kmax = 1.0 / k_max
        inv_mmax = 1.0 / max(1, self.num_rays - 1)
        w_speed = self.wave_speed
        w_freq = self.wave_freq
        w_amp = self.wave_amp * flow_boost
        base_stiff = self.stiffness

        for m, (ax, ay, rest_ang, total_len, base_s) in enumerate(anchors):
            rx = self.px[m]
            ry = self.py[m]
            rs = self.ps[m]
            rx[0] = ax
            ry[0] = ay
            rs[0] = base_s

            seg_len = total_len * inv_kmax
            u_ray = m * inv_mmax
            ray_phase = u_ray * 5.2 + self.fin_id * 1.7
            ca = math.cos(rest_ang)
            sa = math.sin(rest_ang)
            nx = -sa
            ny = ca
            s_reach = min(1.0 - base_s, 0.44)

            for k in range(1, self.num_segs):
                frac = k * inv_kmax
                rs[k] = clamp(base_s + frac * s_reach, 0.0, 1.0)

                prev_x = rx[k - 1]
                prev_y = ry[k - 1]

                # 流体的なうねり（先端ほど振幅が大きく、進行方向へ位相シフト）
                wave = (
                    math.sin(frac * w_freq - sim_time * w_speed + ray_phase)
                    + 0.35 * math.sin(frac * (w_freq * 1.8) - sim_time * (w_speed * 1.37) + ray_phase * 1.7)
                )
                lat_offset = wave * w_amp * seg_len * (frac ** 1.35)

                # 理想姿勢のターゲット位置
                tx = prev_x + ca * seg_len + nx * lat_offset
                ty = prev_y + sa * seg_len + ny * lat_offset

                # 先端ほど柔らかく遅れて追従する（ふわっとした慣性残像）
                stiff_k = base_stiff * (1.0 - 0.72 * (frac ** 0.85))
                blend = 1.0 - math.exp(-stiff_k * dt)

                # 現在位置（流体慣性）からターゲットへ滑らかにブレンド
                cx = rx[k] + (tx - rx[k]) * blend
                cy = ry[k] + (ty - ry[k]) * blend

                # 距離制約でヒレの長さを厳密に保ち、破綻を防ぐ
                dx = cx - prev_x
                dy = cy - prev_y
                dist = math.hypot(dx, dy)
                if dist > 1e-6:
                    scale = seg_len / dist
                    rx[k] = prev_x + dx * scale
                    ry[k] = prev_y + dy * scale
                else:
                    rx[k] = tx
                    ry[k] = ty

        # 隣接する条同士をわずかに平滑化し、シルクの膜としての連続性を保つ
        if self.num_rays >= 3:
            for k in range(2, self.num_segs):
                frac = k * inv_kmax
                smooth_k = 0.08 * frac
                prev_xs = [self.px[m][k] for m in range(self.num_rays)]
                prev_ys = [self.py[m][k] for m in range(self.num_rays)]
                for m in range(1, self.num_rays - 1):
                    avg_x = 0.5 * (prev_xs[m - 1] + prev_xs[m + 1])
                    avg_y = 0.5 * (prev_ys[m - 1] + prev_ys[m + 1])
                    self.px[m][k] += (avg_x - prev_xs[m]) * smooth_k
                    self.py[m][k] += (avg_y - prev_ys[m]) * smooth_k


class IridescentColorEngine:
    """
    振り返り（角速度・旋回）をトリガーに、頭から尾びれ先端へと
    時間差で伝播する構造色（イリデッセンス）変色エンジン。
    """

    def __init__(self, start_palette: int = 0) -> None:
        self.palette_idx = start_palette % len(BETTA_PALETTE)
        p = BETTA_PALETTE[self.palette_idx]

        # 頭部の現在色（HSV）
        self.cur_h_base = p[1]
        self.cur_h_tip = p[2]
        self.cur_sat = p[3]
        self.cur_val = p[4]

        # 遷移アニメーション状態
        self.from_h_base = p[1]
        self.from_h_tip = p[2]
        self.from_sat = p[3]
        self.from_val = p[4]
        self.trans_t = 1.0
        self.trans_duration = 0.80  # 頭部の色切り替え時間（秒）

        # 振り返り検知用状態
        self.turn_accum = 0.0
        self.last_turn_dir = 0
        self.cooldown = 0.0

        # 構造色のきらめき強度（体のカーブ最大時に上昇）
        self.shimmer_energy = 0.0

        # 時間差伝播用リングバッファ: (time, h_base, h_tip, sat, val, shimmer)
        self.wave_duration = 1.85  # 頭から尾びれ先端まで色が伝わる時間（秒）
        self.history: deque[tuple[float, float, float, float, float, float]] = deque(maxlen=300)
        self.history.append((0.0, self.cur_h_base, self.cur_h_tip, self.cur_sat, self.cur_val, 0.0))

        # フレームごとの高速ルックアップテーブル（65段階）
        self.lut_size = 64
        self.lut: list[tuple[float, float, float, float, float]] = [
            (self.cur_h_base, self.cur_h_tip, self.cur_sat, self.cur_val, 0.0)
        ] * (self.lut_size + 1)

    def trigger_shift(self) -> None:
        """次のベタカラーパレットへの滑らかな遷移を頭部から開始する。"""
        self.from_h_base = self.cur_h_base
        self.from_h_tip = self.cur_h_tip
        self.from_sat = self.cur_sat
        self.from_val = self.cur_val
        self.palette_idx = (self.palette_idx + 1) % len(BETTA_PALETTE)
        self.trans_t = 0.0
        self.cooldown = 3.5

    def update(self, dt: float, sim_time: float, omega: float, max_curvature: float) -> None:
        """角速度と体の最大カーブから変色トリガーときらめきを更新する。"""
        if self.cooldown > 0.0:
            self.cooldown = max(0.0, self.cooldown - dt)

        # 旋回方向の一貫性を保ちながら旋回角度を蓄積
        if abs(omega) > 0.25:
            sign = 1 if omega > 0.0 else -1
            if sign == self.last_turn_dir:
                self.turn_accum += abs(omega) * dt
            else:
                self.turn_accum = abs(omega) * dt
                self.last_turn_dir = sign
        else:
            self.turn_accum *= math.exp(-1.5 * dt)

        # 振り返りトリガー：まとまった方向転換または明確な旋回ピークで変色開始
        if self.cooldown <= 0.0 and (self.turn_accum > 1.25 or abs(omega) > 1.02):
            self.trigger_shift()
            self.turn_accum = 0.0

        # 頭部カラーの滑らかな補間
        target = BETTA_PALETTE[self.palette_idx]
        if self.trans_t < 1.0:
            self.trans_t = min(1.0, self.trans_t + dt / self.trans_duration)
            eased = self.trans_t * self.trans_t * (3.0 - 2.0 * self.trans_t)
            self.cur_h_base = lerp_hue(self.from_h_base, target[1], eased)
            self.cur_h_tip = lerp_hue(self.from_h_tip, target[2], eased)
            self.cur_sat = lerp(self.from_sat, target[3], eased)
            self.cur_val = lerp(self.from_val, target[4], eased)
        else:
            self.cur_h_base = target[1]
            self.cur_h_tip = target[2]
            self.cur_sat = target[3]
            self.cur_val = target[4]

        # 体のカーブ最大時に光が反射するように明度を上げる構造色きらめき
        bend_intensity = clamp((max_curvature - 0.045) * 4.8, 0.0, 1.0)
        omega_intensity = clamp((abs(omega) - 0.32) * 0.90, 0.0, 1.0)
        target_shimmer = max(bend_intensity, omega_intensity * 0.92)
        if target_shimmer > self.shimmer_energy:
            self.shimmer_energy = lerp(self.shimmer_energy, target_shimmer, min(1.0, dt * 8.0))
        else:
            self.shimmer_energy = lerp(self.shimmer_energy, target_shimmer, min(1.0, dt * 2.2))

        # 履歴へ記録
        self.history.append((
            sim_time,
            self.cur_h_base,
            self.cur_h_tip,
            self.cur_sat,
            self.cur_val,
            self.shimmer_energy,
        ))
        # 古い履歴を間引きつつ保持
        cutoff = sim_time - (self.wave_duration + 0.6)
        while len(self.history) > 2 and self.history[1][0] < cutoff:
            self.history.popleft()

        self._rebuild_lut(sim_time)

    def _sample_history(self, query_t: float) -> tuple[float, float, float, float, float]:
        hist = self.history
        if not hist or query_t <= hist[0][0]:
            h = hist[0]
            return (h[1], h[2], h[3], h[4], h[5])
        if query_t >= hist[-1][0]:
            h = hist[-1]
            return (h[1], h[2], h[3], h[4], h[5])

        # 二分探索で時刻を特定し線形補間
        lo = 0
        hi = len(hist) - 1
        while lo + 1 < hi:
            mid = (lo + hi) >> 1
            if hist[mid][0] <= query_t:
                lo = mid
            else:
                hi = mid

        a = hist[lo]
        b = hist[hi]
        span = b[0] - a[0]
        frac = (query_t - a[0]) / span if span > 1e-6 else 0.0
        return (
            lerp_hue(a[1], b[1], frac),
            lerp_hue(a[2], b[2], frac),
            lerp(a[3], b[3], frac),
            lerp(a[4], b[4], frac),
            lerp(a[5], b[5], frac),
        )

    def _rebuild_lut(self, sim_time: float) -> None:
        n = self.lut_size
        dur = self.wave_duration
        lut = self.lut
        for i in range(n + 1):
            s = i / n
            lut[i] = self._sample_history(sim_time - s * dur)

    def sample_rgb(
        self,
        s: float,
        tip_mix: float,
        shimmer_local: float,
        hue_shift: float = 0.0,
        val_scale: float = 1.0,
    ) -> tuple[float, float, float]:
        """
        伝播位置 s (0:頭 -> 1:尾びれ先端) に応じた24bit RGB(0..255)を返す。
        colorsys.hsv_to_rgb() による豊かなグラデーション＋構造色きらめき。
        """
        idx = int(clamp(s, 0.0, 1.0) * self.lut_size)
        h_base, h_tip, sat, val, wave_shimmer = self.lut[idx]

        # 胴体色 -> ヒレ先端色への優雅なグラデーション
        h = (lerp_hue(h_base, h_tip, clamp(tip_mix, 0.0, 1.0)) + hue_shift) % 1.0

        # 構造色のきらめき（明度を上げ、わずかにパール系の光沢へ寄せる）
        shine = clamp(max(wave_shimmer * 0.72, shimmer_local), 0.0, 1.0)
        s_final = clamp(sat * (1.0 - 0.30 * shine), 0.15, 1.0)
        v_final = clamp((val * val_scale) + 0.34 * shine, 0.0, 1.0)

        r, g, b = colorsys.hsv_to_rgb(h, s_final, v_final)
        return (r * 255.0, g * 255.0, b * 255.0)


class BettaSimulation:
    """
    ベタ（闘魚）の多関節スパイン物理・ヒレ流体シミュレーション・
    ステアリングAI・環境パーティクルを統括するクラス。
    """

    NUM_NODES = 14

    def __init__(self, world_w: float, world_h: float, seed: int | None = None) -> None:
        self.rng = random.Random(seed)
        self.world_w = world_w
        self.world_h = world_h
        self.sim_time = 0.0

        # 魚のサイズを画面寸法からレスポンシブ算出
        self.body_len = self._compute_body_length(world_w, world_h)
        self.seg_len = self.body_len / (self.NUM_NODES - 1)

        # 頭部の運動状態
        cx = world_w * 0.52
        cy = world_h * 0.50
        self.heading = -0.22
        self.omega = 0.0
        self.speed = self.body_len * 0.50
        self.swim_phase = 0.0

        # 有機的ステアリング＆定期的な振り返り（Uターン）演出
        self.wander_phase_a = self.rng.uniform(0.0, math.tau)
        self.wander_phase_b = self.rng.uniform(0.0, math.tau)
        self.flourish_timer = 3.2
        self.flourish_dir = 1.0
        self.flourish_remaining = 0.0

        # 多関節スパイン（ノード 0=頭 .. 13=尾柄）
        self.nx: list[float] = [cx - i * self.seg_len * math.cos(self.heading) for i in range(self.NUM_NODES)]
        self.ny: list[float] = [cy - i * self.seg_len * math.sin(self.heading) for i in range(self.NUM_NODES)]
        self.ntheta: list[float] = [self.heading] * self.NUM_NODES
        self.ncurv: list[float] = [0.0] * self.NUM_NODES
        self.max_curvature = 0.0

        # 変色（構造色イリデッセンス）エンジン
        self.colors = IridescentColorEngine(start_palette=0)

        # ベタ特有のヒレ群（物理追従リボンメッシュ）
        # 0,1: 胸びれ（左右の繊細に羽ばたく透け翼）
        self.fin_pec_l = FinRibbonMesh(
            fin_id=0, num_rays=8, num_segs=5,
            ray_density=0.56, wave_freq=4.2, wave_speed=5.8, wave_amp=0.38,
            stiffness=10.0, ray_count_visual=5.0, translucency=0.76, tip_glow=0.30,
        )
        self.fin_pec_r = FinRibbonMesh(
            fin_id=1, num_rays=8, num_segs=5,
            ray_density=0.56, wave_freq=4.2, wave_speed=5.8, wave_amp=0.38,
            stiffness=10.0, ray_count_visual=5.0, translucency=0.76, tip_glow=0.30,
        )
        # 2: 腹びれ・尻びれ（広く優雅な下部シルクカーテン）
        self.fin_anal = FinRibbonMesh(
            fin_id=2, num_rays=15, num_segs=6,
            ray_density=0.64, wave_freq=5.2, wave_speed=4.6, wave_amp=0.56,
            stiffness=5.4, ray_count_visual=8.5, translucency=0.86, tip_glow=0.38,
        )
        # 3: 尾びれ（大きく広がるハーフムーン／ベールテール）
        self.fin_caudal = FinRibbonMesh(
            fin_id=3, num_rays=22, num_segs=7,
            ray_density=0.70, wave_freq=5.8, wave_speed=4.9, wave_amp=0.68,
            stiffness=4.1, ray_count_visual=11.0, translucency=0.90, tip_glow=0.45,
        )
        # 4: 背びれ（優雅にたなびく上部セイルベール）
        self.fin_dorsal = FinRibbonMesh(
            fin_id=4, num_rays=15, num_segs=6,
            ray_density=0.62, wave_freq=5.6, wave_speed=5.0, wave_amp=0.58,
            stiffness=5.2, ray_count_visual=8.0, translucency=0.84, tip_glow=0.38,
        )

        # 環境演出（泡・水流の微粒子）
        self.bubbles: list[Bubble] = []
        self.motes: list[WaterMote] = []
        self.bubble_spawn_acc = 0.0
        self._init_motes()

        # ヒレの初期配置を即座に計算
        self._update_fins(0.016)

    @staticmethod
    def _compute_body_length(world_w: float, world_h: float) -> float:
        ref = min(world_w * 0.66, world_h * 0.96)
        return clamp(ref * 0.45, 6.0, 22.0)

    def _init_motes(self) -> None:
        count = int(clamp((self.world_w * self.world_h) / 110.0, 14, 34))
        self.motes = [
            WaterMote(
                x=self.rng.uniform(0.0, self.world_w),
                y=self.rng.uniform(0.0, self.world_h),
                vx=self.rng.uniform(-0.35, 0.35),
                vy=self.rng.uniform(-0.22, 0.18),
                phase=self.rng.uniform(0.0, math.tau),
                brightness=self.rng.uniform(0.35, 0.85),
            )
            for _ in range(count)
        ]

    def resize(self, new_w: float, new_h: float) -> None:
        """ターミナルリサイズ時に魚とパーティクルを破綻なく再スケーリングする。"""
        if abs(new_w - self.world_w) < 0.1 and abs(new_h - self.world_h) < 0.1:
            return
        sx = new_w / max(1.0, self.world_w)
        sy = new_h / max(1.0, self.world_h)
        self.world_w = new_w
        self.world_h = new_h
        self.body_len = self._compute_body_length(new_w, new_h)
        self.seg_len = self.body_len / (self.NUM_NODES - 1)

        # スパインを新領域へ比例移動＆再制約
        self.nx[0] = clamp(self.nx[0] * sx, new_w * 0.15, new_w * 0.85)
        self.ny[0] = clamp(self.ny[0] * sy, new_h * 0.15, new_h * 0.85)
        for i in range(1, self.NUM_NODES):
            self.nx[i] *= sx
            self.ny[i] *= sy
        self._enforce_spine_constraints(0.0)

        for fin in (self.fin_pec_l, self.fin_pec_r, self.fin_anal, self.fin_caudal, self.fin_dorsal):
            fin.initialized = False
        self._update_fins(0.016)
        self._init_motes()
        self.bubbles.clear()

    def _sample_spine(self, t: float) -> tuple[float, float, float, float]:
        """t ∈ [0, 1] の位置・進行方向角・局所カーブを補間取得する。"""
        f = clamp(t, 0.0, 1.0) * (self.NUM_NODES - 1)
        i0 = int(f)
        i1 = min(self.NUM_NODES - 1, i0 + 1)
        u = f - i0
        x = lerp(self.nx[i0], self.nx[i1], u)
        y = lerp(self.ny[i0], self.ny[i1], u)
        ang = self.ntheta[i0] + wrap_angle(self.ntheta[i1] - self.ntheta[i0]) * u
        curv = lerp(self.ncurv[i0], self.ncurv[i1], u)
        return (x, y, ang, curv)

    def _update_steering(self, dt: float) -> None:
        """
        滑らかな曲線軌道（複合サイン波ワンドリング＋画面端での優雅な旋回＋
        定期的な振り返りUターン）で頭の進行方向と速度を更新する。
        """
        t = self.sim_time
        hx, hy = self.nx[0], self.ny[0]

        # 1. 多重サイン波による有機的なゆらぎ（パーリンノイズ風の自然な軌道）
        wander = (
            0.44 * math.sin(t * 0.48 + self.wander_phase_a)
            + 0.28 * math.sin(t * 1.08 + self.wander_phase_b)
            + 0.18 * math.cos(t * 0.26 - self.wander_phase_a * 0.7)
        )

        # 2. 画面中央での優雅な振り返り（Uターン）の周期的誘発
        self.flourish_timer -= dt
        flourish_torque = 0.0
        if self.flourish_remaining > 0.0:
            self.flourish_remaining -= dt
            flourish_torque = self.flourish_dir * 1.18
        elif self.flourish_timer <= 0.0:
            in_center = (
                self.world_w * 0.25 < hx < self.world_w * 0.75
                and self.world_h * 0.26 < hy < self.world_h * 0.74
            )
            if in_center:
                self.flourish_remaining = self.rng.uniform(1.85, 2.55)
                self.flourish_dir = -self.flourish_dir if self.rng.random() < 0.78 else self.flourish_dir
                self.flourish_timer = self.rng.uniform(6.0, 9.2)
            else:
                self.flourish_timer = 1.4

        # 3. 画面端でのソフトな旋回ステアリング（跳ね返らず長い尾びれも含め画面内で優雅に振り返る）
        margin_x = clamp(self.body_len * 0.96, self.world_w * 0.19, self.world_w * 0.36)
        margin_y = clamp(self.body_len * 0.96, self.world_h * 0.22, self.world_h * 0.38)

        avoid_x = 0.0
        avoid_y = 0.0
        if hx < margin_x:
            avoid_x = ((margin_x - hx) / margin_x) ** 1.50
        elif hx > self.world_w - margin_x:
            avoid_x = -((hx - (self.world_w - margin_x)) / margin_x) ** 1.50

        if hy < margin_y:
            avoid_y = ((margin_y - hy) / margin_y) ** 1.50
        elif hy > self.world_h - margin_y:
            avoid_y = -((hy - (self.world_h - margin_y)) / margin_y) ** 1.50

        wall_torque = 0.0
        wall_strength = math.hypot(avoid_x, avoid_y)
        if wall_strength > 1e-4:
            center_ang = math.atan2(self.world_h * 0.5 - hy, self.world_w * 0.5 - hx)
            avoid_ang = math.atan2(avoid_y, avoid_x)
            desired_ang = avoid_ang + wrap_angle(center_ang - avoid_ang) * 0.40
            diff = wrap_angle(desired_ang - self.heading)
            if abs(diff) > 2.55:
                pref = 1.0 if self.omega >= 0.0 else -1.0
                diff = pref * abs(diff)
            wall_torque = clamp(diff * 1.72, -1.90, 1.90) * min(1.45, wall_strength * 1.42)
            if wall_strength > 0.32:
                self.flourish_remaining = 0.0

        # 目標角速度を滑らかに統合（丸まりすぎず美しい弧を描く上限）
        target_omega = clamp(wander * 0.62 + flourish_torque + wall_torque, -1.48, 1.48)
        self.omega = lerp(self.omega, target_omega, min(1.0, dt * 3.2))
        self.heading = wrap_angle(self.heading + self.omega * dt)

        # 優雅な速度変調（旋回の頂点でわずかに減速してヒレを広げ、直線で滑らかに推進）
        turn_slowdown = 1.0 - 0.18 * clamp(abs(self.omega) / 1.4, 0.0, 1.0)
        glide_pulse = 1.0 + 0.13 * math.sin(self.swim_phase)
        target_speed = self.body_len * 0.44 * turn_slowdown * glide_pulse
        self.speed = lerp(self.speed, target_speed, min(1.0, dt * 2.8))

        self.swim_phase += dt * (2.6 + 1.4 * clamp(self.speed / max(1.0, self.body_len * 0.45), 0.5, 1.5))

        head_sway = 0.055 * math.sin(self.swim_phase)
        move_ang = self.heading + head_sway
        self.nx[0] += math.cos(move_ang) * self.speed * dt
        self.ny[0] += math.sin(move_ang) * self.speed * dt

        self.nx[0] = clamp(self.nx[0], 1.8, self.world_w - 1.8)
        self.ny[0] = clamp(self.ny[0], 1.8, self.world_h - 1.8)
        self.ntheta[0] = self.heading

    def _enforce_spine_constraints(self, dt: float) -> None:
        """
        後続ノードが距離と関節角度制約を保ちながら時間差で追従する。
        これによりUターン時に自然なC字・S字のしなりが生まれる。
        """
        seg_len = self.seg_len
        n = self.NUM_NODES
        swim_wave_amp = 0.062 * clamp(self.speed / max(1.0, self.body_len * 0.42), 0.35, 1.4)

        max_curv = 0.0
        for i in range(1, n):
            px, py = self.nx[i - 1], self.ny[i - 1]
            cx, cy = self.nx[i], self.ny[i]

            frac = i / (n - 1)
            if dt > 0.0:
                lat_ang = self.ntheta[i - 1] + math.pi * 0.5
                wave_push = math.sin(self.swim_phase - i * 0.50) * swim_wave_amp * (frac ** 1.35) * seg_len * (dt * 28.0)
                cx += math.cos(lat_ang) * wave_push
                cy += math.sin(lat_ang) * wave_push

            back_ang = math.atan2(cy - py, cx - px)
            parent_back = self.ntheta[i - 1] + math.pi
            rel_bend = wrap_angle(back_ang - parent_back)

            # 頭〜胸は端正に保ち、尾に向けてしなやかにしなる（丸まりすぎない美しいC/S字）
            max_bend = 0.095 + 0.145 * (frac ** 0.90)
            clamped_bend = clamp(rel_bend, -max_bend, max_bend)
            final_back = parent_back + clamped_bend

            self.nx[i] = px + math.cos(final_back) * seg_len
            self.ny[i] = py + math.sin(final_back) * seg_len
            self.ntheta[i] = wrap_angle(final_back + math.pi)
            self.ncurv[i] = clamped_bend

            if abs(clamped_bend) > max_curv:
                max_curv = abs(clamped_bend)

        self.ncurv[0] = self.ncurv[1] * 0.5
        self.max_curvature = max_curv

    def _update_fins(self, dt: float) -> None:
        """背びれ・腹びれ・尾びれ・胸びれのアンカー姿勢を計算し流体シミュレーションを更新。"""
        L = self.body_len
        t = self.sim_time
        # 旋回時はヒレをふわっと大きく広げる（ベタのフレアリング表現）
        flare = 1.0 + 0.18 * clamp(self.max_curvature * 4.5, 0.0, 1.0)
        flow_boost = 0.88 + 0.45 * clamp(self.speed / max(1.0, L * 0.44), 0.5, 1.4)

        # --- 1. 尾びれ（大きく優雅に広がるハーフムーン／ベールテール） ---
        tail_x, tail_y, tail_ang, tail_curv = self._sample_spine(0.99)
        tail_back = tail_ang + math.pi
        ped_r = body_half_width(0.97, L) * 0.70
        fan_half = 1.24 * flare  # 約±71°〜±84°の端正なハーフムーン扇形
        caudal_anchors = []
        m_c = self.fin_caudal.num_rays
        for m in range(m_c):
            u = m / (m_c - 1)
            centered = (u - 0.5) * 2.0  # [-1, +1]
            phi = centered * fan_half
            ray_ang = tail_back + phi + tail_curv * 0.42
            anc_ang = tail_back + phi * 0.48
            ax = tail_x + math.cos(anc_ang) * ped_r * 0.50
            ay = tail_y + math.sin(anc_ang) * ped_r * 0.50
            # ベールテール＋ハーフムーン特有の優雅な波打ちロング輪郭
            scallop = 1.0 + 0.038 * math.sin(u * math.pi * 5.0)
            ray_len = L * (1.16 - 0.22 * (abs(centered) ** 1.65)) * scallop * (0.95 + 0.08 * flare)
            caudal_anchors.append((ax, ay, ray_ang, ray_len, 0.55))
        self.fin_caudal.update(caudal_anchors, dt, t, flow_boost=flow_boost)

        # --- 2. 背びれ（尾びれとの間に優雅な切れ込みを持つ上部セイルベール） ---
        dorsal_anchors = []
        m_d = self.fin_dorsal.num_rays
        for m in range(m_d):
            u = m / (m_d - 1)
            spine_t = lerp(0.24, 0.86, u)
            sx, sy, sang, scurv = self._sample_spine(spine_t)
            hw = body_half_width(spine_t, L)
            side = 1.0
            normal_ang = sang + side * (math.pi * 0.5)
            ax = sx + math.cos(normal_ang) * (hw * 0.35)
            ay = sy + math.sin(normal_ang) * (hw * 0.35)
            # 外側へ大きく張り出しつつ後方へ優美に流れるセイル角
            sweep = lerp(1.74, 2.38, u ** 0.85)
            ray_ang = sang + side * sweep - scurv * 0.55
            arch = math.sin((0.10 + 0.84 * u) * math.pi) ** 0.65
            ray_len = L * (0.14 + 0.44 * arch) * flare
            base_s = spine_t * 0.55
            dorsal_anchors.append((ax, ay, ray_ang, ray_len, base_s))
        self.fin_dorsal.update(dorsal_anchors, dt, t + 0.7, flow_boost=flow_boost)

        # --- 3. 腹びれ・尻びれ（大きく豊かな下部シルクカーテン） ---
        anal_anchors = []
        m_a = self.fin_anal.num_rays
        for m in range(m_a):
            u = m / (m_a - 1)
            spine_t = lerp(0.28, 0.88, u)
            sx, sy, sang, scurv = self._sample_spine(spine_t)
            hw = body_half_width(spine_t, L)
            side = -1.0
            normal_ang = sang + side * (math.pi * 0.5)
            ax = sx + math.cos(normal_ang) * (hw * 0.35)
            ay = sy + math.sin(normal_ang) * (hw * 0.35)
            sweep = lerp(1.70, 2.34, u ** 0.82)
            ray_ang = sang + side * sweep - scurv * 0.55
            arch = math.sin((0.12 + 0.82 * u) * math.pi) ** 0.60
            ray_len = L * (0.18 + 0.48 * arch) * flare
            base_s = spine_t * 0.55
            anal_anchors.append((ax, ay, ray_ang, ray_len, base_s))
        self.fin_anal.update(anal_anchors, dt, t + 2.1, flow_boost=flow_boost)

        # --- 4. 左右の胸びれ（繊細に羽ばたく透け翼） ---
        px, py, pang, _ = self._sample_spine(0.23)
        phw = body_half_width(0.23, L)
        paddle_l = 0.30 * math.sin(self.swim_phase * 0.85) + clamp(-self.omega * 0.16, -0.28, 0.28)
        paddle_r = 0.30 * math.sin(self.swim_phase * 0.85 + 0.35) + clamp(self.omega * 0.16, -0.28, 0.28)

        for fin, side, paddle in ((self.fin_pec_l, 1.0, paddle_l), (self.fin_pec_r, -1.0, paddle_r)):
            anchors = []
            m_p = fin.num_rays
            n_ang = pang + side * (math.pi * 0.5)
            base_x = px + math.cos(n_ang) * (phw * 0.68)
            base_y = py + math.sin(n_ang) * (phw * 0.68)
            center_ang = pang + side * (1.76 + paddle)
            for m in range(m_p):
                u = m / (m_p - 1)
                c = (u - 0.5) * 2.0
                ray_ang = center_ang + c * 0.50
                ray_len = L * (0.43 - 0.12 * (c * c))
                anchors.append((base_x, base_y, ray_ang, ray_len, 0.15))
            fin.update(anchors, dt, t + (0.0 if side > 0 else 1.2), flow_boost=0.95)

    def _update_environment(self, dt: float) -> None:
        """ごくわずかな泡（., o, °）と水流の微粒子をミニマルに更新する。"""
        t = self.sim_time

        # 口元＆尾の軌跡から控えめに泡を発生
        spawn_rate = 1.6 + 1.8 * clamp(abs(self.omega), 0.0, 1.5)
        self.bubble_spawn_acc += dt * spawn_rate
        while self.bubble_spawn_acc >= 1.0:
            self.bubble_spawn_acc -= 1.0
            if len(self.bubbles) < 22:
                if self.rng.random() < 0.58:
                    # 口元（頭部の少し前）から発生
                    bx = self.nx[0] + math.cos(self.heading) * 0.45 + self.rng.uniform(-0.35, 0.35)
                    by = self.ny[0] + math.sin(self.heading) * 0.45 + self.rng.uniform(-0.25, 0.25)
                    kind = 2 if self.rng.random() < 0.38 else 1
                else:
                    # 尾びれ・泳いだ軌跡から微細な泡が発生
                    node_i = self.rng.randint(self.NUM_NODES - 5, self.NUM_NODES - 1)
                    bx = self.nx[node_i] + self.rng.uniform(-0.9, 0.9)
                    by = self.ny[node_i] + self.rng.uniform(-0.8, 0.8)
                    kind = 0 if self.rng.random() < 0.65 else 1

                self.bubbles.append(
                    Bubble(
                        x=bx,
                        y=by,
                        vx=self.rng.uniform(-0.35, 0.35),
                        vy=-self.rng.uniform(1.15, 2.35),  # ゆっくり上方へ浮かぶ
                        age=0.0,
                        max_age=self.rng.uniform(2.8, 5.6),
                        phase=self.rng.uniform(0.0, math.tau),
                        hue=self.colors.cur_h_tip,
                        kind=kind,
                    )
                )

        # 泡の物理更新
        alive_bubbles: list[Bubble] = []
        for b in self.bubbles:
            b.age += dt
            if b.age >= b.max_age or b.y < -1.0:
                continue
            wobble = math.sin(t * 3.2 + b.phase) * 0.55
            b.x += (b.vx + wobble) * dt
            b.y += b.vy * dt
            b.vx *= math.exp(-1.2 * dt)
            alive_bubbles.append(b)
        self.bubbles = alive_bubbles

        # 水流の微粒子（魚が近くを泳ぐとわずかに水流で揺らぐ）
        hx, hy = self.nx[0], self.ny[0]
        tx, ty = self.nx[-1], self.ny[-1]
        h_vx = math.cos(self.heading) * self.speed
        h_vy = math.sin(self.heading) * self.speed
        influence_r2 = (self.body_len * 0.65) ** 2

        for m in self.motes:
            # 頭と尾の通過による微弱な水流渦
            for fx, fy, mult in ((hx, hy, 0.14), (tx, ty, -0.18)):
                dx = m.x - fx
                dy = m.y - fy
                d2 = dx * dx + dy * dy
                if 0.25 < d2 < influence_r2:
                    falloff = (1.0 - d2 / influence_r2) * dt * mult
                    m.vx += h_vx * falloff + (dx / math.sqrt(d2)) * falloff * 1.4
                    m.vy += h_vy * falloff + (dy / math.sqrt(d2)) * falloff * 1.4

            # 自然減衰＋ごく緩やかな環境水流
            m.vx = lerp(m.vx, 0.18 * math.sin(t * 0.4 + m.phase), dt * 0.8)
            m.vy = lerp(m.vy, -0.14 + 0.10 * math.cos(t * 0.35 + m.phase), dt * 0.8)
            m.x = (m.x + m.vx * dt) % self.world_w
            m.y = (m.y + m.vy * dt) % self.world_h

    def step(self, dt: float) -> None:
        dt = min(dt, 0.05)  # フレーム落ち時の物理発散防止
        self.sim_time += dt
        self._update_steering(dt)
        self._enforce_spine_constraints(dt)
        self.colors.update(dt, self.sim_time, self.omega, self.max_curvature)
        self._update_fins(dt)
        self._update_environment(dt)


class AsciiRenderer:
    """
    2D浮動小数点濃度・RGBバッファに対して魚体・ヒレ・粒子をシェーダー風にラスタライズし、
    24bit True Color ANSIエスケープシーケンス（ダブルバッファ＋RLE最適化）で出力するレンダラ。
    """

    def __init__(self, cols: int, rows: int, bg_rgb: tuple[int, int, int], ascii_only: bool = False) -> None:
        self.cols = cols
        self.rows = rows
        self.bg_rgb = bg_rgb
        self.ascii_only = ascii_only
        self._alloc_buffers(cols, rows)

    def _alloc_buffers(self, cols: int, rows: int) -> None:
        self.cols = cols
        self.rows = rows
        self.size = cols * rows
        self.density = [0.0] * self.size
        self.cr = [0.0] * self.size
        self.cg = [0.0] * self.size
        self.cb = [0.0] * self.size
        # 同一ヒレの隣接四角形エッジ二重加算を防ぎつつ、重なり・折り畳みを透過加算するためのタグ
        self.fin_tag = [-1] * self.size
        # 泡や目などの特殊文字上書き用（0=通常密度マップ、>0=ASCII文字コード）
        self.ch_override = [0] * self.size

    def resize(self, cols: int, rows: int) -> None:
        if cols != self.cols or rows != self.rows:
            self._alloc_buffers(cols, rows)

    def _clear(self) -> None:
        n = self.size
        self.density = [0.0] * n
        self.cr = [0.0] * n
        self.cg = [0.0] * n
        self.cb = [0.0] * n
        self.fin_tag = [-1] * n
        self.ch_override = [0] * n

    def _rasterize_fin_triangle(
        self,
        x0: float, y0: float, u0: float, v0: float, s0: float,
        x1: float, y1: float, u1: float, v1: float, s1: float,
        x2: float, y2: float, u2: float, v2: float, s2: float,
        fin: FinRibbonMesh,
        tag_id: int,
        strip_i: int,
        seg_j: int,
        sim_time: float,
        colors: IridescentColorEngine,
        over_body_soft: bool,
    ) -> None:
        """
        ヒレの1三角形をスクリーンセル座標で厳密ラスタライズし、
        (u, v) に基づくヒレの条・透け感・フリル縁・重なり透過加算を適用する。
        """
        cols = self.cols
        rows = self.rows
        min_x = int(min(x0, x1, x2))
        max_x = int(max(x0, x1, x2))
        min_y = int(min(y0, y1, y2))
        max_y = int(max(y0, y1, y2))

        if max_x < 0 or min_x >= cols or max_y < 0 or min_y >= rows:
            return
        if min_x < 0:
            min_x = 0
        if max_x >= cols:
            max_x = cols - 1
        if min_y < 0:
            min_y = 0
        if max_y >= rows:
            max_y = rows - 1

        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-5:
            return
        inv_denom = 1.0 / denom

        dw0_dx = (y1 - y2) * inv_denom
        dw0_dy = (x2 - x1) * inv_denom
        dw1_dx = (y2 - y0) * inv_denom
        dw1_dy = (x0 - x2) * inv_denom

        px_start = min_x + 0.5
        py_start = min_y + 0.5
        w0_row = ((y1 - y2) * (px_start - x2) + (x2 - x1) * (py_start - y2)) * inv_denom
        w1_row = ((y2 - y0) * (px_start - x2) + (x0 - x2) * (py_start - y2)) * inv_denom

        density = self.density
        cr = self.cr
        cg = self.cg
        cb = self.cb
        fin_tag = self.fin_tag

        fin_id = fin.fin_id
        ray_freq = fin.ray_count_visual * math.tau
        base_dens = fin.ray_density
        translucency = fin.translucency
        tip_glow = fin.tip_glow
        ch_override = self.ch_override
        t_phase = sim_time * 3.4 + fin_id * 1.3
        lut = colors.lut
        lut_size = colors.lut_size
        hsv_to_rgb = colorsys.hsv_to_rgb

        for y in range(min_y, max_y + 1):
            w0 = w0_row
            w1 = w1_row
            row_off = y * cols
            for x in range(min_x, max_x + 1):
                w2 = 1.0 - w0 - w1
                if w0 >= -0.002 and w1 >= -0.002 and w2 >= -0.002:
                    u = w0 * u0 + w1 * u1 + w2 * u2
                    v = w0 * v0 + w1 * v1 + w2 * v2
                    if u < 0.0:
                        u = 0.0
                    elif u > 1.0:
                        u = 1.0
                    if v < 0.0:
                        v = 0.0

                    # 外縁の繊細なフリル（スカラップ）カット＆淡いフェード
                    edge_lim = 0.95 + 0.044 * math.sin(u * 16.0 + t_phase * 0.45)
                    if v < edge_lim:
                        # 付け根から先端への透けグラデーション
                        if v > edge_lim - 0.30:
                            edge_fade = (edge_lim - v) / 0.30
                            edge_fade = edge_fade * edge_fade * (3.0 - 2.0 * edge_fade)
                        else:
                            edge_fade = 1.0

                        # 放射状のくっきりしたヒレの条（veins）と繊細な透け膜のコントラスト
                        ray_c = 0.5 + 0.5 * math.cos(u * ray_freq)
                        ray_rib = (ray_c * ray_c) * (0.45 + 0.55 * ray_c)

                        # 水中の優雅な波打ち（シルクドレープの陰影）
                        pleat = 0.5 + 0.5 * math.sin(u * 10.5 + v * 4.8 - t_phase)

                        # ヒレ部位の密度（膜は淡く '.' ':' '~'、条と付け根は '=' '+' '*'）
                        radial_body = 1.0 - 0.55 * (v ** 0.88)
                        alpha = base_dens * edge_fade * (0.28 * radial_body + 0.48 * ray_rib + 0.24 * pleat * radial_body)

                        # ハーフムーン特有の繊細な外縁バタフライ発光リム
                        rim_band = 0.0
                        if 0.66 < v < edge_lim:
                            rim_u = (v - 0.66) / max(0.05, edge_lim - 0.66)
                            rim_band = math.sin(rim_u * math.pi) * tip_glow
                            alpha += rim_band * 0.18 * edge_fade

                        if alpha > 0.042:
                            idx = row_off + x
                            prev_tag = fin_tag[idx]

                            # 同一ヒレの隣接四角形なら境界二重加算を避ける
                            same_local = False
                            if prev_tag >= 0:
                                p_fin = prev_tag // 10000
                                if p_fin == fin_id:
                                    rem = prev_tag - p_fin * 10000
                                    p_i = rem // 100
                                    p_j = rem - p_i * 100
                                    if abs(p_i - strip_i) <= 1 and abs(p_j - seg_j) <= 1:
                                        same_local = True

                            if not same_local or alpha > density[idx]:
                                s = w0 * s0 + w1 * s1 + w2 * s2
                                l_idx = int(clamp(s, 0.0, 1.0) * lut_size)
                                h_base, h_tip, sat, val, wave_shim = lut[l_idx]

                                # 根本色 -> 先端色のグラデーション＋条とドレープの構造色シフト
                                tip_mix = clamp(v * 0.94 + rim_band * 0.45, 0.0, 1.0)
                                diff_h = (h_tip - h_base + 0.5) % 1.0 - 0.5
                                h = (h_base + diff_h * tip_mix + (pleat - 0.5) * 0.045 + ray_rib * 0.025) % 1.0

                                shine = clamp(wave_shim * (0.50 + 0.50 * pleat) + rim_band * 0.55 + ray_rib * 0.16, 0.0, 1.0)
                                s_col = clamp(sat * (1.0 - 0.34 * shine), 0.14, 1.0)
                                v_col = clamp(
                                    val * (0.58 + 0.28 * edge_fade + 0.26 * ray_rib + 0.16 * pleat) + 0.28 * shine,
                                    0.22,
                                    1.0,
                                )
                                r, g, b = hsv_to_rgb(h, s_col, v_col)
                                r *= 255.0
                                g *= 255.0
                                b *= 255.0

                                old_d = density[idx]
                                if old_d <= 0.0 or prev_tag == -1 or same_local:
                                    density[idx] = alpha
                                    cr[idx] = r
                                    cg[idx] = g
                                    cb[idx] = b
                                    fin_tag[idx] = tag_id
                                    ch_override[idx] = 0
                                elif over_body_soft and prev_tag == -2:
                                    # 背びれが胴体の上をふわっと横切る時は、胴体や目を消さずシルク光沢を透過重ね
                                    veil_mix = clamp(alpha * 0.42, 0.0, 0.45)
                                    cr[idx] = cr[idx] * (1.0 - veil_mix) + r * veil_mix
                                    cg[idx] = cg[idx] * (1.0 - veil_mix) + g * veil_mix
                                    cb[idx] = cb[idx] * (1.0 - veil_mix) + b * veil_mix
                                    density[idx] = min(1.0, old_d + alpha * 0.10)
                                else:
                                    # ヒレ同士の重なり・折り畳み：透過加算で濃淡と輝きが増す！
                                    added = alpha * translucency
                                    new_d = min(0.92, old_d + added * (1.0 - old_d * 0.48))
                                    w_new = added / max(1e-4, old_d + added)
                                    w_old = 1.0 - w_new
                                    density[idx] = new_d
                                    cr[idx] = min(255.0, cr[idx] * w_old + r * w_new + r * 0.12 * added)
                                    cg[idx] = min(255.0, cg[idx] * w_old + g * w_new + g * 0.12 * added)
                                    cb[idx] = min(255.0, cb[idx] * w_old + b * w_new + b * 0.12 * added)
                                    fin_tag[idx] = tag_id
                                    ch_override[idx] = 0

                w0 += dw0_dx
                w1 += dw1_dx
            w0_row += dw0_dy
            w1_row += dw1_dy

    def _draw_fin(
        self,
        fin: FinRibbonMesh,
        sim_time: float,
        colors: IridescentColorEngine,
        over_body_soft: bool = False,
    ) -> None:
        """フィラメント格子（M × K）を四角形→2三角形へ分割してラスタライズする。"""
        m_cnt = fin.num_rays
        k_cnt = fin.num_segs
        inv_m = 1.0 / max(1, m_cnt - 1)
        inv_k = 1.0 / max(1, k_cnt - 1)
        px = fin.px
        py = fin.py
        ps = fin.ps
        fin_base_tag = fin.fin_id * 10000

        for m in range(m_cnt - 1):
            u0 = m * inv_m
            u1 = (m + 1) * inv_m
            rx0 = px[m]
            ry0 = py[m]
            rs0 = ps[m]
            rx1 = px[m + 1]
            ry1 = py[m + 1]
            rs1 = ps[m + 1]

            for k in range(k_cnt - 1):
                v0 = k * inv_k
                v1 = (k + 1) * inv_k
                # ワールド座標 -> スクリーンセル座標（横2:縦1のアスペクト補正）
                ax = rx0[k] * 2.0
                ay = ry0[k]
                bx = rx1[k] * 2.0
                by = ry1[k]
                cx = rx1[k + 1] * 2.0
                cy = ry1[k + 1]
                dx = rx0[k + 1] * 2.0
                dy = ry0[k + 1]

                sa = rs0[k]
                sb = rs1[k]
                sc = rs1[k + 1]
                sd = rs0[k + 1]

                tag = fin_base_tag + m * 100 + k
                self._rasterize_fin_triangle(
                    ax, ay, u0, v0, sa,
                    bx, by, u1, v0, sb,
                    cx, cy, u1, v1, sc,
                    fin, tag, m, k, sim_time, colors, over_body_soft,
                )
                self._rasterize_fin_triangle(
                    ax, ay, u0, v0, sa,
                    cx, cy, u1, v1, sc,
                    dx, dy, u0, v1, sd,
                    fin, tag, m, k, sim_time, colors, over_body_soft,
                )

    def _draw_body(self, sim: BettaSimulation) -> None:
        """
        多関節スパインから滑らかな胴体・頭部を3Dライティング風シェーダーで描画する。
        高密度文字（@, #, %）と鱗の微細な輝き、目（両側）を表現する。
        """
        cols = self.cols
        rows = self.rows
        L = sim.body_len
        n_sub = 28  # スパインを細かく補間して急カーブでも滑らかな輪郭を維持

        # 補間スパイン列を作成
        pts_x: list[float] = []
        pts_y: list[float] = []
        pts_t: list[float] = []
        pts_r: list[float] = []
        pts_c: list[float] = []
        for i in range(n_sub):
            t = i / (n_sub - 1)
            x, y, _, curv = sim._sample_spine(t)
            pts_x.append(x)
            pts_y.append(y)
            pts_t.append(t)
            pts_r.append(body_half_width(t, L))
            pts_c.append(abs(curv))

        # 胴体カバーセルごとに最小正規化距離 d を収集（セグメント継ぎ目のアーティファクト防止）
        covered: dict[int, tuple[float, float, float, float]] = {}

        for i in range(n_sub - 1):
            ax, ay = pts_x[i], pts_y[i]
            bx, by = pts_x[i + 1], pts_y[i + 1]
            ra, rb = pts_r[i], pts_r[i + 1]
            ta, tb = pts_t[i], pts_t[i + 1]
            ca, cb_c = pts_c[i], pts_c[i + 1]

            pad = max(ra, rb) + 0.65
            min_x = max(0, int((min(ax, bx) - pad) * 2.0))
            max_x = min(cols - 1, int((max(ax, bx) + pad) * 2.0))
            min_y = max(0, int(min(ay, by) - pad))
            max_y = min(rows - 1, int(max(ay, by) + pad))

            abx = bx - ax
            aby = by - ay
            ab_len2 = abx * abx + aby * aby
            inv_ab2 = 1.0 / ab_len2 if ab_len2 > 1e-8 else 0.0

            for y in range(min_y, max_y + 1):
                wy = y + 0.5
                row_off = y * cols
                for x in range(min_x, max_x + 1):
                    wx = (x + 0.5) * 0.5
                    apx = wx - ax
                    apy = wy - ay
                    u = clamp((apx * abx + apy * aby) * inv_ab2, 0.0, 1.0)
                    px = ax + abx * u
                    py = ay + aby * u
                    rad = ra + (rb - ra) * u
                    if rad < 0.18:
                        rad = 0.18
                    dx = wx - px
                    dy = wy - py
                    dist = math.hypot(dx, dy)
                    d_norm = dist / rad
                    if d_norm < 1.18:
                        idx = row_off + x
                        prev = covered.get(idx)
                        if prev is None or d_norm < prev[0]:
                            t_body = ta + (tb - ta) * u
                            c_body = ca + (cb_c - ca) * u
                            # 外積符号で左右どちらの側面かを保持（立体ライティング用）
                            side_sign = 1.0 if (abx * dy - aby * dx) >= 0.0 else -1.0
                            covered[idx] = (d_norm, t_body, c_body, side_sign)

        density = self.density
        cr = self.cr
        cg = self.cg
        cb = self.cb
        fin_tag = self.fin_tag
        colors = sim.colors
        t_now = sim.sim_time

        for idx, (d_norm, t_body, c_body, side_sign) in covered.items():
            # 滑らかなアンチエイリアス輪郭
            if d_norm >= 1.0:
                edge_cov = clamp((1.18 - d_norm) / 0.18, 0.0, 1.0)
                z = 0.12 * edge_cov
            else:
                edge_cov = 1.0
                z = math.sqrt(max(0.0, 1.0 - d_norm * d_norm))

            # 頭部〜背筋は最高密度（@, #, %）、体側へ向かい滑らかに丸み
            head_mass = 0.10 if t_body < 0.35 else 0.0
            scale_shimmer = 0.045 * math.sin(t_body * 44.0 - t_now * 1.2) * math.cos(d_norm * 7.5)
            body_d = clamp((0.52 + 0.46 * z + head_mass + scale_shimmer) * edge_cov, 0.0, 1.0)

            # 伝播位置 s (頭=0.0 -> 尾柄=0.56)
            s_prop = t_body * 0.56
            # 曲がりの大きい外側面ほど構造色が強くきらめく
            local_shimmer = clamp(c_body * 3.1 * (0.45 + 0.55 * z), 0.0, 1.0)
            # 背筋のメタリック光沢＋体側のわずかな構造色色相シフト
            hue_shift = side_sign * d_norm * 0.032 + (z - 0.5) * 0.025
            val_scale = 0.68 + 0.36 * z + scale_shimmer * 1.4

            r, g, b = colors.sample_rgb(
                s=s_prop,
                tip_mix=t_body * 0.28 + d_norm * 0.18,
                shimmer_local=local_shimmer,
                hue_shift=hue_shift,
                val_scale=val_scale,
            )

            if edge_cov >= 0.99 or density[idx] <= 0.0 or fin_tag[idx] == -1:
                density[idx] = body_d
                cr[idx] = r
                cg[idx] = g
                cb[idx] = b
                fin_tag[idx] = -2  # 胴体タグ
                self.ch_override[idx] = 0
            else:
                # 胴体のエッジをヒレと滑らかにアンチエイリアス合成
                density[idx] = max(density[idx], body_d)
                cr[idx] = cr[idx] * (1.0 - edge_cov) + r * edge_cov
                cg[idx] = cg[idx] * (1.0 - edge_cov) + g * edge_cov
                cb[idx] = cb[idx] * (1.0 - edge_cov) + b * edge_cov
                fin_tag[idx] = -2
                self.ch_override[idx] = 0

        # --- 両目（頭の識別性を高め、生き物としての表情を出す） ---
        hx, hy, hang, _ = sim._sample_spine(0.13)
        hw = body_half_width(0.13, L)
        if hw >= 0.65:
            eye_off = hw * 0.58
            for side in (-1.0, 1.0):
                e_ang = hang + side * (math.pi * 0.5)
                ex = int((hx + math.cos(e_ang) * eye_off) * 2.0)
                ey = int(hy + math.sin(e_ang) * eye_off)
                if 0 <= ex < cols and 0 <= ey < rows:
                    e_idx = ey * cols + ex
                    # 宝石のような淡いシャンパン白ハイライトの瞳
                    self.ch_override[e_idx] = ord("o")
                    self.density[e_idx] = 0.96
                    self.cr[e_idx] = 255.0
                    self.cg[e_idx] = 248.0
                    self.cb[e_idx] = 225.0

    def _draw_motes(self, sim: BettaSimulation) -> None:
        """背景の水流微粒子を極薄く描画する。"""
        cols = self.cols
        rows = self.rows
        t = sim.sim_time
        for m in sim.motes:
            cx = int(m.x * 2.0)
            cy = int(m.y)
            if 0 <= cx < cols and 0 <= cy < rows:
                idx = cy * cols + cx
                if self.density[idx] <= 0.0:
                    twinkle = 0.55 + 0.45 * math.sin(t * 1.7 + m.phase)
                    br = m.brightness * twinkle
                    self.density[idx] = 0.08
                    self.ch_override[idx] = ord(".") if br < 0.65 else ord(",")
                    self.cr[idx] = 26.0 + 36.0 * br
                    self.cg[idx] = 48.0 + 54.0 * br
                    self.cb[idx] = 74.0 + 78.0 * br

    def _collect_bubbles(self, sim: BettaSimulation) -> list[tuple[int, int, int, int, int]]:
        """
        泡を描画する。'.' と 'o' は通常グリッドへ描画し、
        '°'（日本語端末で幅が2列になる可能性がある文字）は行ズレ防止のため
        オーバーレイ座標リストとして返却して個別カーソル配置する。
        魚体やヒレの描画領域には重ねず、周囲の水中に静かに浮かべる。
        """
        cols = self.cols
        rows = self.rows
        degree_overlays: list[tuple[int, int, int, int, int]] = []

        for b in sim.bubbles:
            cx = int(b.x * 2.0)
            cy = int(b.y)
            if not (0 <= cx < cols and 0 <= cy < rows):
                continue
            idx = cy * cols + cx
            # 魚の体・ヒレ上には一切描画せず、開けた暗い水中にのみ繊細に浮かべる
            if self.density[idx] > 0.04:
                continue

            life_frac = b.age / b.max_age
            fade = math.sin(min(1.0, life_frac * 5.0) * math.pi * 0.5) * (1.0 - smoothstep(0.58, 1.0, life_frac))
            if fade <= 0.08:
                continue

            # 控えめで透明感のあるアクアブルー＋魚の現在色の淡い反射
            r_h, g_h, b_h = colorsys.hsv_to_rgb(b.hue, 0.32, 0.90)
            rr = int(clamp((72.0 + 92.0 * r_h) * fade + self.bg_rgb[0] * (1.0 - fade), 0, 255))
            gg = int(clamp((120.0 + 82.0 * g_h) * fade + self.bg_rgb[1] * (1.0 - fade), 0, 255))
            bb = int(clamp((158.0 + 68.0 * b_h) * fade + self.bg_rgb[2] * (1.0 - fade), 0, 255))

            # 泡の種類・寿命による文字変化: o -> ° -> .
            if b.kind == 2 and life_frac < 0.50:
                ch_code = ord("o")
            elif (b.kind >= 1 and life_frac < 0.78) and not self.ascii_only:
                # 右隣セルも空白・端でない場合のみ安全に '°' をオーバーレイ配置
                if cx < cols - 2 and self.density[idx + 1] < 0.04 and cy < rows - 1:
                    degree_overlays.append((cy, cx, rr, gg, bb))
                    continue
                ch_code = ord("o") if life_frac < 0.42 else ord(".")
            else:
                ch_code = ord(".")

            self.ch_override[idx] = ch_code
            self.density[idx] = max(self.density[idx], 0.14)
            self.cr[idx] = float(rr)
            self.cg[idx] = float(gg)
            self.cb[idx] = float(bb)

        return degree_overlays

    def render_frame(self, sim: BettaSimulation) -> str:
        """
        1フレーム分のラスタライズを行い、最適化されたANSI文字列を返す。
        """
        self._clear()

        # レイヤー順に描画：
        # 1. 水流の微粒子 -> 2. 胸びれ・腹びれ・尾びれ -> 3. 立体胴体・目 -> 4. 背びれ(透過重なり) -> 5. 泡
        self._draw_motes(sim)
        self._draw_fin(sim.fin_pec_l, sim.sim_time, sim.colors)
        self._draw_fin(sim.fin_pec_r, sim.sim_time, sim.colors)
        self._draw_fin(sim.fin_anal, sim.sim_time, sim.colors)
        self._draw_fin(sim.fin_caudal, sim.sim_time, sim.colors)
        self._draw_body(sim)
        self._draw_fin(sim.fin_dorsal, sim.sim_time, sim.colors, over_body_soft=True)
        degree_overlays = self._collect_bubbles(sim)

        # ダブルバッファ出力用ANSI文字列をRLE（同一色・連続空白の統合）で組み立て
        cols = self.cols
        rows = self.rows
        density = self.density
        cr = self.cr
        cg = self.cg
        cb = self.cb
        ch_override = self.ch_override
        ramp = DENSITY_RAMP
        ramp_last = RAMP_LAST
        bg_r, bg_g, bg_b = self.bg_rgb

        # Synchronized output mode (?2026h/?2026l) でチラつき・ティアリングを防止
        out: list[str] = [f"\033[?2026h\033[H\033[48;2;{bg_r};{bg_g};{bg_b}m"]
        append = out.append

        prev_rgb = (-1, -1, -1)

        for y in range(rows):
            row_off = y * cols
            # 最終行の最終列は端末の自動スクロール防止のため描画を控える
            col_limit = cols - 1 if y == rows - 1 else cols
            space_run = 0

            for x in range(col_limit):
                idx = row_off + x
                d = density[idx]
                ov = ch_override[idx]
                if d <= 0.045 and ov == 0:
                    space_run += 1
                    continue

                if ov != 0:
                    ch = chr(ov)
                else:
                    r_idx = int(d * ramp_last + 0.5)
                    if r_idx <= 0:
                        space_run += 1
                        continue
                    if r_idx > ramp_last:
                        r_idx = ramp_last
                    ch = ramp[r_idx]

                if space_run > 0:
                    append(" " * space_run)
                    space_run = 0

                # 24bit True Color（同一RGBの連続時はエスケープシーケンスを省略）
                ri = int(cr[idx])
                gi = int(cg[idx])
                bi = int(cb[idx])
                if ri > 255:
                    ri = 255
                elif ri < 0:
                    ri = 0
                if gi > 255:
                    gi = 255
                elif gi < 0:
                    gi = 0
                if bi > 255:
                    bi = 255
                elif bi < 0:
                    bi = 0

                rgb = (ri, gi, bi)
                if rgb != prev_rgb:
                    append(f"\033[38;2;{ri};{gi};{bi}m")
                    prev_rgb = rgb
                append(ch)

            if space_run > 0:
                append(" " * space_run)

            if y < rows - 1:
                append("\r\n")

        # '°' 泡の安全な個別オーバーレイ配置（東アジア曖昧幅端末でも絶対に行ズレしない）
        for by, bx, rr, gg, bb in degree_overlays:
            append(f"\033[{by + 1};{bx + 1}H\033[38;2;{rr};{gg};{bb}m°")

        append("\033[?2026l")
        return "".join(out)


def run_animation(
    fps: float = 28.0,
    bg_mode: str = "navy",
    ascii_only: bool = False,
    seed: int | None = None,
    max_frames: int | None = None,
) -> None:
    """フルスクリーン・ダブルバッファリングでベタASCIIアニメーションを実行する。"""
    bg_rgb = BG_PRESETS.get(bg_mode, BG_PRESETS["navy"])
    frame_interval = 1.0 / max(1.0, fps)

    term = shutil.get_terminal_size((100, 32))
    cols = max(40, term.columns)
    rows = max(16, term.lines)

    sim = BettaSimulation(world_w=cols * 0.5, world_h=float(rows), seed=seed)
    renderer = AsciiRenderer(cols=cols, rows=rows, bg_rgb=bg_rgb, ascii_only=ascii_only)

    running = True

    def _handle_signal(_signum: int, _frame: object) -> None:
        nonlocal running
        running = False

    prev_sigterm = signal.signal(signal.SIGTERM, _handle_signal)

    stdout = sys.stdout
    try:
        # 代替スクリーンバッファ開始・カーソル非表示・画面クリア
        stdout.write(f"\033[?1049h\033[?25l\033[48;2;{bg_rgb[0]};{bg_rgb[1]};{bg_rgb[2]}m\033[2J\033[H")
        stdout.flush()

        last_time = time.perf_counter()
        frames_done = 0

        while running:
            now = time.perf_counter()
            dt = now - last_time
            last_time = now

            # ターミナルサイズ変化にレスポンシブ追従
            cur_term = shutil.get_terminal_size((cols, rows))
            new_cols = max(40, cur_term.columns)
            new_rows = max(16, cur_term.lines)
            if new_cols != cols or new_rows != rows:
                cols, rows = new_cols, new_rows
                sim.resize(cols * 0.5, float(rows))
                renderer.resize(cols, rows)
                stdout.write(f"\033[48;2;{bg_rgb[0]};{bg_rgb[1]};{bg_rgb[2]}m\033[2J")

            sim.step(dt if dt > 0.0 else frame_interval)
            frame_str = renderer.render_frame(sim)

            stdout.write(frame_str)
            stdout.flush()

            frames_done += 1
            if max_frames is not None and frames_done >= max_frames:
                break

            elapsed = time.perf_counter() - now
            sleep_time = frame_interval - elapsed
            if sleep_time > 0.0:
                time.sleep(sleep_time)

    except KeyboardInterrupt:
        pass
    finally:
        # カーソル復元・色リセット・代替スクリーン終了を確実に保証
        signal.signal(signal.SIGTERM, prev_sigterm)
        stdout.write("\033[0m\033[?25h\033[?1049l")
        stdout.flush()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="ベタ（闘魚）が無限に泳ぎ続けるジェネレーティブASCIIアートアニメーション"
    )
    parser.add_argument(
        "--fps",
        type=float,
        default=28.0,
        help="目標フレームレート（デフォルト: 28）",
    )
    parser.add_argument(
        "--bg",
        choices=tuple(BG_PRESETS.keys()),
        default="navy",
        help="背景色プリセット: navy（極暗い紺色）または black（漆黒）（デフォルト: navy）",
    )
    parser.add_argument(
        "--ascii-only",
        action="store_true",
        help="泡の '°' を使用せず厳密な7bit ASCII文字のみで描画する",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="乱数シード（再現用・省略可）",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = parse_args()
    run_animation(
        fps=args.fps,
        bg_mode=args.bg,
        ascii_only=args.ascii_only,
        seed=args.seed,
    )
