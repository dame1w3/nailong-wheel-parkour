"""v3.0 战斗实体：像素武器库、火球投射物、近战挥砍、炮台石弹与三阶段哥布林小怪。"""

from __future__ import annotations

from dataclasses import dataclass, field

import pygame

from .config import (
    FIRE_ORANGE,
    FIREBALL_BOUNCE_VY,
    FIREBALL_GRAVITY,
    FIREBALL_SPEED,
    ICE_BLUE,
    THUNDER_YELLOW,
)


@dataclass(frozen=True)
class WeaponSpec:
    id: str
    name: str
    damage: int
    reach: float
    height: float
    cooldown: float
    swing_duration: float
    knockback: float
    style: str  # "slash" | "cleave" | "thrust"
    color: tuple[int, int, int]
    accent: tuple[int, int, int]


WEAPONS: dict[str, WeaponSpec] = {
    "hero_sword": WeaponSpec(
        id="hero_sword",
        name="勇者铁剑",
        damage=1,
        reach=58.0,
        height=46.0,
        cooldown=0.26,
        swing_duration=0.19,
        knockback=240.0,
        style="slash",
        color=(228, 238, 250),
        accent=(146, 198, 255),
    ),
    "flame_greatsword": WeaponSpec(
        id="flame_greatsword",
        name="烈焰大剑",
        damage=2,
        reach=78.0,
        height=56.0,
        cooldown=0.33,
        swing_duration=0.23,
        knockback=310.0,
        style="slash",
        color=FIRE_ORANGE,
        accent=(255, 224, 88),
    ),
    "frost_axe": WeaponSpec(
        id="frost_axe",
        name="冰霜战斧",
        damage=2,
        reach=68.0,
        height=58.0,
        cooldown=0.35,
        swing_duration=0.24,
        knockback=390.0,
        style="cleave",
        color=ICE_BLUE,
        accent=(232, 250, 255),
    ),
    "thunder_spear": WeaponSpec(
        id="thunder_spear",
        name="雷霆长矛",
        damage=2,
        reach=98.0,
        height=36.0,
        cooldown=0.29,
        swing_duration=0.20,
        knockback=280.0,
        style="thrust",
        color=THUNDER_YELLOW,
        accent=(106, 242, 255),
    ),
}

DROP_WEAPON_IDS: tuple[str, ...] = ("flame_greatsword", "frost_axe", "thunder_spear")


@dataclass
class WeaponPickup:
    x: float
    y: float
    weapon_id: str
    vx: float = 0.0
    vy: float = -185.0
    collected: bool = False
    bob_phase: float = 0.0
    age: float = 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - 22), int(self.y - 22), 44, 44)

    def update(self, dt: float) -> None:
        self.age += dt
        if self.age < 0.36:
            self.x += self.vx * dt
            self.y += self.vy * dt
            self.vy += 640.0 * dt


@dataclass
class Fireball:
    x: float
    y: float
    facing: int = 1
    vx: float = 0.0
    vy: float = -75.0
    life: float = 1.75
    max_life: float = 1.75
    bounces: int = 0
    max_bounces: int = 4
    alive: bool = True
    anim_time: float = 0.0

    def __post_init__(self) -> None:
        if self.vx == 0.0:
            self.vx = float(self.facing) * FIREBALL_SPEED

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - 11), int(self.y - 11), 22, 22)

    def update(self, dt: float, platforms: list, qblocks: list, world_width: float) -> bool:
        """推进火球弹跳与墙体碰撞；若发生爆炸返回 True。"""
        if not self.alive:
            return False
        self.anim_time += dt
        self.life -= dt
        if self.life <= 0.0:
            self.alive = False
            return True

        prev_y = self.y
        self.vy = min(560.0, self.vy + FIREBALL_GRAVITY * dt)
        self.x += self.vx * dt
        if self.x < 8.0 or self.x > world_width - 8.0:
            self.alive = False
            return True

        f_rect = self.rect
        # 水平撞击实心墙或问号块爆炸
        for plat in platforms:
            if not plat.is_solid_now or plat.is_oneway:
                continue
            if f_rect.colliderect(plat.rect):
                self.alive = False
                return True
        for qb in qblocks:
            if f_rect.colliderect(qb.rect):
                self.alive = False
                return True

        # 垂直下落与马里奥式地面弹跳
        self.y += self.vy * dt
        f_rect = self.rect
        if self.vy > 0.0:
            for plat in platforms:
                if not plat.is_solid_now:
                    continue
                pr = plat.rect
                if f_rect.colliderect(pr) and prev_y <= pr.top + 14.0:
                    self.y = float(pr.top) - 11.0
                    self.vy = FIREBALL_BOUNCE_VY
                    self.bounces += 1
                    if self.bounces > self.max_bounces:
                        self.alive = False
                        return True
                    break
            for qb in qblocks:
                qr = qb.rect
                if f_rect.colliderect(qr) and prev_y <= qr.top + 14.0:
                    self.y = float(qr.top) - 11.0
                    self.vy = FIREBALL_BOUNCE_VY
                    self.bounces += 1
                    break
        return False


@dataclass
class MeleeSlash:
    weapon_id: str
    facing: int
    timer: float
    duration: float
    hit_ids: set[int] = field(default_factory=set)

    @property
    def progress(self) -> float:
        return max(0.0, min(1.0, 1.0 - self.timer / max(0.001, self.duration)))

    def hitbox(self, player_x: float, player_y: float) -> pygame.Rect:
        spec = WEAPONS[self.weapon_id]
        w = int(spec.reach)
        h = int(spec.height)
        top = int(player_y - 54.0 - (h - 40) * 0.4)
        if self.facing >= 0:
            return pygame.Rect(int(player_x + 4), top, w, h)
        return pygame.Rect(int(player_x - 4 - w), top, w, h)


@dataclass
class EnemyProjectile:
    x: float
    y: float
    vx: float
    vy: float = 0.0
    radius: int = 11
    life: float = 3.6
    alive: bool = True
    kind: str = "stone_ball"

    @property
    def rect(self) -> pygame.Rect:
        r = self.radius
        return pygame.Rect(int(self.x - r), int(self.y - r), r * 2, r * 2)

    def update(self, dt: float, platforms: list, world_width: float) -> None:
        if not self.alive:
            return
        self.life -= dt
        if self.life <= 0.0:
            self.alive = False
            return
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.x < -32.0 or self.x > world_width + 32.0:
            self.alive = False
            return
        r = self.rect
        for plat in platforms:
            if not plat.is_solid_now or plat.is_oneway:
                continue
            if r.colliderect(plat.rect):
                self.alive = False
                return


@dataclass
class Goblin:
    x: float
    y: float  # 底部站立 Y
    patrol_left: float
    patrol_right: float
    tier: str = "forest"  # "forest" (0-35m) | "ruin" (35-70m) | "elite" (70-100m)
    facing: int = -1
    hp: int = 1
    max_hp: int = 1
    speed: float = 78.0
    alive: bool = True
    hurt_timer: float = 0.0
    anim_time: float = 0.0
    knockback_vx: float = 0.0

    def __post_init__(self) -> None:
        if self.tier == "elite":
            self.max_hp = max(self.max_hp, 2)
            self.hp = self.max_hp
            self.speed = max(self.speed, 108.0)
        elif self.tier == "ruin":
            self.speed = max(self.speed, 94.0)

    @property
    def width(self) -> int:
        return 38 if self.tier == "elite" else 34

    @property
    def height(self) -> int:
        return 46 if self.tier == "elite" else 42

    @property
    def rect(self) -> pygame.Rect:
        w, h = self.width, self.height
        return pygame.Rect(int(self.x - w * 0.5), int(self.y - h), w, h)

    def take_hit(self, damage: int = 1, knockback_dir: int = 1, knockback_speed: float = 210.0) -> str:
        if not self.alive:
            return "ignored"
        self.hp -= max(1, damage)
        self.hurt_timer = 0.24
        self.knockback_vx = float(knockback_dir) * knockback_speed
        if self.hp <= 0:
            self.alive = False
            return "dead"
        return "hurt"

    def update(self, dt: float, solid_rects: list[pygame.Rect]) -> None:
        if not self.alive:
            return
        self.anim_time += dt
        if self.hurt_timer > 0.0:
            self.hurt_timer = max(0.0, self.hurt_timer - dt)

        # 击退衰减 + 平台巡逻
        if abs(self.knockback_vx) > 8.0:
            self.x += self.knockback_vx * dt
            self.knockback_vx *= max(0.0, 1.0 - dt * 9.0)
        else:
            self.knockback_vx = 0.0
            self.x += self.facing * self.speed * dt

        # 到达平台边缘自动折返，永不掉下平台
        if self.x <= self.patrol_left:
            self.x = self.patrol_left
            self.facing = 1
        elif self.x >= self.patrol_right:
            self.x = self.patrol_right
            self.facing = -1

        # 撞到实心砖块时自动折返
        g_rect = self.rect
        for sr in solid_rects:
            if sr.bottom <= self.y - 4 and g_rect.colliderect(sr):
                if self.facing > 0:
                    self.x = sr.left - self.width * 0.5 - 1.0
                    self.facing = -1
                else:
                    self.x = sr.right + self.width * 0.5 + 1.0
                    self.facing = 1
                break
