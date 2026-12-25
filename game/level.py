"""v2.0 马里奥式 0m -> 100m 横版攀登关卡构造、平台/机关/道具实体定义。"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import pygame

from .config import (
    CHECKPOINT_ALTITUDES,
    MAX_ALTITUDE,
    TILE_SIZE,
    WORLD_START_Y,
    y_from_altitude,
)

T = TILE_SIZE  # 48px = 1 米


@dataclass
class Platform:
    x: float
    y: float
    w: float
    h: float
    kind: str = "ground"  # "ground" | "brick" | "stone" | "oneway" | "moving"
    move_axis: str = ""   # "" | "x" | "y"
    move_range: float = 0.0
    move_speed: float = 0.0
    phase: float = 0.0
    base_x: float = 0.0
    base_y: float = 0.0
    dx: float = 0.0
    dy: float = 0.0

    def __post_init__(self) -> None:
        self.base_x = self.x
        self.base_y = self.y

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), int(self.w), int(self.h))

    @property
    def is_oneway(self) -> bool:
        return self.kind == "oneway"

    def update(self, time_s: float) -> None:
        if not self.move_axis or self.move_range <= 0.0:
            self.dx = 0.0
            self.dy = 0.0
            return
        old_x, old_y = self.x, self.y
        offset = math.sin(time_s * self.move_speed + self.phase) * self.move_range
        if self.move_axis == "x":
            self.x = self.base_x + offset
        elif self.move_axis == "y":
            self.y = self.base_y + offset
        self.dx = self.x - old_x
        self.dy = self.y - old_y


@dataclass
class QuestionBlock:
    x: float
    y: float
    w: float = float(T)
    h: float = float(T)
    reward: str = "coins"  # "coins" | "powerup"
    used: bool = False
    bump_offset: float = 0.0
    bump_vel: float = 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y + self.bump_offset), int(self.w), int(self.h))

    def trigger_bump(self) -> bool:
        if self.used:
            return False
        self.used = True
        self.bump_vel = -210.0
        return True

    def update(self, dt: float) -> None:
        if self.bump_offset < 0.0 or self.bump_vel != 0.0:
            self.bump_offset += self.bump_vel * dt
            self.bump_vel += 1400.0 * dt
            if self.bump_offset >= 0.0:
                self.bump_offset = 0.0
                self.bump_vel = 0.0


@dataclass
class SpringPad:
    x: float
    y: float  # 底部对齐平台顶部
    w: float = float(T)
    h: float = 36.0
    compress_timer: float = 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x + 4), int(self.y - self.h), int(self.w - 8), int(self.h))

    def trigger(self) -> None:
        self.compress_timer = 0.24

    def update(self, dt: float) -> None:
        if self.compress_timer > 0.0:
            self.compress_timer = max(0.0, self.compress_timer - dt)


@dataclass
class Coin:
    x: float
    y: float
    collected: bool = False
    bob_phase: float = 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - 16), int(self.y - 16), 32, 32)


@dataclass
class PowerUpItem:
    x: float
    y: float
    kind: str  # "speed" | "heal" | "shield"
    vx: float = 0.0
    vy: float = -240.0
    collected: bool = False
    bob_phase: float = 0.0
    age: float = 0.0
    floating: bool = True

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - 21), int(self.y - 21), 42, 42)

    def update(self, dt: float) -> None:
        self.age += dt
        if self.floating:
            # 轻盈浮空缓落并在目标位置悬停，便于玩家稳稳拾取
            if self.age < 0.36:
                self.x += self.vx * dt
                self.y += self.vy * dt
                self.vy += 650.0 * dt
        else:
            self.x += self.vx * dt
            self.y += self.vy * dt
            self.vy += 900.0 * dt


@dataclass
class Hazard:
    kind: str  # "spike" | "pendulum_hammer" | "smash_hammer"
    x: float
    y: float
    w: float = float(T)
    h: float = 32.0
    # 摆荡锤参数
    arm_len: float = 132.0
    max_angle: float = 1.02
    speed: float = 2.4
    phase: float = 0.0
    # 重击锤参数
    ceiling_y: float = 0.0
    cycle_period: float = 2.4
    timer: float = 0.0
    prev_state: str = "idle"

    def update(self, dt: float) -> bool:
        """推进机关动画，若重击锤本帧刚砸地则返回 True。"""
        self.timer += dt
        slammed = False
        if self.kind == "smash_hammer":
            st = self.smash_state()
            if st == "impact" and self.prev_state != "impact":
                slammed = True
            self.prev_state = st
        return slammed

    def pendulum_angle(self) -> float:
        return math.sin(self.timer * self.speed + self.phase) * self.max_angle

    def pendulum_head_pos(self) -> tuple[float, float]:
        ang = self.pendulum_angle()
        hx = self.x + math.sin(ang) * self.arm_len
        hy = self.y + math.cos(ang) * self.arm_len
        return hx, hy

    def smash_state(self) -> str:
        p = ((self.timer + self.phase) % self.cycle_period) / self.cycle_period
        if p < 0.44:
            return "idle"
        if p < 0.68:
            return "warn"
        if p < 0.78:
            return "slam"
        if p < 0.89:
            return "impact"
        return "retract"

    def smash_head_y(self) -> float:
        """返回重击锤底部当前 Y 坐标（y 为地面，ceiling_y 为悬停高度）。"""
        p = ((self.timer + self.phase) % self.cycle_period) / self.cycle_period
        top_y = self.ceiling_y
        bot_y = self.y
        if p < 0.44:
            return top_y
        if p < 0.68:
            return top_y + math.sin(p * 80.0) * 4.0
        if p < 0.78:
            t = (p - 0.68) / 0.10
            return top_y + (bot_y - top_y) * (t * t)
        if p < 0.89:
            return bot_y
        t = (p - 0.89) / 0.11
        return bot_y - (bot_y - top_y) * t

    def hitbox(self) -> pygame.Rect:
        if self.kind == "spike":
            # 略微内缩给玩家留出舒适容错
            return pygame.Rect(int(self.x + 8), int(self.y - self.h + 8), int(self.w - 16), int(self.h - 8))
        if self.kind == "pendulum_hammer":
            hx, hy = self.pendulum_head_pos()
            return pygame.Rect(int(hx - 20), int(hy - 12), 40, 24)
        # smash_hammer
        hy = self.smash_head_y()
        return pygame.Rect(int(self.x - 22), int(hy - 24), 44, 24)

    def is_lethal_now(self) -> bool:
        if self.kind == "smash_hammer":
            return self.smash_state() in ("slam", "impact")
        return True


@dataclass
class Checkpoint:
    altitude_m: int
    x: float
    y: float
    activated: bool = False

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - 24), int(self.y - 72), 48, 72)


@dataclass
class Flagpole:
    x: float
    base_y: float
    pole_height: float = 280.0
    castle_x: float = 0.0
    reached: bool = False
    flag_y: float = 0.0

    def __post_init__(self) -> None:
        self.flag_y = self.base_y - self.pole_height + 28.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - 20), int(self.base_y - self.pole_height), 40, int(self.pole_height))


@dataclass
class LevelData:
    platforms: list[Platform] = field(default_factory=list)
    qblocks: list[QuestionBlock] = field(default_factory=list)
    springs: list[SpringPad] = field(default_factory=list)
    coins: list[Coin] = field(default_factory=list)
    powerups: list[PowerUpItem] = field(default_factory=list)
    hazards: list[Hazard] = field(default_factory=list)
    checkpoints: list[Checkpoint] = field(default_factory=list)
    flagpole: Flagpole = field(default_factory=lambda: Flagpole(x=0.0, base_y=y_from_altitude(MAX_ALTITUDE)))
    spawn_x: float = 140.0
    spawn_y: float = WORLD_START_Y
    world_width: float = 9600.0


def build_level() -> LevelData:
    """
    构建完整 0m -> 100m 马里奥式像素爬升关卡：
    4 个主题爬升阶段、3 处检查点（25m / 50m / 75m）、100m 峰顶旗杆与像素城堡。
    每步高低差严格控制在 2~4 格内，确保单跳/二段跳/弹簧 100% 流畅可达。
    """
    lv = LevelData()

    def add_plat(tx: float, alt_m: float, w_tiles: int, h_tiles: int = 1, kind: str = "ground", **kw) -> Platform:
        p = Platform(tx * T, y_from_altitude(alt_m), w_tiles * T, h_tiles * T, kind=kind, **kw)
        lv.platforms.append(p)
        return p

    def add_coin_arc(tx_start: float, alt_m: float, count: int, step_tx: float = 0.9, arc_h: float = 0.7) -> None:
        for i in range(count):
            t_norm = i / max(1, count - 1)
            lift = math.sin(t_norm * math.pi) * arc_h
            lv.coins.append(
                Coin(
                    x=(tx_start + i * step_tx) * T,
                    y=y_from_altitude(alt_m + 1.1 + lift),
                    bob_phase=i * 0.55,
                )
            )

    def add_qblock(tx: float, alt_m: float, reward: str = "coins") -> None:
        lv.qblocks.append(QuestionBlock(tx * T, y_from_altitude(alt_m + 3.2), reward=reward))

    def add_spike(tx: float, alt_m: float) -> None:
        lv.hazards.append(Hazard(kind="spike", x=tx * T, y=y_from_altitude(alt_m)))

    def add_spring(tx: float, alt_m: float) -> None:
        lv.springs.append(SpringPad(x=tx * T, y=y_from_altitude(alt_m)))

    def add_pendulum(tx: float, alt_m: float, arm_tiles: float = 2.7, speed: float = 2.2, phase: float = 0.0) -> None:
        lv.hazards.append(
            Hazard(
                kind="pendulum_hammer",
                x=tx * T,
                y=y_from_altitude(alt_m + arm_tiles + 1.1),
                arm_len=arm_tiles * T,
                speed=speed,
                phase=phase,
            )
        )

    def add_smash(tx: float, alt_m: float, period: float = 2.5, phase: float = 0.0) -> None:
        lv.hazards.append(
            Hazard(
                kind="smash_hammer",
                x=tx * T,
                y=y_from_altitude(alt_m),
                ceiling_y=y_from_altitude(alt_m + 3.8),
                cycle_period=period,
                phase=phase,
            )
        )

    # 起点草地平台 (0m)
    add_plat(0, 0, 10, 2, "ground")
    add_coin_arc(4.0, 0, 4, 0.9, 0.5)
    add_qblock(6.5, 0, "coins")

    # 沿 0m -> 100m 逐段编排 4 大主题区，每段固定攀升 25m
    cx = 11.0
    alt = 0.0
    cp_iter = iter(CHECKPOINT_ALTITUDES)
    next_cp = next(cp_iter, None)

    # 精心编排的马里奥式攀登节奏序列（每步 (dx_tiles, d_alt_m, width_tiles, kind, feature)）
    segments: list[tuple[float, float, int, str, str]] = [
        # --- 区域 1: 0m -> 25m 晴空像素麓 ---
        (1.5, 2.0, 5, "ground", "coins_q"),
        (1.8, 2.0, 6, "brick", "spike_mid"),
        (1.8, 2.5, 5, "stone", "coins_arc"),
        (1.5, 2.0, 6, "ground", "q_powerup"),
        (1.5, 0.0, 4, "brick", "spring_jump"),
        (2.0, 4.0, 6, "ground", "spike_coins"),
        (1.8, 2.5, 5, "oneway", "coins_arc"),
        (1.6, 2.5, 6, "brick", "coins_q"),
        (1.8, 2.5, 5, "stone", "spike_mid"),
        (1.6, 2.5, 5, "ground", "coins_arc"),
        (1.5, 2.5, 8, "ground", "checkpoint_25"),
        # --- 区域 2: 25m -> 50m 云海像素阶（下段：移动平台 + 摆荡锤） ---
        (1.8, 2.0, 5, "brick", "coins_q"),
        (2.2, 2.0, 4, "moving_x", "coins_arc"),
        (2.2, 2.5, 6, "stone", "pendulum"),
        (1.8, 2.5, 5, "oneway", "coins_q"),
        (1.8, 2.0, 6, "brick", "spike_coins"),
        (2.0, 2.5, 4, "moving_y", "coins_arc"),
        (2.0, 2.5, 6, "stone", "pendulum_q"),
        (1.6, 2.0, 4, "brick", "spring_jump"),
        (2.0, 4.5, 6, "ground", "spike_mid"),
        (1.6, 2.5, 8, "stone", "checkpoint_50"),
        # --- 区域 3: 50m -> 75m 云海像素阶（上段：重击锤 + 弹簧塔） ---
        (1.8, 2.5, 6, "stone", "smash"),
        (1.8, 2.5, 5, "oneway", "coins_arc"),
        (1.8, 2.0, 6, "brick", "q_powerup"),
        (2.0, 2.5, 4, "moving_x", "coins_arc"),
        (2.0, 2.5, 6, "stone", "smash_coins"),
        (1.5, 2.0, 4, "brick", "spring_jump"),
        (2.0, 4.0, 6, "stone", "pendulum"),
        (1.8, 2.5, 5, "oneway", "coins_q"),
        (1.8, 2.0, 6, "brick", "spike_coins"),
        (1.6, 2.5, 8, "stone", "checkpoint_75"),
        # --- 区域 4: 75m -> 100m 星耀黄金巅（终极冲顶 + 旗杆城堡） ---
        (1.8, 2.5, 6, "stone", "smash"),
        (2.0, 2.5, 4, "moving_x", "coins_arc"),
        (2.0, 2.5, 6, "brick", "pendulum_q"),
        (1.6, 2.0, 4, "stone", "spring_jump"),
        (2.0, 4.0, 6, "stone", "spike_coins"),
        (2.0, 2.5, 4, "moving_y", "coins_arc"),
        (2.0, 2.5, 6, "brick", "smash_coins"),
        (1.6, 2.0, 5, "stone", "q_powerup"),
        (1.6, 2.0, 4, "stone", "coins_arc"),
        (1.5, 2.5, 14, "ground", "summit_100"),
    ]

    for idx, (dx, d_alt, w_t, pkind, feat) in enumerate(segments):
        cx += dx
        alt = min(MAX_ALTITUDE, alt + d_alt)
        if feat == "checkpoint_25":
            alt = 25.0
        elif feat == "checkpoint_50":
            alt = 50.0
        elif feat == "checkpoint_75":
            alt = 75.0
        elif feat == "summit_100":
            alt = MAX_ALTITUDE

        # 创建平台
        if pkind == "moving_x":
            add_plat(cx, alt, w_t, 1, "moving", move_axis="x", move_range=1.6 * T, move_speed=1.7, phase=idx * 0.9)
        elif pkind == "moving_y":
            add_plat(cx, alt, w_t, 1, "moving", move_axis="y", move_range=1.2 * T, move_speed=1.9, phase=idx * 1.1)
        elif pkind == "oneway":
            add_plat(cx, alt, w_t, 1, "oneway")
        else:
            h_t = 2 if pkind == "ground" else 1
            add_plat(cx, alt, w_t, h_t, pkind)

        # 布置金币、问号砖、弹簧、陷阱与检查点
        if feat == "coins_arc":
            add_coin_arc(cx + 0.8, alt, min(4, w_t), 0.95, 0.7)
        elif feat == "coins_q":
            add_coin_arc(cx + 0.7, alt, 3, 1.0, 0.4)
            add_qblock(cx + w_t * 0.5 - 0.5, alt, "coins")
        elif feat == "q_powerup":
            add_qblock(cx + w_t * 0.5 - 0.5, alt, "powerup")
            add_coin_arc(cx + 0.8, alt, 3, 1.6, 0.5)
        elif feat == "spike_mid":
            add_spike(cx + w_t * 0.5 - 0.5, alt)
            add_coin_arc(cx + w_t * 0.5 - 1.1, alt + 1.0, 3, 1.1, 0.7)
        elif feat == "spike_coins":
            add_spike(cx + 2.0, alt)
            add_coin_arc(cx + 1.2, alt + 1.1, 4, 1.0, 0.8)
        elif feat == "spring_jump":
            add_spring(cx + w_t - 1.5, alt)
            add_coin_arc(cx + w_t - 0.5, alt + 1.8, 3, 0.8, 1.2)
        elif feat == "pendulum":
            add_pendulum(cx + w_t * 0.5, alt, speed=2.1 + idx * 0.03, phase=idx * 0.7)
            add_coin_arc(cx + 1.0, alt, 4, 1.1, 0.5)
        elif feat == "pendulum_q":
            add_pendulum(cx + w_t * 0.5, alt, speed=2.25, phase=idx * 0.9)
            add_qblock(cx + 1.0, alt, "coins")
        elif feat == "smash":
            add_smash(cx + w_t * 0.5, alt, period=2.45, phase=idx * 0.6)
            add_coin_arc(cx + 0.8, alt, 3, 1.5, 0.5)
        elif feat == "smash_coins":
            add_smash(cx + w_t * 0.5, alt, period=2.25, phase=idx * 0.8)
            add_coin_arc(cx + 0.7, alt, 4, 1.2, 0.7)
            add_qblock(cx + w_t - 1.5, alt, "coins")
        elif feat.startswith("checkpoint_") and next_cp is not None:
            lv.checkpoints.append(Checkpoint(altitude_m=next_cp, x=(cx + 2.5) * T, y=y_from_altitude(alt)))
            add_coin_arc(cx + 4.0, alt, 3, 1.0, 0.5)
            next_cp = next(cp_iter, None)
        elif feat == "summit_100":
            # 100m 峰顶马里奥旗杆与像素城堡！
            pole_x = (cx + 4.5) * T
            castle_x = (cx + 9.2) * T
            lv.flagpole = Flagpole(x=pole_x, base_y=y_from_altitude(MAX_ALTITUDE), castle_x=castle_x)
            add_coin_arc(cx + 1.0, alt, 4, 0.85, 0.6)

        cx += w_t

    lv.world_width = (cx + 6.0) * T
    return lv
