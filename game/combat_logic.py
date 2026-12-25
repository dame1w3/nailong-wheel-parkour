"""v3.1 战斗逻辑模块：5角色专属技能弹道、10把专属武器拔出/切换/各流派攻击、冰冻减速与哥布林结算。"""

from __future__ import annotations

import math

from .characters import CHARACTERS
from .combat import WEAPONS, Fireball, Goblin, WeaponPickup
from .config import (
    COIN_GOLD,
    CORAL_RED,
    GOBLIN_ELITE_SCORE,
    GOBLIN_GREEN,
    GOBLIN_KILL_SCORE,
    GOLD_ACCENT,
    ICE_BLUE,
    SHIELD_CYAN,
    STOMP_BOUNCE_VY,
    WEAPON_PICKUP_SCORE,
)
from .entities import FloatingText, Particle, spawn_pixel_particles
from .level import Coin

_STYLE_SFX = {
    "slash": "weapon_slash",
    "whip": "attack_whip",
    "thrust": "attack_thrust",
    "cleave": "attack_cleave",
    "twin": "attack_twin",
    "slam": "attack_slam",
}


def cast_fireball(engine) -> Fireball | None:
    """按 J 释放当前角色的专属技能弹道（5 角色各有独立速度/数量/伤害/冷却/特效）。"""
    p = engine.player
    if not p.can_cast_fireball():
        return None
    skill = p.skill_spec
    p.trigger_fireball_cooldown(skill.cooldown)

    spawned: list[Fireball] = []
    if skill.projectile_count == 2:
        # 奶蛙「双连潮汐水泡」：上下微小角度散射两颗弹跳水泡
        configs = ((-44.0, -155.0, 0.96), (-28.0, -32.0, 1.05))
    elif skill.id == "star_shuriken":
        configs = ((-38.0, 0.0, 1.0),)
    elif skill.id == "frost_carrot":
        configs = ((-38.0, -28.0, 1.0),)
    elif skill.id == "dragon_fireball":
        configs = ((-40.0, -68.0, 1.0),)
    else:
        configs = ((-38.0, -82.0, 1.0),)

    for y_off, vy_init, spd_mult in configs:
        fb = Fireball(
            x=p.x + p.facing * 22.0,
            y=p.y + y_off,
            facing=p.facing,
            vx=float(p.facing) * skill.speed * spd_mult,
            vy=vy_init,
            life=skill.life,
            max_life=skill.life,
            max_bounces=skill.max_bounces,
            skill_id=skill.id,
            damage=skill.damage,
            gravity=skill.gravity,
            bounce_vy=skill.bounce_vy,
            radius=skill.radius,
            blast_radius=skill.blast_radius,
            chill_duration=skill.chill_duration,
            color=skill.color,
            accent=skill.accent,
        )
        engine.fireballs.append(fb)
        spawned.append(fb)

    engine.sound.play(skill.sfx_name)
    first = spawned[0]
    spawn_pixel_particles(engine.particles, first.x, first.y, skill.color, count=7, speed=135.0, rng=engine.rng)
    if skill.id == "dragon_fireball":
        engine.trigger_shake(0.08, 3.0)
    return first


def toggle_or_cycle_weapon(engine) -> tuple[str, bool]:
    """按 K 拿出/收起或循环切换当前角色的专属武器，并给出清晰浮字提示。"""
    p = engine.player
    wid, drawn = p.toggle_or_cycle_weapon()
    spec = WEAPONS[wid]
    engine.sound.play("weapon_draw")
    if drawn:
        label = f"手持：{spec.name}!" if len(p.weapons) == 1 else f"切换：{spec.name}!"
        engine.floating_texts.append(FloatingText(label, p.x, p.y - 78.0, spec.color))
        spawn_pixel_particles(engine.particles, p.x + p.facing * 18, p.y - 38, spec.accent, count=6, speed=110.0, rng=engine.rng)
    else:
        engine.floating_texts.append(FloatingText(f"收起 {spec.name}", p.x, p.y - 78.0, (220, 224, 232)))
    return wid, drawn


def execute_weapon_attack(engine) -> str:
    """按 L 使用手中已拔出专属武器攻击；未拔出时提示先按 K 拿出武器。"""
    p = engine.player
    res = p.start_weapon_attack()
    if res == "not_drawn":
        engine.sound.play("ui_select")
        engine.floating_texts.append(FloatingText("先按 K 拿出武器!", p.x, p.y - 80.0, GOLD_ACCENT))
        return res
    if res == "ok":
        spec = WEAPONS[p.equipped_weapon_id]
        engine.sound.play(_STYLE_SFX.get(spec.style, "weapon_slash"))
        sx = p.x + p.facing * (spec.reach * 0.58)
        sy = p.y - 38.0
        spawn_pixel_particles(engine.particles, sx, sy, spec.color, count=9, speed=175.0, rng=engine.rng)
        if spec.extra_effect in ("fire_burst", "frost_slam", "splash_wave", "double_gold"):
            engine.particles.append(Particle(sx, sy, 0.0, 0.0, 16, spec.accent, 0.22, 0.22, 0.0, "ring"))
        if spec.extra_effect == "star_trail":
            spawn_pixel_particles(engine.particles, sx, sy - 6.0, spec.accent, count=7, speed=195.0, shape="confetti", rng=engine.rng)
        if spec.extra_effect == "frost_slam":
            engine.trigger_shake(0.12, 5.0)
        resolve_melee_hits(engine)
    return res


def spawn_weapon_pickup(engine, x: float, y: float, weapon_id: str = "") -> WeaponPickup:
    """从 ? 问号砖生成当前角色的专属升级武器掉落道具。"""
    char = CHARACTERS[engine.player.char_index % len(CHARACTERS)]
    wid = weapon_id if weapon_id in WEAPONS else char.upgraded_weapon_id
    spec = WEAPONS[wid]
    wp = WeaponPickup(x=x, y=y, weapon_id=wid, bob_phase=engine.time)
    engine.level.weapon_pickups.append(wp)
    engine.sound.play("powerup_spawn")
    spawn_pixel_particles(engine.particles, x, y, spec.color, count=15, speed=200.0, rng=engine.rng)
    engine.floating_texts.append(FloatingText(f"专属武器：{spec.name}!", x, y - 26.0, spec.color))
    engine.banner_text = f"顶出专属升级武器：{spec.name}！拾取后按 L 攻击！"
    engine.banner_timer = 2.5
    return wp


def defeat_goblin(engine, goblin: Goblin, *, via: str) -> None:
    """结算击败哥布林：加分、掉落 1~2 枚可拾取像素金币、烟雾粒子与音效。"""
    engine.goblins_defeated += 1
    pts = GOBLIN_ELITE_SCORE if goblin.tier == "elite" else GOBLIN_KILL_SCORE
    engine.score += pts
    if via != "stomp":
        engine.sound.play("goblin_defeat")

    spawn_pixel_particles(engine.particles, goblin.x, goblin.y - 22.0, GOBLIN_GREEN, count=12, speed=180.0, rng=engine.rng)
    spawn_pixel_particles(engine.particles, goblin.x, goblin.y - 26.0, (238, 236, 224), count=8, speed=120.0, rng=engine.rng)
    tag = f"+{pts} 精英击败!" if goblin.tier == "elite" else f"+{pts} 击败!"
    engine.floating_texts.append(FloatingText(tag, goblin.x, goblin.y - 54.0, GOLD_ACCENT))

    drop_count = 2 if goblin.tier == "elite" else engine.rng.choice((1, 2))
    for i in range(drop_count):
        ox = (i - (drop_count - 1) * 0.5) * 26.0
        engine.level.coins.append(Coin(x=goblin.x + ox, y=goblin.y - 34.0, bob_phase=engine.time + i * 0.6))


def resolve_melee_hits(engine) -> None:
    """判定玩家近战挥砍命中哥布林与劈碎敌方石弹。"""
    p = engine.player
    slash = p.active_slash
    if slash is None:
        return
    spec = WEAPONS[slash.weapon_id]
    hit_rect = slash.hitbox(p.x, p.y)

    for gob in engine.level.goblins:
        if not gob.alive or id(gob) in slash.hit_ids:
            continue
        if hit_rect.colliderect(gob.rect):
            slash.hit_ids.add(id(gob))
            if spec.chill_duration > 0.0:
                gob.apply_chill(spec.chill_duration)
            res = gob.take_hit(spec.damage, slash.facing, spec.knockback)
            spawn_pixel_particles(engine.particles, gob.x, gob.y - 24.0, spec.color, count=11, speed=195.0, rng=engine.rng)
            if spec.extra_effect == "frost_slam":
                spawn_pixel_particles(engine.particles, gob.x, gob.y - 28.0, ICE_BLUE, count=10, speed=210.0, rng=engine.rng)
            elif spec.extra_effect == "fire_burst":
                spawn_pixel_particles(engine.particles, gob.x, gob.y - 26.0, spec.accent, count=10, speed=205.0, rng=engine.rng)
            if res == "dead":
                defeat_goblin(engine, gob, via="weapon")
            else:
                engine.sound.play("goblin_hit")
                suffix = " 冰霜!" if spec.chill_duration > 0.0 else ""
                engine.floating_texts.append(FloatingText(f"-{spec.damage}{suffix}", gob.x, gob.y - 52.0, spec.accent))

    for proj in engine.enemy_projectiles:
        if proj.alive and hit_rect.colliderect(proj.rect):
            proj.alive = False
            engine.score += 50
            engine.sound.play("shield_block")
            spawn_pixel_particles(engine.particles, proj.x, proj.y, spec.accent, count=10, speed=190.0, rng=engine.rng)
            engine.floating_texts.append(FloatingText("劈碎石弹 +50!", proj.x, proj.y - 20.0, spec.accent))


def _apply_skill_explosion(engine, fb: Fireball, direct_hit_gob: Goblin | None) -> None:
    """结算技能弹道爆炸特效、范围溅射与冰霜减速。"""
    engine.sound.play("fireball_hit")
    p_count = 16 if fb.skill_id == "dragon_fireball" else 10
    spawn_pixel_particles(engine.particles, fb.x, fb.y, fb.color, count=p_count, speed=185.0, rng=engine.rng)
    spawn_pixel_particles(engine.particles, fb.x, fb.y, fb.accent, count=6, speed=145.0, rng=engine.rng)
    if fb.blast_radius >= 36.0:
        ring_sz = 22 if fb.skill_id == "dragon_fireball" else 14
        engine.particles.append(Particle(fb.x, fb.y, 0.0, 0.0, ring_sz, fb.color, 0.25, 0.25, 0.0, "ring"))
        if fb.skill_id == "dragon_fireball":
            engine.trigger_shake(0.12, 5.5)

    if fb.blast_radius > 0.0:
        for gob in engine.level.goblins:
            if not gob.alive or gob is direct_hit_gob:
                continue
            dist = math.hypot(gob.x - fb.x, (gob.y - gob.height * 0.5) - fb.y)
            if dist <= fb.blast_radius:
                if fb.chill_duration > 0.0:
                    gob.apply_chill(fb.chill_duration)
                kb = -1 if gob.x < fb.x else 1
                res = gob.take_hit(1, kb, 195.0)
                if res == "dead":
                    defeat_goblin(engine, gob, via="fireball")
                else:
                    engine.floating_texts.append(FloatingText("-1 溅射!", gob.x, gob.y - 52.0, fb.accent))


def update_combat(engine, dt: float) -> bool:
    """推进角色技能弹道、武器拾取、近战挥砍、炮台弹丸与哥布林巡逻/碰撞。玩家阵亡返回 True。"""
    p = engine.player
    p_rect = p.rect

    # 1. 更新玩家技能投射物与命中哥布林
    for fb in engine.fireballs:
        exploded = fb.update(dt, engine.level.platforms, engine.level.qblocks, engine.level.world_width)
        if fb.alive and engine.rng.random() < 0.55:
            engine.particles.append(Particle(fb.x, fb.y, -fb.vx * 0.12, -22.0, 5, fb.color, 0.18, 0.18, 50.0))
        direct_gob: Goblin | None = None
        if fb.alive:
            fb_rect = fb.rect
            for gob in engine.level.goblins:
                if gob.alive and fb_rect.colliderect(gob.rect):
                    fb.alive = False
                    exploded = True
                    direct_gob = gob
                    if fb.chill_duration > 0.0:
                        gob.apply_chill(fb.chill_duration)
                    res = gob.take_hit(fb.damage, fb.facing, 235.0 if fb.damage >= 2 else 210.0)
                    if res == "dead":
                        defeat_goblin(engine, gob, via="fireball")
                    else:
                        engine.sound.play("goblin_hit")
                        lbl = f"-{fb.damage} 冰冻!" if fb.chill_duration > 0.0 else f"-{fb.damage}!"
                        engine.floating_texts.append(FloatingText(lbl, gob.x, gob.y - 52.0, fb.color))
                    break
        if exploded:
            _apply_skill_explosion(engine, fb, direct_gob)
    engine.fireballs = [fb for fb in engine.fireballs if fb.alive]

    # 2. 更新武器掉落拾取
    for wp in engine.level.weapon_pickups:
        if wp.collected:
            continue
        wp.update(dt)
        if p_rect.colliderect(wp.rect):
            wp.collected = True
            spec = WEAPONS[wp.weapon_id]
            p.unlock_weapon(wp.weapon_id)
            engine.score += WEAPON_PICKUP_SCORE
            engine.sound.play("weapon_pickup")
            spawn_pixel_particles(engine.particles, wp.x, wp.y, spec.color, count=16, speed=210.0, rng=engine.rng)
            engine.floating_texts.append(FloatingText(f"获得专属武器：{spec.name}！", wp.x, wp.y - 28.0, spec.color))
            engine.banner_text = f"获得专属武器：{spec.name}！按 L 挥舞攻击，按 K 切换武器！"
            engine.banner_timer = 2.6
    engine.level.weapon_pickups = [wp for wp in engine.level.weapon_pickups if not wp.collected]

    # 3. 持续判定近战挥砍帧
    resolve_melee_hits(engine)

    # 4. 更新炮台石弹与玩家碰撞
    for proj in engine.enemy_projectiles:
        proj.update(dt, engine.level.platforms, engine.level.world_width)
        if proj.alive and p_rect.colliderect(proj.rect):
            proj.alive = False
            kb = -1 if proj.vx < 0 else 1
            if _apply_player_hit(engine, knockback_dir=kb):
                return True
    engine.enemy_projectiles = [pr for pr in engine.enemy_projectiles if pr.alive]

    # 5. 更新哥布林巡逻与踩头/侧撞判定
    solid_rects = [pl.rect for pl in engine.level.platforms if pl.is_solid_now and not pl.is_oneway]
    for gob in engine.level.goblins:
        if not gob.alive:
            continue
        gob.update(dt, solid_rects)
        g_rect = gob.rect
        if not p_rect.colliderect(g_rect):
            continue

        stomp_threshold = gob.y - gob.height * 0.42
        if p.vy > 0.0 and p.prev_y <= stomp_threshold + 12.0:
            p.vy = STOMP_BOUNCE_VY
            p.y = float(g_rect.top) - 2.0
            p.on_ground = False
            p.standing_platform = None
            p.jumps_used = 1
            p.happy_timer = 0.55
            engine.sound.play("stomp")
            engine.trigger_shake(0.10, 4.0)
            res = gob.take_hit(1, p.facing, 120.0)
            if res == "dead":
                defeat_goblin(engine, gob, via="stomp")
            else:
                spawn_pixel_particles(engine.particles, gob.x, gob.y - 36.0, COIN_GOLD, count=9, speed=150.0, rng=engine.rng)
                engine.floating_texts.append(FloatingText("踩踏 -1!", gob.x, gob.y - 54.0, COIN_GOLD))
            p_rect = p.rect
        else:
            kb = -1 if p.x < gob.x else 1
            if _apply_player_hit(engine, knockback_dir=kb):
                return True
    return False


def _apply_player_hit(engine, *, knockback_dir: int = 0) -> bool:
    """统一结算护盾抵挡与受伤扣心；血量归零时返回 True。"""
    p = engine.player
    res = p.take_damage(knockback_dir=knockback_dir)
    if res == "shielded":
        engine.sound.play("shield_block")
        engine.trigger_shake(0.14, 6.0)
        spawn_pixel_particles(engine.particles, p.x, p.y - 34.0, SHIELD_CYAN, count=16, speed=220.0, rng=engine.rng)
        engine.floating_texts.append(FloatingText("护盾抵挡!", p.x, p.y - 74.0, SHIELD_CYAN))
    elif res == "damaged":
        engine.sound.play("hit")
        engine.trigger_shake(0.26, 10.0)
        spawn_pixel_particles(engine.particles, p.x, p.y - 30.0, CORAL_RED, count=15, speed=210.0, rng=engine.rng)
        engine.floating_texts.append(FloatingText("-1 爱心!", p.x, p.y - 74.0, CORAL_RED))
        if p.hp <= 0:
            return True
    return False
