"""v3.0 十大主题关卡构造器（0m -> 100m）：平台、碎裂砖块、多机关、武器问号砖与主题哥布林。"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import pygame

from .combat import Goblin, WeaponPickup
from .config import (
    CHECKPOINT_ALTITUDES,
    CRUMBLE_RESPAWN_TIME,
    CRUMBLE_SHAKE_TIME,
    MAX_ALTITUDE,
    TILE_SIZE,
    WORLD_START_Y,
    y_from_altitude,
)
from .themes import TOTAL_LEVELS, get_level_theme

T = TILE_SIZE  # 48px = 1 米


@dataclass
class Platform:
    x: float
    y: float
    w: float
    h: float
    kind: str = "ground"  # "ground" | "brick" | "stone" | "oneway" | "moving" | "crumble"
    move_axis: str = ""   # "" | "x" | "y"
    move_range: float = 0.0
    move_speed: float = 0.0
    phase: float = 0.0
    base_x: float = 0.0
    base_y: float = 0.0
    dx: float = 0.0
    dy: float = 0.0
    crumble_state: str = "solid"  # "solid" | "shaking" | "broken"
    crumble_timer: float = 0.0

    def __post_init__(self) -> None:
        self.base_x = self.x
        self.base_y = self.y

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), int(self.w), int(self.h))

    @property
    def is_oneway(self) -> bool:
        return self.kind == "oneway"

    @property
    def is_passthrough_ledge(self) -> bool:
        """所有浮空/抬升阶梯平台（含抬升草地、砖块、石台、移动、碎裂、单向平台）均可顺畅跃上站稳，绝不向后弹回或撞头。"""
        return self.kind in ("oneway", "moving", "crumble", "brick", "stone") or self.y < -1.0

    @property
    def is_solid_now(self) -> bool:
        return not (self.kind == "crumble" and self.crumble_state == "broken")

    def trigger_crumble(self) -> bool:
        if self.kind == "crumble" and self.crumble_state == "solid":
            self.crumble_state = "shaking"
            self.crumble_timer = CRUMBLE_SHAKE_TIME
            return True
        return False

    def update(self, time_s: float, dt: float = 0.0) -> str:
        """推进移动平台与碎裂砖块状态；若刚碎裂返回 'crumbled'。"""
        event = ""
        if self.kind == "crumble" and dt > 0.0:
            if self.crumble_state == "shaking":
                self.crumble_timer -= dt
                if self.crumble_timer <= 0.0:
                    self.crumble_state = "broken"
                    self.crumble_timer = CRUMBLE_RESPAWN_TIME
                    event = "crumbled"
            elif self.crumble_state == "broken":
                self.crumble_timer -= dt
                if self.crumble_timer <= 0.0:
                    self.crumble_state = "solid"
                    self.crumble_timer = 0.0

        if not self.move_axis or self.move_range <= 0.0:
            self.dx = 0.0
            self.dy = 0.0
            return event
        old_x, old_y = self.x, self.y
        offset = math.sin(time_s * self.move_speed + self.phase) * self.move_range
        if self.move_axis == "x":
            self.x = self.base_x + offset
        elif self.move_axis == "y":
            self.y = self.base_y + offset
        self.dx = self.x - old_x
        self.dy = self.y - old_y
        return event


@dataclass
class QuestionBlock:
    x: float
    y: float
    w: float = float(T)
    h: float = float(T)
    reward: str = "coins"  # "coins" | "powerup" | "weapon"
    weapon_id: str = ""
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
    y: float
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
    kind: str  # "spike" | "pendulum_hammer" | "smash_hammer" | "flame_jet" | "fire_bar" | "sawblade" | "cannon"
    x: float
    y: float
    w: float = float(T)
    h: float = 32.0
    arm_len: float = 132.0
    max_angle: float = 1.02
    speed: float = 2.4
    phase: float = 0.0
    ceiling_y: float = 0.0
    cycle_period: float = 2.4
    rail_range: float = 96.0
    flame_height: float = 104.0
    direction: int = -1
    timer: float = 0.0
    prev_state: str = "idle"
    fire_timer: float = 1.8

    def update(self, dt: float) -> str:
        """推进机关状态；返回事件名 ('slam' | 'flame' | 'cannon_fire' | '')。"""
        self.timer += dt
        if self.kind == "smash_hammer":
            st = self.smash_state()
            slammed = st == "impact" and self.prev_state != "impact"
            self.prev_state = st
            return "slam" if slammed else ""
        if self.kind == "flame_jet":
            st = self.flame_state()
            erupted = st == "erupt" and self.prev_state != "erupt"
            self.prev_state = st
            return "flame" if erupted else ""
        if self.kind == "cannon":
            self.fire_timer -= dt
            if self.fire_timer <= 0.0:
                self.fire_timer = max(1.6, self.cycle_period)
                return "cannon_fire"
        return ""

    def pendulum_angle(self) -> float:
        return math.sin(self.timer * self.speed + self.phase) * self.max_angle

    def pendulum_head_pos(self) -> tuple[float, float]:
        ang = self.pendulum_angle()
        return self.x + math.sin(ang) * self.arm_len, self.y + math.cos(ang) * self.arm_len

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
        p = ((self.timer + self.phase) % self.cycle_period) / self.cycle_period
        top_y, bot_y = self.ceiling_y, self.y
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

    def flame_state(self) -> str:
        p = ((self.timer + self.phase) % self.cycle_period) / self.cycle_period
        if p < 0.46:
            return "idle"
        if p < 0.68:
            return "warn"
        if p < 0.92:
            return "erupt"
        return "cool"

    def fire_bar_orbs(self) -> list[tuple[float, float]]:
        ang = self.timer * self.speed + self.phase
        orbs: list[tuple[float, float]] = []
        for i in range(1, 5):
            dist = (self.arm_len * i) / 4.0
            orbs.append((self.x + math.cos(ang) * dist, self.y + math.sin(ang) * dist))
        return orbs

    def saw_pos(self) -> tuple[float, float]:
        sx = self.x + math.sin(self.timer * self.speed + self.phase) * self.rail_range
        return sx, self.y - 16.0

    def hitbox(self) -> pygame.Rect:
        if self.kind == "spike":
            return pygame.Rect(int(self.x + 8), int(self.y - self.h + 8), int(self.w - 16), int(self.h - 8))
        if self.kind == "pendulum_hammer":
            hx, hy = self.pendulum_head_pos()
            return pygame.Rect(int(hx - 20), int(hy - 12), 40, 24)
        if self.kind == "smash_hammer":
            hy = self.smash_head_y()
            return pygame.Rect(int(self.x - 22), int(hy - 24), 44, 24)
        if self.kind == "flame_jet":
            fh = int(self.flame_height)
            return pygame.Rect(int(self.x + 10), int(self.y - 22 - fh), int(self.w - 20), fh)
        if self.kind == "sawblade":
            sx, sy = self.saw_pos()
            return pygame.Rect(int(sx - 15), int(sy - 15), 30, 30)
        if self.kind == "fire_bar":
            orbs = self.fire_bar_orbs()
            ox, oy = orbs[-1]
            return pygame.Rect(int(ox - 10), int(oy - 10), 20, 20)
        return pygame.Rect(int(self.x), int(self.y - 34), 44, 34)

    def is_lethal_now(self) -> bool:
        if self.kind == "smash_hammer":
            return self.smash_state() in ("slam", "impact")
        if self.kind == "flame_jet":
            return self.flame_state() == "erupt"
        if self.kind == "cannon":
            return False
        return True

    def collides_rect(self, target: pygame.Rect) -> bool:
        if not self.is_lethal_now():
            return False
        if self.kind == "fire_bar":
            for ox, oy in self.fire_bar_orbs():
                if target.colliderect(pygame.Rect(int(ox - 9), int(oy - 9), 18, 18)):
                    return True
            return False
        return target.colliderect(self.hitbox())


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
    level_num: int = 1
    platforms: list[Platform] = field(default_factory=list)
    qblocks: list[QuestionBlock] = field(default_factory=list)
    springs: list[SpringPad] = field(default_factory=list)
    coins: list[Coin] = field(default_factory=list)
    powerups: list[PowerUpItem] = field(default_factory=list)
    weapon_pickups: list[WeaponPickup] = field(default_factory=list)
    hazards: list[Hazard] = field(default_factory=list)
    goblins: list[Goblin] = field(default_factory=list)
    checkpoints: list[Checkpoint] = field(default_factory=list)
    flagpole: Flagpole = field(default_factory=lambda: Flagpole(x=0.0, base_y=y_from_altitude(MAX_ALTITUDE)))
    spawn_x: float = 140.0
    spawn_y: float = WORLD_START_Y
    world_width: float = 8200.0


def build_level(level_num: int = 1) -> LevelData:
    """
    数据驱动构建第 1~10 关的 0m -> 100m 完整攀登关卡：
    - 每关约 28~32 步流畅攀登（单局约 30~45 秒），严格保证 100% 可通；
    - 含 25m / 50m / 75m 检查点、100m 旗杆城堡、武器问号砖、多种机关与三海拔段哥布林。
    """
    level_num = max(1, min(TOTAL_LEVELS, level_num))
    theme = get_level_theme(level_num)
    rng = random.Random(1000 + level_num * 137)
    lv = LevelData(level_num=level_num)
    speed_scale = 1.0 + (level_num - 1) * 0.045

    def add_plat(tx: float, alt_m: float, w_tiles: int, h_tiles: int = 1, kind: str = "ground", **kw) -> Platform:
        p = Platform(tx * T, y_from_altitude(alt_m), w_tiles * T, h_tiles * T, kind=kind, **kw)
        lv.platforms.append(p)
        return p

    def add_coin_arc(tx_start: float, alt_m: float, count: int, step_tx: float = 0.9, arc_h: float = 0.65) -> None:
        for i in range(count):
            t_norm = i / max(1, count - 1)
            lift = math.sin(t_norm * math.pi) * arc_h
            lv.coins.append(Coin(x=(tx_start + i * step_tx) * T, y=y_from_altitude(alt_m + 1.1 + lift), bob_phase=i * 0.55))

    def add_qblock(tx: float, alt_m: float, reward: str = "coins", weapon_id: str = "") -> None:
        lv.qblocks.append(QuestionBlock(tx * T, y_from_altitude(alt_m + 3.1), reward=reward, weapon_id=weapon_id))

    def add_goblin(plat_tx: float, alt_m: float, w_tiles: int) -> None:
        tier = "forest" if alt_m < 35.0 else ("ruin" if alt_m < 70.0 else "elite")
        if theme.goblin_tier == "elite" and alt_m >= 50.0:
            tier = "elite"
        margin = 0.75 * T
        left_x = plat_tx * T + margin
        right_x = (plat_tx + w_tiles) * T - margin
        if right_x <= left_x + 24.0:
            return
        gx = (left_x + right_x) * 0.5
        lv.goblins.append(Goblin(x=gx, y=y_from_altitude(alt_m), patrol_left=left_x, patrol_right=right_x, tier=tier))

    # 起点平台 (0m) + 新手热身问号砖（金币+专属升级武器）+ 第一只哥布林教学
    add_plat(0, 0, 12, 2, "ground")
    add_coin_arc(3.4, 0, 4, 0.9, 0.45)
    add_qblock(4.8, 0, "coins")
    add_qblock(6.8, 0, "weapon", "")
    add_goblin(8.2, 0, 3.6)

    # 4 大区段共 28 步：每段攀升 25m（25m / 50m / 75m 检查点 + 100m 峰顶旗杆）
    cx = 13.2
    alt = 0.0
    weapon_idx = 1
    goblin_budget = theme.goblin_count

    # 保证基础与特色机关池均衡出现
    guaranteed = ["spike", "crumble", "flame_jet", "sawblade", "pendulum", "smash"]
    if level_num >= 4:
        guaranteed.extend(["fire_bar", "cannon"])
    pool = list(theme.hazards_pool)

    for step in range(28):
        zone = step // 7  # 0..3
        is_cp = step in (6, 13, 20)
        is_summit = step == 27

        dx = 1.55 + (0.25 if step % 3 == 1 else 0.0)
        if is_summit:
            d_alt = MAX_ALTITUDE - alt
        elif is_cp:
            target_cp = CHECKPOINT_ALTITUDES[zone]
            d_alt = max(2.0, target_cp - alt)
        else:
            rem_steps = (6 - (step % 7)) if zone < 3 else (27 - step)
            target = CHECKPOINT_ALTITUDES[zone] if zone < 3 else MAX_ALTITUDE
            ideal = (target - alt) / max(1, rem_steps + 1)
            d_alt = max(2.0, min(3.8, round(ideal * 2.0) / 2.0))

        cx += dx
        alt = min(MAX_ALTITUDE, alt + d_alt)
        if is_cp:
            alt = float(CHECKPOINT_ALTITUDES[zone])
        elif is_summit:
            alt = MAX_ALTITUDE

        # 决定平台类型与宽度
        if is_summit:
            w_t, pkind = 14, "ground"
        elif is_cp:
            w_t, pkind = 8, ("ground" if zone == 0 else "stone")
        elif step in (4, 15, 23):
            w_t, pkind = 4, "moving_x" if step != 15 else "moving_y"
        elif step in (3, 10, 18, 24) and ("crumble" in pool or step in (3, 18)):
            w_t, pkind = 4, "crumble"
        elif step in (2, 11, 19):
            w_t, pkind = 5, "oneway"
        else:
            w_t = rng.choice((5, 6, 6))
            pkind = rng.choice(("ground", "brick", "stone")) if zone == 0 else rng.choice(("brick", "stone"))

        # 生成平台
        if pkind == "moving_x":
            add_plat(cx, alt, w_t, 1, "moving", move_axis="x", move_range=1.5 * T, move_speed=1.65 * speed_scale, phase=step * 0.8)
        elif pkind == "moving_y":
            add_plat(cx, alt, w_t, 1, "moving", move_axis="y", move_range=1.1 * T, move_speed=1.8 * speed_scale, phase=step * 1.1)
        elif pkind in ("oneway", "crumble"):
            add_plat(cx, alt, w_t, 1, pkind)
        else:
            add_plat(cx, alt, w_t, 2 if pkind == "ground" else 1, pkind)

        # 生成平台上的内容（检查点 / 旗杆 / 武器问号砖 / 机关 / 哥布林）
        if is_summit:
            pole_x = (cx + 4.8) * T
            castle_x = (cx + 9.4) * T
            lv.flagpole = Flagpole(x=pole_x, base_y=y_from_altitude(MAX_ALTITUDE), castle_x=castle_x)
            add_coin_arc(cx + 0.9, alt, 4, 0.85, 0.55)
            add_goblin(cx + 1.0, alt, 3.2)
        elif is_cp:
            cp_alt = CHECKPOINT_ALTITUDES[zone]
            lv.checkpoints.append(Checkpoint(altitude_m=cp_alt, x=(cx + 2.4) * T, y=y_from_altitude(alt)))
            add_coin_arc(cx + 4.0, alt, 3, 1.0, 0.5)
            if zone in (0, 1):
                weapon_idx += 1
                add_qblock(cx + 3.8, alt, "weapon", "")
        elif pkind == "crumble":
            add_coin_arc(cx + 0.6, alt, 3, 1.0, 0.6)
        elif pkind.startswith("moving"):
            add_coin_arc(cx + 0.5, alt, 3, 1.0, 0.65)
        elif step in (5, 16, 22):
            # 弹簧高跃台
            lv.springs.append(SpringPad(x=(cx + w_t - 1.5) * T, y=y_from_altitude(alt)))
            add_coin_arc(cx + 0.6, alt + 1.2, 3, 1.0, 0.9)
        else:
            # 挑选机关：先确保核心机关全覆盖，再按主题池抽样
            if step in (1, 7, 9, 12, 14, 17, 21, 25):
                haz_idx = (step + level_num) % len(guaranteed)
                h_kind = guaranteed[haz_idx] if step in (1, 7, 12, 17, 21, 25) else rng.choice(pool)
                # 确保第 1 关也能体验全部基础+新机关
                if step == 1:
                    h_kind = "spike"
                elif step == 7:
                    h_kind = "pendulum"
                elif step == 12:
                    h_kind = "flame_jet"
                elif step == 17:
                    h_kind = "smash"
                elif step == 21:
                    h_kind = "sawblade"
                elif step == 25:
                    h_kind = "fire_bar" if level_num >= 3 else "cannon"
            else:
                h_kind = "goblin_focus"

            if h_kind == "spike":
                lv.hazards.append(Hazard(kind="spike", x=(cx + w_t * 0.5 - 0.5) * T, y=y_from_altitude(alt)))
                add_coin_arc(cx + 0.9, alt + 0.9, 3, 1.1, 0.6)
            elif h_kind == "pendulum":
                lv.hazards.append(
                    Hazard(
                        kind="pendulum_hammer",
                        x=(cx + w_t * 0.5) * T,
                        y=y_from_altitude(alt + 3.7),
                        arm_len=2.6 * T,
                        speed=2.1 * speed_scale,
                        phase=step * 0.7,
                    )
                )
                add_coin_arc(cx + 0.8, alt, 3, 1.2, 0.5)
            elif h_kind == "smash":
                lv.hazards.append(
                    Hazard(
                        kind="smash_hammer",
                        x=(cx + w_t * 0.5) * T,
                        y=y_from_altitude(alt),
                        ceiling_y=y_from_altitude(alt + 3.8),
                        cycle_period=max(1.85, 2.45 - level_num * 0.05),
                        phase=step * 0.6,
                    )
                )
                add_coin_arc(cx + 0.7, alt, 3, 1.4, 0.5)
            elif h_kind == "flame_jet":
                lv.hazards.append(
                    Hazard(
                        kind="flame_jet",
                        x=(cx + w_t * 0.5 - 0.5) * T,
                        y=y_from_altitude(alt),
                        cycle_period=max(2.0, 2.6 - level_num * 0.04),
                        phase=step * 0.5,
                    )
                )
                add_coin_arc(cx + 0.8, alt + 1.0, 3, 1.2, 0.7)
            elif h_kind == "fire_bar":
                lv.hazards.append(
                    Hazard(
                        kind="fire_bar",
                        x=(cx + w_t * 0.5) * T,
                        y=y_from_altitude(alt + 1.1),
                        arm_len=102.0,
                        speed=1.75 * speed_scale,
                        phase=step * 0.9,
                    )
                )
                add_coin_arc(cx + 0.9, alt + 1.6, 3, 1.1, 0.5)
            elif h_kind == "sawblade":
                r_px = max(44.0, (w_t * 0.5 - 0.9) * T)
                lv.hazards.append(
                    Hazard(
                        kind="sawblade",
                        x=(cx + w_t * 0.5) * T,
                        y=y_from_altitude(alt),
                        rail_range=r_px,
                        speed=2.15 * speed_scale,
                        phase=step * 0.8,
                    )
                )
                add_coin_arc(cx + 0.9, alt + 1.1, 3, 1.1, 0.6)
            elif h_kind == "cannon":
                lv.hazards.append(
                    Hazard(
                        kind="cannon",
                        x=(cx + w_t - 1.3) * T,
                        y=y_from_altitude(alt),
                        cycle_period=max(2.1, 2.9 - level_num * 0.06),
                        direction=-1,
                        fire_timer=1.4,
                    )
                )
                add_coin_arc(cx + 0.8, alt + 0.8, 3, 1.0, 0.5)
            else:
                # 哥布林巡逻平台 + 问号砖块（金币/强化道具）
                if goblin_budget > 0 and w_t >= 5:
                    add_goblin(cx, alt, w_t)
                    goblin_budget -= 1
                if step in (8, 19):
                    add_qblock(cx + w_t * 0.5 - 0.5, alt, "powerup")
                elif step % 2 == 0:
                    add_qblock(cx + w_t * 0.5 - 0.5, alt, "coins")
                add_coin_arc(cx + 0.8, alt, 3, 1.1, 0.5)

        cx += w_t

    lv.world_width = (cx + 6.0) * T
    return lv
