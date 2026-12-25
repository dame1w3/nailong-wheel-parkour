"""v3.1 战斗实体：5 角色专属技能与 10 把专属像素武器、多样化技能弹道、近战挥砍与哥布林。"""

from __future__ import annotations

from dataclasses import dataclass, field

import pygame

from .config import (
    FIRE_ORANGE,
    FIREBALL_BOUNCE_VY,
    FIREBALL_GRAVITY,
    FIREBALL_SPEED,
    GOLD_ACCENT,
    ICE_BLUE,
    SHIELD_CYAN,
)


@dataclass(frozen=True)
class SkillSpec:
    id: str
    name: str
    short_desc: str
    damage: int
    speed: float
    cooldown: float
    projectile_count: int
    gravity: float
    bounce_vy: float
    max_bounces: int
    radius: int
    life: float
    blast_radius: float
    chill_duration: float
    color: tuple[int, int, int]
    accent: tuple[int, int, int]
    sfx_name: str


SKILLS: dict[str, SkillSpec] = {
    "cheese_ball": SkillSpec(
        id="cheese_ball",
        name="爆裂芝士球",
        short_desc="高速弹跳金黄芝士火球，落地爆裂火花",
        damage=1,
        speed=590.0,
        cooldown=0.28,
        projectile_count=1,
        gravity=940.0,
        bounce_vy=-280.0,
        max_bounces=4,
        radius=11,
        life=1.7,
        blast_radius=36.0,
        chill_duration=0.0,
        color=(255, 212, 62),
        accent=(255, 246, 176),
        sfx_name="skill_cheese",
    ),
    "tidal_bubbles": SkillSpec(
        id="tidal_bubbles",
        name="双连潮汐水泡",
        short_desc="双发弹跳碧蓝水泡散射，命中水花飞溅",
        damage=1,
        speed=500.0,
        cooldown=0.38,
        projectile_count=2,
        gravity=740.0,
        bounce_vy=-260.0,
        max_bounces=5,
        radius=11,
        life=1.9,
        blast_radius=24.0,
        chill_duration=0.0,
        color=(72, 218, 255),
        accent=(224, 252, 255),
        sfx_name="skill_bubble",
    ),
    "dragon_fireball": SkillSpec(
        id="dragon_fireball",
        name="炽炎龙息火球",
        short_desc="巨型赤炎龙息火球，2伤大范围烈焰爆破",
        damage=2,
        speed=510.0,
        cooldown=0.45,
        projectile_count=1,
        gravity=880.0,
        bounce_vy=-255.0,
        max_bounces=3,
        radius=16,
        life=1.85,
        blast_radius=76.0,
        chill_duration=0.0,
        color=(248, 72, 34),
        accent=(255, 218, 74),
        sfx_name="skill_dragon",
    ),
    "star_shuriken": SkillSpec(
        id="star_shuriken",
        name="疾风星光镖",
        short_desc="超高速直线粉金星光手里剑，极短冷却",
        damage=1,
        speed=770.0,
        cooldown=0.19,
        projectile_count=1,
        gravity=0.0,
        bounce_vy=0.0,
        max_bounces=0,
        radius=11,
        life=1.3,
        blast_radius=0.0,
        chill_duration=0.0,
        color=(255, 132, 194),
        accent=(255, 232, 118),
        sfx_name="skill_shuriken",
    ),
    "frost_carrot": SkillSpec(
        id="frost_carrot",
        name="极寒胡萝卜飞弹",
        short_desc="冰霜胡萝卜飞弹，减速冻结并迸发冰晶",
        damage=1,
        speed=620.0,
        cooldown=0.33,
        projectile_count=1,
        gravity=160.0,
        bounce_vy=0.0,
        max_bounces=0,
        radius=12,
        life=1.65,
        blast_radius=44.0,
        chill_duration=2.6,
        color=(112, 224, 255),
        accent=(255, 152, 68),
        sfx_name="skill_frost",
    ),
}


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
    style: str  # "slash" | "whip" | "thrust" | "cleave" | "twin" | "slam"
    color: tuple[int, int, int]
    accent: tuple[int, int, int]
    owner_id: str = ""
    upgraded: bool = False
    chill_duration: float = 0.0
    extra_effect: str = ""  # "" | "double_gold" | "splash_wave" | "fire_burst" | "star_trail" | "frost_slam"


WEAPONS: dict[str, WeaponSpec] = {
    # 1. 奶鼠专属
    "cheese_dagger": WeaponSpec(
        id="cheese_dagger",
        name="奶酪短剑",
        damage=1,
        reach=58.0,
        height=46.0,
        cooldown=0.22,
        swing_duration=0.17,
        knockback=230.0,
        style="slash",
        color=(255, 220, 82),
        accent=(255, 250, 192),
        owner_id="naishu",
        upgraded=False,
    ),
    "golden_cheese_blade": WeaponSpec(
        id="golden_cheese_blade",
        name="黄金芝士圣剑",
        damage=2,
        reach=84.0,
        height=58.0,
        cooldown=0.24,
        swing_duration=0.20,
        knockback=305.0,
        style="slash",
        color=GOLD_ACCENT,
        accent=(255, 255, 218),
        owner_id="naishu",
        upgraded=True,
        extra_effect="double_gold",
    ),
    # 2. 奶蛙专属
    "lotus_whip": WeaponSpec(
        id="lotus_whip",
        name="荷叶长鞭",
        damage=1,
        reach=86.0,
        height=38.0,
        cooldown=0.26,
        swing_duration=0.20,
        knockback=245.0,
        style="whip",
        color=(84, 218, 128),
        accent=(188, 255, 198),
        owner_id="naiwa",
        upgraded=False,
    ),
    "jade_trident": WeaponSpec(
        id="jade_trident",
        name="碧玉三叉戟",
        damage=2,
        reach=108.0,
        height=42.0,
        cooldown=0.27,
        swing_duration=0.21,
        knockback=300.0,
        style="thrust",
        color=SHIELD_CYAN,
        accent=(126, 248, 192),
        owner_id="naiwa",
        upgraded=True,
        extra_effect="splash_wave",
    ),
    # 3. 奶龙专属
    "dragonbone_broadsword": WeaponSpec(
        id="dragonbone_broadsword",
        name="龙骨阔剑",
        damage=1,
        reach=68.0,
        height=52.0,
        cooldown=0.28,
        swing_duration=0.21,
        knockback=280.0,
        style="cleave",
        color=(244, 224, 178),
        accent=(255, 172, 74),
        owner_id="nailong",
        upgraded=False,
    ),
    "flame_dragon_greatsword": WeaponSpec(
        id="flame_dragon_greatsword",
        name="烈焰龙牙大剑",
        damage=2,
        reach=90.0,
        height=64.0,
        cooldown=0.31,
        swing_duration=0.24,
        knockback=340.0,
        style="cleave",
        color=FIRE_ORANGE,
        accent=(255, 228, 92),
        owner_id="nailong",
        upgraded=True,
        extra_effect="fire_burst",
    ),
    # 4. 奶猫专属
    "cat_claw_daggers": WeaponSpec(
        id="cat_claw_daggers",
        name="猫爪双刃",
        damage=1,
        reach=56.0,
        height=46.0,
        cooldown=0.18,
        swing_duration=0.14,
        knockback=205.0,
        style="twin",
        color=(255, 168, 198),
        accent=(255, 240, 212),
        owner_id="naimao",
        upgraded=False,
    ),
    "moonlight_twin_scythes": WeaponSpec(
        id="moonlight_twin_scythes",
        name="月光双镰",
        damage=2,
        reach=78.0,
        height=56.0,
        cooldown=0.20,
        swing_duration=0.17,
        knockback=270.0,
        style="twin",
        color=(255, 122, 196),
        accent=(255, 232, 122),
        owner_id="naimao",
        upgraded=True,
        extra_effect="star_trail",
    ),
    # 5. 奶兔专属
    "carrot_mallet": WeaponSpec(
        id="carrot_mallet",
        name="胡萝卜木槌",
        damage=1,
        reach=64.0,
        height=52.0,
        cooldown=0.29,
        swing_duration=0.22,
        knockback=350.0,
        style="slam",
        color=(255, 146, 56),
        accent=(116, 224, 118),
        owner_id="naitu",
        upgraded=False,
    ),
    "starfrost_carrot_hammer": WeaponSpec(
        id="starfrost_carrot_hammer",
        name="星霜胡萝卜巨锤",
        damage=2,
        reach=86.0,
        height=64.0,
        cooldown=0.33,
        swing_duration=0.25,
        knockback=450.0,
        style="slam",
        color=ICE_BLUE,
        accent=(255, 188, 108),
        owner_id="naitu",
        upgraded=True,
        chill_duration=2.5,
        extra_effect="frost_slam",
    ),
}

DROP_WEAPON_IDS: tuple[str, ...] = (
    "golden_cheese_blade",
    "jade_trident",
    "flame_dragon_greatsword",
    "moonlight_twin_scythes",
    "starfrost_carrot_hammer",
)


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
    """角色 J 技能投射物（兼容 5 角色专属弹道、弹跳/直线、冰冻与范围爆破）。"""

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
    skill_id: str = "cheese_ball"
    damage: int = 1
    gravity: float = FIREBALL_GRAVITY
    bounce_vy: float = FIREBALL_BOUNCE_VY
    radius: int = 11
    blast_radius: float = 0.0
    chill_duration: float = 0.0
    color: tuple[int, int, int] = FIRE_ORANGE
    accent: tuple[int, int, int] = GOLD_ACCENT

    def __post_init__(self) -> None:
        if self.vx == 0.0:
            self.vx = float(self.facing) * FIREBALL_SPEED

    @property
    def rect(self) -> pygame.Rect:
        r = self.radius
        return pygame.Rect(int(self.x - r), int(self.y - r), r * 2, r * 2)

    def update(self, dt: float, platforms: list, qblocks: list, world_width: float) -> bool:
        """推进技能弹道、弹跳与墙体碰撞；若发生爆炸/消失返回 True。"""
        if not self.alive:
            return False
        self.anim_time += dt
        self.life -= dt
        if self.life <= 0.0:
            self.alive = False
            return True

        prev_y = self.y
        if self.gravity > 0.0:
            self.vy = min(560.0, self.vy + self.gravity * dt)
        self.x += self.vx * dt
        if self.x < 8.0 or self.x > world_width - 8.0:
            self.alive = False
            return True

        f_rect = self.rect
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

        self.y += self.vy * dt
        f_rect = self.rect
        if self.vy > 0.0:
            for plat in platforms:
                if not plat.is_solid_now:
                    continue
                pr = plat.rect
                if f_rect.colliderect(pr) and prev_y <= pr.top + 16.0:
                    if self.max_bounces <= 0:
                        self.alive = False
                        return True
                    self.y = float(pr.top) - float(self.radius)
                    self.vy = self.bounce_vy
                    self.bounces += 1
                    if self.bounces > self.max_bounces:
                        self.alive = False
                        return True
                    break
            for qb in qblocks:
                qr = qb.rect
                if f_rect.colliderect(qr) and prev_y <= qr.top + 16.0:
                    if self.max_bounces <= 0:
                        self.alive = False
                        return True
                    self.y = float(qr.top) - float(self.radius)
                    self.vy = self.bounce_vy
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
    y: float
    patrol_left: float
    patrol_right: float
    tier: str = "forest"
    facing: int = -1
    hp: int = 1
    max_hp: int = 1
    speed: float = 78.0
    alive: bool = True
    hurt_timer: float = 0.0
    chill_timer: float = 0.0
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

    def apply_chill(self, duration: float) -> None:
        if duration > 0.0:
            self.chill_timer = max(self.chill_timer, duration)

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
        if self.chill_timer > 0.0:
            self.chill_timer = max(0.0, self.chill_timer - dt)

        spd = self.speed * (0.45 if self.chill_timer > 0.0 else 1.0)
        if abs(self.knockback_vx) > 8.0:
            self.x += self.knockback_vx * dt
            self.knockback_vx *= max(0.0, 1.0 - dt * 9.0)
        else:
            self.knockback_vx = 0.0
            self.x += self.facing * spd * dt

        if self.x <= self.patrol_left:
            self.x = self.patrol_left
            self.facing = 1
        elif self.x >= self.patrol_right:
            self.x = self.patrol_right
            self.facing = -1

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
