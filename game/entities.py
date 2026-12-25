"""玩家独轮车物理实体、粒子特效与浮动提示文字。"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .config import (
    ACCEL_SPEED_MULT,
    BOOST_JUMP_VELOCITY,
    BRAKE_SPEED_MULT,
    COYOTE_TIME,
    DOUBLE_JUMP_VELOCITY,
    GRAVITY,
    INVULN_DURATION,
    JUMP_BUFFER_TIME,
    JUMP_VELOCITY,
    MAX_HP,
    MAX_JUMPS,
    NUM_LANES,
    PLAYER_DEFAULT_X,
    PLAYER_HORIZ_ACCEL,
    PLAYER_HORIZ_RETURN,
    PLAYER_MAX_X,
    PLAYER_MIN_X,
    WHEEL_RADIUS,
    track_surface_y,
)


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    color: tuple[int, int, int]
    life: float
    max_life: float
    gravity: float = 280.0
    shape: str = "circle"  # "circle" | "star" | "ring" | "confetti"

    def update(self, dt: float) -> bool:
        self.life -= dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += self.gravity * dt
        return self.life > 0.0


@dataclass
class FloatingText:
    text: str
    x: float
    y: float
    color: tuple[int, int, int]
    life: float = 0.95
    max_life: float = 0.95
    vy: float = -65.0

    def update(self, dt: float) -> bool:
        self.life -= dt
        self.y += self.vy * dt
        return self.life > 0.0


class Player:
    """骑乘独轮车的玩家角色物理状态。"""

    def __init__(self, char_index: int = 0) -> None:
        self.char_index = char_index
        self.reset()

    def reset(self) -> None:
        self.x = PLAYER_DEFAULT_X
        self.vx = 0.0
        self.target_lane = 1
        self.lane_f = 1.0
        self.jump_z = 0.0
        self.vz = 0.0
        self.jumps_used = 0
        self.coyote_timer = COYOTE_TIME
        self.jump_buffer_timer = 0.0

        self.wheel_angle = 0.0
        self.tilt_deg = 0.0
        self.squash_x = 1.0
        self.squash_y = 1.0

        self.hp = MAX_HP
        self.invuln_timer = 0.0
        self.happy_timer = 0.0
        self.hurt_timer = 0.0
        self.speed_mult = 1.0
        self.boost_timer = 0.0
        self.anim_time = 0.0

    @property
    def is_grounded(self) -> bool:
        return self.jump_z <= 0.001 and self.vz <= 0.0

    @property
    def ground_y(self) -> float:
        return track_surface_y(self.x, self.lane_f)

    @property
    def screen_y(self) -> float:
        return self.ground_y - self.jump_z

    @property
    def mood(self) -> str:
        if self.hurt_timer > 0.0:
            return "hurt"
        if self.happy_timer > 0.0:
            return "happy"
        return "normal"

    def switch_lane(self, delta: int) -> bool:
        """切换跑道（delta=-1 向上轨，delta=+1 向下轨），返回是否实际发生切换。"""
        new_lane = max(0, min(NUM_LANES - 1, self.target_lane + delta))
        if new_lane == self.target_lane:
            return False
        self.target_lane = new_lane
        # 切轨轻弹挤压感
        self.squash_x = 0.90
        self.squash_y = 1.10
        return True

    def request_jump(self) -> None:
        """记录跳跃输入缓冲（落地瞬间也能无缝起跳）。"""
        self.jump_buffer_timer = JUMP_BUFFER_TIME

    def trigger_boost(self) -> None:
        """踩上冲刺跳板：高弹起跳 + 冲刺加速。"""
        self.vz = BOOST_JUMP_VELOCITY
        self.jump_z = max(self.jump_z, 4.0)
        self.jumps_used = 1
        self.boost_timer = 1.35
        self.happy_timer = 0.95
        self.squash_x = 0.78
        self.squash_y = 1.28

    def take_damage(self) -> bool:
        """受到伤害，若处于无敌帧则忽略并返回 False。"""
        if self.invuln_timer > 0.0 or self.hp <= 0:
            return False
        self.hp -= 1
        self.invuln_timer = INVULN_DURATION
        self.hurt_timer = 0.65
        self.vz = max(self.vz, 380.0)
        self.squash_x = 1.22
        self.squash_y = 0.80
        return True

    def update(
        self,
        dt: float,
        move_left: bool,
        move_right: bool,
        scroll_speed: float,
    ) -> str | None:
        """
        推进一帧玩家物理。
        返回本帧触发的动作事件名（"jump" | "double_jump" | "land" | None）。
        """
        self.anim_time += dt
        if self.invuln_timer > 0.0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)
        if self.happy_timer > 0.0:
            self.happy_timer = max(0.0, self.happy_timer - dt)
        if self.hurt_timer > 0.0:
            self.hurt_timer = max(0.0, self.hurt_timer - dt)
        if self.boost_timer > 0.0:
            self.boost_timer = max(0.0, self.boost_timer - dt)

        # 1. 左右微调水平位置与速度倍率（左=刹车后仰，右=加速前倾，反向刹车更敏捷）
        horiz_dir = (1 if move_right else 0) - (1 if move_left else 0)
        if horiz_dir < 0:
            target_mult = BRAKE_SPEED_MULT
            target_tilt = -13.0
            accel = PLAYER_HORIZ_ACCEL * (2.6 if self.vx > 0.0 else 1.15)
            self.vx = max(-280.0, self.vx - accel * dt)
        elif horiz_dir > 0:
            target_mult = ACCEL_SPEED_MULT
            target_tilt = 15.0
            accel = PLAYER_HORIZ_ACCEL * (2.6 if self.vx < 0.0 else 1.15)
            self.vx = min(295.0, self.vx + accel * dt)
        else:
            target_mult = 1.0
            target_tilt = 3.0 if self.boost_timer <= 0 else 18.0
            # 松开左右键时柔和回弹向舒适巡航区，避免卡死在边界
            diff = PLAYER_DEFAULT_X - self.x
            if abs(diff) > 4.0:
                self.vx += max(-1.0, min(1.0, diff / 45.0)) * PLAYER_HORIZ_RETURN * dt
                self.vx *= max(0.0, 1.0 - 5.5 * dt)
            else:
                self.vx *= max(0.0, 1.0 - 10.0 * dt)

        if self.boost_timer > 0.0:
            target_mult = max(target_mult, 1.48)

        self.speed_mult += (target_mult - self.speed_mult) * min(1.0, dt * 8.5)
        self.x = max(PLAYER_MIN_X, min(PLAYER_MAX_X, self.x + self.vx * dt))
        if self.x <= PLAYER_MIN_X + 0.5 or self.x >= PLAYER_MAX_X - 0.5:
            self.vx *= 0.4

        # 2. 平滑切轨插值
        lane_diff = self.target_lane - self.lane_f
        self.lane_f += lane_diff * min(1.0, dt * 18.0)
        if abs(self.target_lane - self.lane_f) < 0.005:
            self.lane_f = float(self.target_lane)

        # 3. 跳跃（土狼时间 + 跳跃缓冲 + 二段跳）
        event_triggered: str | None = None
        was_grounded = self.is_grounded
        if was_grounded:
            self.coyote_timer = COYOTE_TIME
            self.jumps_used = 0
        else:
            self.coyote_timer = max(0.0, self.coyote_timer - dt)

        if self.jump_buffer_timer > 0.0:
            self.jump_buffer_timer = max(0.0, self.jump_buffer_timer - dt)
            if self.coyote_timer > 0.0 and self.jumps_used == 0:
                self.vz = JUMP_VELOCITY
                self.jump_z = max(self.jump_z, 2.0)
                self.jumps_used = 1
                self.coyote_timer = 0.0
                self.jump_buffer_timer = 0.0
                self.squash_x = 0.82
                self.squash_y = 1.24
                event_triggered = "jump"
            elif self.jumps_used < MAX_JUMPS:
                self.vz = DOUBLE_JUMP_VELOCITY
                self.jumps_used += 1
                self.jump_buffer_timer = 0.0
                self.squash_x = 0.80
                self.squash_y = 1.26
                event_triggered = "double_jump"

        # 垂直重力积分
        if self.jump_z > 0.0 or self.vz > 0.0:
            self.jump_z += self.vz * dt
            self.vz -= GRAVITY * dt
            if self.jump_z <= 0.0:
                self.jump_z = 0.0
                self.vz = 0.0
                self.jumps_used = 0
                self.squash_x = 1.20
                self.squash_y = 0.82
                if event_triggered is None:
                    event_triggered = "land"

        # 4. 独轮车旋转角 & 车身倾斜 & 挤压弹性回正
        effective_speed = scroll_speed * self.speed_mult
        self.wheel_angle = (self.wheel_angle + (effective_speed * dt) / WHEEL_RADIUS) % math.tau
        # 空中略微抬头
        air_tilt = -min(12.0, self.vz * 0.014) if not self.is_grounded else 0.0
        self.tilt_deg += ((target_tilt + air_tilt) - self.tilt_deg) * min(1.0, dt * 11.0)
        self.squash_x += (1.0 - self.squash_x) * min(1.0, dt * 13.0)
        self.squash_y += (1.0 - self.squash_y) * min(1.0, dt * 13.0)

        return event_triggered


def spawn_burst_particles(
    particles: list[Particle],
    x: float,
    y: float,
    color: tuple[int, int, int],
    count: int = 12,
    speed: float = 180.0,
    shape: str = "circle",
    rng: random.Random | None = None,
) -> None:
    r = rng or random
    for _ in range(count):
        ang = r.uniform(0.0, math.tau)
        spd = r.uniform(speed * 0.35, speed)
        life = r.uniform(0.28, 0.62)
        particles.append(
            Particle(
                x=x,
                y=y,
                vx=math.cos(ang) * spd,
                vy=math.sin(ang) * spd - 45.0,
                radius=r.uniform(3.0, 6.5),
                color=color,
                life=life,
                max_life=life,
                gravity=320.0 if shape != "star" else 120.0,
                shape=shape,
            )
        )
