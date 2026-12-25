"""v2.0 玩家 2D 平台跳跃物理实体、道具状态、金色残影与像素粒子特效。"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

from .config import (
    AIR_ACCEL,
    AIR_DRAG,
    COYOTE_TIME,
    DOUBLE_JUMP_VELOCITY,
    DROP_THROUGH_TIME,
    FAST_FALL_ACCEL,
    GRAVITY,
    GROUND_ACCEL,
    GROUND_FRICTION,
    INVULN_DURATION,
    JUMP_BUFFER_TIME,
    JUMP_CUT_MULT,
    JUMP_VELOCITY,
    MAX_FALL_SPEED,
    MAX_HP,
    MAX_JUMPS,
    MOVE_SPEED,
    PLAYER_H,
    PLAYER_W,
    SHIELD_BREAK_INVULN,
    SHIELD_DURATION,
    SPEED_BOOST_DURATION,
    SPEED_BOOST_MULT,
    SPEED_JUMP_MULT,
    SPRING_VELOCITY,
    WHEEL_RADIUS,
    WORLD_START_Y,
)
from .level import LevelData, Platform, QuestionBlock


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    size: int
    color: tuple[int, int, int]
    life: float
    max_life: float
    gravity: float = 340.0
    shape: str = "square"  # "square" | "confetti" | "ring"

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
    life: float = 1.05
    max_life: float = 1.05
    vy: float = -58.0

    def update(self, dt: float) -> bool:
        self.life -= dt
        self.y += self.vy * dt
        return self.life > 0.0


@dataclass
class Afterimage:
    x: float
    y: float
    wheel_angle: float
    anim_time: float
    facing_left: bool
    life: float = 0.24
    max_life: float = 0.24

    def update(self, dt: float) -> bool:
        self.life -= dt
        return self.life > 0.0


class Player:
    """骑乘像素独轮车的 2D 横版马里奥式平台跳跃玩家。"""

    def __init__(self, char_index: int = 0) -> None:
        self.char_index = char_index
        self.reset(140.0, WORLD_START_Y)

    def reset(self, spawn_x: float = 140.0, spawn_y: float = WORLD_START_Y) -> None:
        self.x = spawn_x
        self.y = spawn_y  # 底部中心 Y（接地点）
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1   # 1=右, -1=左

        self.on_ground = True
        self.standing_platform: Platform | None = None
        self.jumps_used = 0
        self.coyote_timer = COYOTE_TIME
        self.jump_buffer_timer = 0.0
        self.drop_through_timer = 0.0

        self.hp = MAX_HP
        self.invuln_timer = 0.0
        self.happy_timer = 0.0
        self.hurt_timer = 0.0

        self.speed_boost_timer = 0.0
        self.shield_timer = 0.0

        self.safe_x = spawn_x
        self.safe_y = spawn_y
        self.wheel_angle = 0.0
        self.anim_time = 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(
            int(self.x - PLAYER_W * 0.5),
            int(self.y - PLAYER_H),
            int(PLAYER_W),
            int(PLAYER_H),
        )

    @property
    def mood(self) -> str:
        if self.hurt_timer > 0.0:
            return "hurt"
        if self.happy_timer > 0.0:
            return "happy"
        return "normal"

    @property
    def has_speed_boost(self) -> bool:
        return self.speed_boost_timer > 0.0

    @property
    def has_shield(self) -> bool:
        return self.shield_timer > 0.0

    def request_jump(self) -> None:
        self.jump_buffer_timer = JUMP_BUFFER_TIME

    def release_jump(self) -> None:
        """松开跳跃键时收束上升速度，实现马里奥式可变跳跃高度。"""
        if self.vy < -180.0:
            self.vy *= JUMP_CUT_MULT

    def request_drop_through(self) -> bool:
        """站在单向薄平台上按下方向键时穿透下落。"""
        if self.on_ground and self.standing_platform is not None and self.standing_platform.is_oneway:
            self.drop_through_timer = DROP_THROUGH_TIME
            self.on_ground = False
            self.standing_platform = None
            self.y += 4.0
            self.vy = max(self.vy, 120.0)
            return True
        return False

    def activate_speed(self) -> None:
        self.speed_boost_timer = SPEED_BOOST_DURATION
        self.happy_timer = 0.75

    def activate_shield(self) -> None:
        self.shield_timer = SHIELD_DURATION
        self.happy_timer = 0.75

    def heal(self, amount: int = 1) -> bool:
        """回复生命（上限 MAX_HP=7），若已满血则返回 False。"""
        if self.hp >= MAX_HP:
            self.happy_timer = 0.65
            return False
        self.hp = min(MAX_HP, self.hp + amount)
        self.happy_timer = 0.75
        return True

    def take_damage(self, *, ignore_shield: bool = False) -> str:
        """
        结算受伤：
        - 若无敌帧或已阵亡 -> "ignored"
        - 若开启护盾且允许抵挡 -> 破盾并免伤，返回 "shielded"
        - 否则扣 1 爱心并开启无敌帧，返回 "damaged"
        """
        if self.invuln_timer > 0.0 or self.hp <= 0:
            return "ignored"
        if self.shield_timer > 0.0 and not ignore_shield:
            self.shield_timer = 0.0
            self.invuln_timer = SHIELD_BREAK_INVULN
            self.vy = min(self.vy, -240.0)
            return "shielded"
        self.hp -= 1
        self.invuln_timer = INVULN_DURATION
        self.hurt_timer = 0.65
        self.vy = -340.0
        return "damaged"

    def respawn_at_safe(self) -> None:
        self.x = self.safe_x
        self.y = self.safe_y
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = True
        self.standing_platform = None
        self.jumps_used = 0

    def update(
        self,
        dt: float,
        level: LevelData,
        *,
        move_left: bool,
        move_right: bool,
        hold_down: bool,
    ) -> tuple[list[str], list[QuestionBlock]]:
        """
        推进一帧马里奥式平台物理与碰撞。
        返回 (events, bumped_qblocks)。
        """
        events: list[str] = []
        bumped_blocks: list[QuestionBlock] = []

        self.anim_time += dt
        if self.invuln_timer > 0.0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)
        if self.happy_timer > 0.0:
            self.happy_timer = max(0.0, self.happy_timer - dt)
        if self.hurt_timer > 0.0:
            self.hurt_timer = max(0.0, self.hurt_timer - dt)
        if self.speed_boost_timer > 0.0:
            self.speed_boost_timer = max(0.0, self.speed_boost_timer - dt)
        if self.shield_timer > 0.0:
            self.shield_timer = max(0.0, self.shield_timer - dt)
        if self.drop_through_timer > 0.0:
            self.drop_through_timer = max(0.0, self.drop_through_timer - dt)

        # 跟随脚下移动平台平移
        if self.on_ground and self.standing_platform is not None:
            self.x += self.standing_platform.dx
            self.y += self.standing_platform.dy

        # 1. 水平移动加速度与摩擦力
        dir_x = (1 if move_right else 0) - (1 if move_left else 0)
        max_spd = MOVE_SPEED * (SPEED_BOOST_MULT if self.has_speed_boost else 1.0)
        if dir_x != 0:
            self.facing = dir_x
            accel = GROUND_ACCEL if self.on_ground else AIR_ACCEL
            if self.has_speed_boost:
                accel *= 1.3
            self.vx += dir_x * accel * dt
            if abs(self.vx) > max_spd:
                self.vx = math.copysign(max_spd, self.vx)
        else:
            drag = GROUND_FRICTION if self.on_ground else AIR_DRAG
            if abs(self.vx) <= drag * dt:
                self.vx = 0.0
            else:
                self.vx -= math.copysign(drag * dt, self.vx)

        # 2. 土狼时间与跳跃缓冲（含二段跳）
        if self.on_ground:
            self.coyote_timer = COYOTE_TIME
            self.jumps_used = 0
        else:
            self.coyote_timer = max(0.0, self.coyote_timer - dt)

        jump_mult = SPEED_JUMP_MULT if self.has_speed_boost else 1.0
        if self.jump_buffer_timer > 0.0:
            self.jump_buffer_timer = max(0.0, self.jump_buffer_timer - dt)
            if self.coyote_timer > 0.0 and self.jumps_used == 0:
                self.vy = JUMP_VELOCITY * jump_mult
                self.on_ground = False
                self.standing_platform = None
                self.jumps_used = 1
                self.coyote_timer = 0.0
                self.jump_buffer_timer = 0.0
                events.append("jump")
            elif self.jumps_used < MAX_JUMPS:
                self.vy = DOUBLE_JUMP_VELOCITY * jump_mult
                self.on_ground = False
                self.standing_platform = None
                self.jumps_used += 1
                self.jump_buffer_timer = 0.0
                events.append("double_jump")

        # 3. 重力与空中快降
        gravity = GRAVITY + (FAST_FALL_ACCEL if (hold_down and not self.on_ground and self.vy > -60.0) else 0.0)
        self.vy = min(MAX_FALL_SPEED, self.vy + gravity * dt)

        # 4. 水平位移与实心砖块/问号块碰撞
        self.x += self.vx * dt
        self.x = max(PLAYER_W * 0.5, min(level.world_width - PLAYER_W * 0.5, self.x))
        p_rect = self.rect
        solids = [p.rect for p in level.platforms if not p.is_oneway] + [qb.rect for qb in level.qblocks]
        for s_rect in solids:
            if p_rect.colliderect(s_rect):
                if self.vx > 0:
                    self.x = s_rect.left - PLAYER_W * 0.5
                    self.vx = 0.0
                elif self.vx < 0:
                    self.x = s_rect.right + PLAYER_W * 0.5
                    self.vx = 0.0
                p_rect = self.rect

        # 5. 垂直位移与平台着陆 / 问号块顶撞
        was_grounded = self.on_ground
        prev_bottom = self.y
        prev_top = self.y - PLAYER_H
        self.y += self.vy * dt
        self.on_ground = False
        self.standing_platform = None
        p_rect = self.rect

        if self.vy >= 0.0:
            for plat in level.platforms:
                pr = plat.rect
                if not p_rect.colliderect(pr):
                    continue
                if plat.is_oneway:
                    if self.drop_through_timer > 0.0:
                        continue
                    if prev_bottom <= pr.top + 14.0:
                        self.y = float(pr.top)
                        self.vy = 0.0
                        self.on_ground = True
                        self.standing_platform = plat
                        p_rect = self.rect
                elif prev_bottom <= pr.top + 20.0:
                    self.y = float(pr.top)
                    self.vy = 0.0
                    self.on_ground = True
                    self.standing_platform = plat
                    p_rect = self.rect
            for qb in level.qblocks:
                qr = qb.rect
                if p_rect.colliderect(qr) and prev_bottom <= qr.top + 18.0:
                    self.y = float(qr.top)
                    self.vy = 0.0
                    self.on_ground = True
                    self.standing_platform = None
                    p_rect = self.rect
        else:
            # 向上顶撞实心平台与 ? 问号砖块
            for plat in level.platforms:
                if plat.is_oneway:
                    continue
                pr = plat.rect
                if p_rect.colliderect(pr) and prev_top >= pr.bottom - 18.0:
                    self.y = float(pr.bottom) + PLAYER_H
                    self.vy = 40.0
                    p_rect = self.rect
            for qb in level.qblocks:
                qr = qb.rect
                if p_rect.colliderect(qr) and prev_top >= qr.bottom - 20.0:
                    self.y = float(qr.bottom) + PLAYER_H
                    self.vy = 55.0
                    p_rect = self.rect
                    bumped_blocks.append(qb)
                    events.append("block_bump")

        if self.on_ground and not was_grounded:
            events.append("land")

        # 记录最近一次安全静止实体平台作为公平坠落复活点
        if (
            self.on_ground
            and self.standing_platform is not None
            and self.standing_platform.kind in ("ground", "brick", "stone")
        ):
            margin = 28.0
            sx = max(self.standing_platform.x + margin, min(self.standing_platform.x + self.standing_platform.w - margin, self.x))
            # 确保复活点不直接压在尖刺上
            safe_rect = pygame.Rect(int(sx - 20), int(self.y - 40), 40, 40)
            on_spike = any(h.kind == "spike" and safe_rect.colliderect(h.hitbox()) for h in level.hazards)
            if not on_spike:
                self.safe_x = sx
                self.safe_y = self.y

        # 6. 弹跳弹簧触发
        p_rect = self.rect
        for sp in level.springs:
            if p_rect.colliderect(sp.rect) and self.vy >= -40.0:
                sp.trigger()
                self.vy = SPRING_VELOCITY
                self.on_ground = False
                self.standing_platform = None
                self.jumps_used = 1
                self.happy_timer = 0.6
                events.append("spring")
                break

        # 7. 跌入深渊检测（触发公平回档）
        pit_limit = max(self.safe_y + 380.0, WORLD_START_Y + 280.0)
        if self.y > pit_limit:
            events.append("fall_pit")

        # 8. 独轮车滚轮转动角
        if abs(self.vx) > 5.0:
            self.wheel_angle = (self.wheel_angle + (self.vx * dt) / WHEEL_RADIUS) % math.tau
        elif not self.on_ground:
            self.wheel_angle = (self.wheel_angle + self.facing * 2.5 * dt) % math.tau

        return events, bumped_blocks


def spawn_pixel_particles(
    particles: list[Particle],
    x: float,
    y: float,
    color: tuple[int, int, int],
    count: int = 10,
    speed: float = 175.0,
    shape: str = "square",
    rng: random.Random | None = None,
) -> None:
    r = rng or random
    for _ in range(count):
        ang = r.uniform(0.0, math.tau)
        spd = r.uniform(speed * 0.35, speed)
        life = r.uniform(0.28, 0.65)
        particles.append(
            Particle(
                x=x,
                y=y,
                vx=math.cos(ang) * spd,
                vy=math.sin(ang) * spd - 65.0,
                size=r.choice((4, 6, 8)),
                color=color,
                life=life,
                max_life=life,
                gravity=340.0 if shape != "ring" else 0.0,
                shape=shape,
            )
        )
