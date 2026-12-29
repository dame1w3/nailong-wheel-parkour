"""v3.0 玩家 2D 平台跳跃与空中转体回跳物理实体、武器战斗状态、金色残影与像素粒子特效。"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

from .characters import CHARACTERS
from .combat import SKILLS, WEAPONS, MeleeSlash, SkillSpec
from .config import (
    AIR_ACCEL,
    AIR_DRAG,
    AIR_TURN_ACCEL,
    APEX_GRAVITY_MULT,
    APEX_VY_THRESHOLD,
    COYOTE_TIME,
    DOUBLE_JUMP_VELOCITY,
    DROP_THROUGH_TIME,
    FALL_GRAVITY_MULT,
    FAST_FALL_ACCEL,
    FIREBALL_COOLDOWN,
    GRAVITY,
    GROUND_ACCEL,
    GROUND_FRICTION,
    GROUND_TURN_ACCEL,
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
    """骑乘像素独轮车的 2D 动作平台跳跃主角（支持空中转体回跳、火球术与多武器战斗）。"""

    def __init__(self, char_index: int = 0) -> None:
        self.char_index = char_index
        self.reset(140.0, WORLD_START_Y)

    def reset(
        self,
        spawn_x: float = 140.0,
        spawn_y: float = WORLD_START_Y,
        *,
        keep_weapons: bool = False,
        keep_hp: int | None = None,
    ) -> None:
        spec = CHARACTERS[self.char_index % len(CHARACTERS)]
        starter_id = spec.starter_weapon_id
        if keep_weapons and hasattr(self, "weapons"):
            valid_saved = [w for w in self.weapons if w in WEAPONS]
            saved_weapons = valid_saved if valid_saved else [starter_id]
        else:
            saved_weapons = [starter_id]
        saved_idx = self.equipped_weapon_idx if keep_weapons and hasattr(self, "equipped_weapon_idx") else 0
        saved_drawn = self.weapon_drawn if keep_weapons and hasattr(self, "weapon_drawn") else False

        self.x = spawn_x
        self.y = spawn_y
        self.prev_y = spawn_y
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1  # 1=右, -1=左

        self.on_ground = True
        self.standing_platform: Platform | None = None
        self.jumps_used = 0
        self.coyote_timer = COYOTE_TIME
        self.jump_buffer_timer = 0.0
        self.drop_through_timer = 0.0
        self.flip_timer = 0.0

        self.hp = MAX_HP if keep_hp is None else max(1, min(MAX_HP, keep_hp))
        self.invuln_timer = 0.0
        self.happy_timer = 0.0
        self.hurt_timer = 0.0

        self.speed_boost_timer = 0.0
        self.shield_timer = 0.0

        # v3.0 战斗技能与武器背包（自带勇者铁剑，按 K 立即拔出！）
        self.fireball_cooldown = 0.0
        self.weapons: list[str] = saved_weapons
        self.equipped_weapon_idx = saved_idx % max(1, len(self.weapons))
        self.weapon_drawn = saved_drawn
        self.attack_cooldown = 0.0
        self.active_slash: MeleeSlash | None = None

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
    def equipped_weapon_id(self) -> str:
        return self.weapons[self.equipped_weapon_idx % len(self.weapons)]

    @property
    def skill_spec(self) -> SkillSpec:
        char = CHARACTERS[self.char_index % len(CHARACTERS)]
        return SKILLS[char.skill_id]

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
        """松开跳跃键时收束上升速度，实现马里奥/蔚蓝级可变跳跃高度。"""
        if self.vy < -180.0:
            self.vy *= JUMP_CUT_MULT

    def request_drop_through(self) -> bool:
        if self.on_ground and self.standing_platform is not None and self.standing_platform.is_oneway:
            self.drop_through_timer = DROP_THROUGH_TIME
            self.on_ground = False
            self.standing_platform = None
            self.y += 4.0
            self.vy = max(self.vy, 120.0)
            return True
        return False

    def unlock_weapon(self, weapon_id: str) -> bool:
        """解锁或切换至拾取的新武器，并自动拔出拿在手中。"""
        if weapon_id not in WEAPONS:
            return False
        is_new = weapon_id not in self.weapons
        if is_new:
            self.weapons.append(weapon_id)
        self.equipped_weapon_idx = self.weapons.index(weapon_id)
        self.weapon_drawn = True
        self.happy_timer = 0.7
        return is_new

    def toggle_or_cycle_weapon(self) -> tuple[str, bool]:
        """
        按 K 拿出/切换武器：
        - 若只有 1 把武器（勇者铁剑）：在拔出/收起间切换；
        - 若拥有多把武器：未拔出时先拔出，已拔出时循环切换至下一把并保持手持！
        """
        if len(self.weapons) <= 1:
            self.weapon_drawn = not self.weapon_drawn
        elif not self.weapon_drawn:
            self.weapon_drawn = True
        else:
            self.equipped_weapon_idx = (self.equipped_weapon_idx + 1) % len(self.weapons)
            self.weapon_drawn = True
        return self.equipped_weapon_id, self.weapon_drawn

    def can_cast_fireball(self) -> bool:
        return self.fireball_cooldown <= 0.0

    def trigger_fireball_cooldown(self, cooldown: float | None = None) -> None:
        self.fireball_cooldown = self.skill_spec.cooldown if cooldown is None else cooldown

    def start_weapon_attack(self) -> str:
        """按 L 使用手中已拔出武器攻击。返回 'not_drawn' | 'cooldown' | 'ok'。"""
        if not self.weapon_drawn:
            return "not_drawn"
        if self.attack_cooldown > 0.0:
            return "cooldown"
        wid = self.equipped_weapon_id
        spec = WEAPONS[wid]
        self.attack_cooldown = spec.cooldown
        self.active_slash = MeleeSlash(
            weapon_id=wid,
            facing=self.facing,
            timer=spec.swing_duration,
            duration=spec.swing_duration,
        )
        return "ok"

    def activate_speed(self) -> None:
        self.speed_boost_timer = SPEED_BOOST_DURATION
        self.happy_timer = 0.75

    def activate_shield(self) -> None:
        self.shield_timer = SHIELD_DURATION
        self.happy_timer = 0.75

    def heal(self, amount: int = 1) -> bool:
        if self.hp >= MAX_HP:
            self.happy_timer = 0.65
            return False
        self.hp = min(MAX_HP, self.hp + amount)
        self.happy_timer = 0.75
        return True

    def take_damage(self, *, ignore_shield: bool = False, knockback_dir: int = 0) -> str:
        if self.invuln_timer > 0.0 or self.hp <= 0:
            return "ignored"
        if self.shield_timer > 0.0 and not ignore_shield:
            self.shield_timer = 0.0
            self.invuln_timer = SHIELD_BREAK_INVULN
            self.vy = min(self.vy, -240.0)
            if knockback_dir != 0:
                self.vx = float(knockback_dir) * 220.0
            return "shielded"
        self.hp -= 1
        self.invuln_timer = INVULN_DURATION
        self.hurt_timer = 0.65
        self.vy = -340.0
        if knockback_dir != 0:
            self.vx = float(knockback_dir) * 250.0
        return "damaged"

    def respawn_at_safe(self) -> None:
        self.x = self.safe_x
        self.y = self.safe_y
        self.prev_y = self.safe_y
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
        events: list[str] = []
        bumped_blocks: list[QuestionBlock] = []

        self.prev_y = self.y
        self.anim_time += dt
        for attr in (
            "invuln_timer",
            "happy_timer",
            "hurt_timer",
            "speed_boost_timer",
            "shield_timer",
            "drop_through_timer",
            "fireball_cooldown",
            "attack_cooldown",
            "flip_timer",
        ):
            val = getattr(self, attr)
            if val > 0.0:
                setattr(self, attr, max(0.0, val - dt))

        if self.active_slash is not None:
            self.active_slash.timer -= dt
            if self.active_slash.timer <= 0.0:
                self.active_slash = None

        # 跟随脚下移动平台平移（上下移动平台锁紧上表面避免浮点/取整错位导致误弹飞；碎裂坍塌则立刻悬空）
        if self.on_ground and self.standing_platform is not None:
            if not self.standing_platform.is_solid_now:
                self.on_ground = False
                self.standing_platform = None
            else:
                self.x += self.standing_platform.dx
                if self.standing_platform.dy != 0.0 and abs(self.y - self.standing_platform.rect.top) <= 24.0:
                    self.y = float(self.standing_platform.rect.top)
                else:
                    self.y += self.standing_platform.dy

        # 1. 水平移动 + 强力空中转体回跳控制
        dir_x = (1 if move_right else 0) - (1 if move_left else 0)
        max_spd = MOVE_SPEED * (SPEED_BOOST_MULT if self.has_speed_boost else 1.0)
        if dir_x != 0:
            self.facing = dir_x
            reversing = (self.vx * dir_x) < -10.0
            if self.on_ground:
                accel = GROUND_TURN_ACCEL if reversing else GROUND_ACCEL
            else:
                accel = AIR_TURN_ACCEL if reversing else AIR_ACCEL
            if self.has_speed_boost:
                accel *= 1.25
            self.vx += dir_x * accel * dt
            if abs(self.vx) > max_spd:
                self.vx = math.copysign(max_spd, self.vx)
        else:
            drag = GROUND_FRICTION if self.on_ground else AIR_DRAG
            if abs(self.vx) <= drag * dt:
                self.vx = 0.0
            else:
                self.vx -= math.copysign(drag * dt, self.vx)

        # 2. 慷慨土狼时间、跳跃缓冲与定向空中回跳二段跳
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
                if dir_x != 0:
                    self.facing = dir_x
                    # 空中反向回跳瞬间反转水平速度，轻松跳回平台！
                    if self.vx * dir_x <= 0.0:
                        self.vx = dir_x * max(abs(self.vx) * 0.72, max_spd * 0.86)
                    else:
                        self.vx = dir_x * max(abs(self.vx), max_spd * 0.78)
                self.flip_timer = 0.28
                self.on_ground = False
                self.standing_platform = None
                self.jumps_used += 1
                self.jump_buffer_timer = 0.0
                events.append("double_jump")

        # 3. 顶点轻盈滞空 + 利落下落重力 + 空中快降
        if hold_down and not self.on_ground and self.vy > -60.0:
            gravity = GRAVITY + FAST_FALL_ACCEL
        elif not self.on_ground and abs(self.vy) < APEX_VY_THRESHOLD:
            gravity = GRAVITY * APEX_GRAVITY_MULT
        elif not self.on_ground and self.vy > 0.0:
            gravity = GRAVITY * FALL_GRAVITY_MULT
        else:
            gravity = GRAVITY
        self.vy = min(MAX_FALL_SPEED, self.vy + gravity * dt)

        # 4. 水平位移与实心砖块/问号块碰撞
        # 所有浮空/抬升阶梯平台均不执行侧面阻挡；对地面与问号块也严格忽略脚下/同高接缝与脚部 22px 边缘宽容，
        # 并采用定向入墙判定，彻底杜绝跳上台阶后向后弹回或左右移动卡死！
        ledge_top_forgiveness = 22.0
        half_w = PLAYER_W * 0.5
        prev_x = self.x
        prev_bottom = self.y
        prev_top = self.y - PLAYER_H
        prev_standing = self.standing_platform
        was_grounded = self.on_ground

        self.x += self.vx * dt
        self.x = max(half_w, min(level.world_width - half_w, self.x))
        p_rect = self.rect

        for plat in level.platforms:
            if not plat.is_solid_now or plat.is_passthrough_ledge or plat is prev_standing:
                continue
            s_rect = plat.rect
            if s_rect.top >= prev_bottom - 4.0:
                continue
            if not p_rect.colliderect(s_rect):
                continue
            if self.y <= s_rect.top + ledge_top_forgiveness:
                if self.vy >= 0.0:
                    self.y = float(s_rect.top)
                    self.vy = 0.0
                    self.on_ground = True
                    self.standing_platform = plat
                    p_rect = self.rect
                continue
            if self.vx > 0.0 and prev_x + half_w <= s_rect.left + 8.0:
                self.x = s_rect.left - half_w
                self.vx = 0.0
                p_rect = self.rect
            elif self.vx < 0.0 and prev_x - half_w >= s_rect.right - 8.0:
                self.x = s_rect.right + half_w
                self.vx = 0.0
                p_rect = self.rect

        # 问号砖块保留底部顶撞出奖励与顶部平稳站立，不做空中侧面急停阻挡，确保跳上问号砖拾取武器丝滑不卡顿

        # 5. 垂直位移与平台着陆 / 碎裂砖触发 / 问号块顶撞
        self.y += self.vy * dt
        self.on_ground = False
        self.standing_platform = None
        p_rect = self.rect

        if self.vy >= 0.0:
            land_probe = p_rect.copy()
            land_probe.height += 1
            for plat in level.platforms:
                if not plat.is_solid_now:
                    continue
                pr = plat.rect
                if not land_probe.colliderect(pr):
                    continue
                if plat.is_oneway and self.drop_through_timer > 0.0:
                    continue
                upward_lift = max(0.0, -plat.dy)
                tol = (20.0 if plat.is_oneway else 24.0) + upward_lift
                if prev_bottom <= pr.top + tol:
                    self.y = float(pr.top)
                    self.vy = 0.0
                    self.on_ground = True
                    self.standing_platform = plat
                    if plat.kind == "crumble" and plat.trigger_crumble():
                        events.append("crumble_start")
                    p_rect = self.rect
                    land_probe = p_rect.copy()
                    land_probe.height += 1
            for qb in level.qblocks:
                qr = qb.rect
                if land_probe.colliderect(qr) and prev_bottom <= qr.top + 22.0:
                    self.y = float(qr.top)
                    self.vy = 0.0
                    self.on_ground = True
                    self.standing_platform = None
                    p_rect = self.rect
                    land_probe = p_rect.copy()
                    land_probe.height += 1
        else:
            for plat in level.platforms:
                if not plat.is_solid_now or plat.is_passthrough_ledge:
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

        # 记录安全复活点（排除碎裂砖、移动平台、尖刺/喷火口）
        if (
            self.on_ground
            and self.standing_platform is not None
            and self.standing_platform.kind in ("ground", "brick", "stone")
        ):
            margin = 28.0
            sx = max(self.standing_platform.x + margin, min(self.standing_platform.x + self.standing_platform.w - margin, self.x))
            safe_rect = pygame.Rect(int(sx - 20), int(self.y - 40), 40, 40)
            unsafe = any(h.kind in ("spike", "flame_jet") and safe_rect.colliderect(h.hitbox()) for h in level.hazards)
            if not unsafe:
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

        # 7. 跌入深渊检测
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
