"""v3.0 战斗逻辑模块：火球术、武器拔出/切换/挥砍、弹丸格挡与哥布林踩头/击杀结算。"""

from __future__ import annotations

import pygame

from .combat import WEAPONS, Fireball, Goblin, WeaponPickup
from .config import (
    COIN_GOLD,
    CORAL_RED,
    FIRE_ORANGE,
    GOBLIN_ELITE_SCORE,
    GOBLIN_GREEN,
    GOBLIN_KILL_SCORE,
    GOLD_ACCENT,
    SHIELD_CYAN,
    STOMP_BOUNCE_VY,
    WEAPON_PICKUP_SCORE,
)
from .entities import FloatingText, Particle, spawn_pixel_particles
from .level import Coin


def cast_fireball(engine) -> Fireball | None:
    """按 J 释放火球术（朝角色当前面向发射，带短冷却与火星特效）。"""
    p = engine.player
    if not p.can_cast_fireball():
        return None
    p.trigger_fireball_cooldown()
    fb = Fireball(x=p.x + p.facing * 20.0, y=p.y - 38.0, facing=p.facing)
    engine.fireballs.append(fb)
    engine.sound.play("fireball")
    spawn_pixel_particles(engine.particles, fb.x, fb.y, FIRE_ORANGE, count=6, speed=125.0, rng=engine.rng)
    return fb


def toggle_or_cycle_weapon(engine) -> tuple[str, bool]:
    """按 K 拿出/收起或循环切换武器，并给出清晰浮字提示。"""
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
    """按 L 使用手中已拔出武器攻击；未拔出时提示先按 K 拿出武器。"""
    p = engine.player
    res = p.start_weapon_attack()
    if res == "not_drawn":
        engine.sound.play("ui_select")
        engine.floating_texts.append(FloatingText("先按 K 拿出武器!", p.x, p.y - 80.0, GOLD_ACCENT))
        return res
    if res == "ok":
        spec = WEAPONS[p.equipped_weapon_id]
        engine.sound.play("weapon_slash")
        sx = p.x + p.facing * (spec.reach * 0.55)
        sy = p.y - 38.0
        spawn_pixel_particles(engine.particles, sx, sy, spec.color, count=8, speed=165.0, rng=engine.rng)
        resolve_melee_hits(engine)
    return res


def spawn_weapon_pickup(engine, x: float, y: float, weapon_id: str) -> WeaponPickup:
    """从 ? 问号砖生成武器掉落道具。"""
    wid = weapon_id if weapon_id in WEAPONS else "flame_greatsword"
    spec = WEAPONS[wid]
    wp = WeaponPickup(x=x, y=y, weapon_id=wid, bob_phase=engine.time)
    engine.level.weapon_pickups.append(wp)
    engine.sound.play("powerup_spawn")
    spawn_pixel_particles(engine.particles, x, y, spec.color, count=14, speed=195.0, rng=engine.rng)
    engine.banner_text = f"顶出神兵武器：{spec.name}！拾取后按 L 攻击！"
    engine.banner_timer = 2.4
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

    # 掉落 1~2 枚像素金币（助推 10 金币刷强化道具槽）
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
            res = gob.take_hit(spec.damage, slash.facing, spec.knockback)
            spawn_pixel_particles(engine.particles, gob.x, gob.y - 24.0, spec.color, count=10, speed=185.0, rng=engine.rng)
            if res == "dead":
                defeat_goblin(engine, gob, via="weapon")
            else:
                engine.sound.play("goblin_hit")
                engine.floating_texts.append(FloatingText(f"-{spec.damage}", gob.x, gob.y - 52.0, spec.accent))

    # 挥砍可以劈碎飞来的石弹/炮弹！
    for proj in engine.enemy_projectiles:
        if proj.alive and hit_rect.colliderect(proj.rect):
            proj.alive = False
            engine.score += 50
            engine.sound.play("shield_block")
            spawn_pixel_particles(engine.particles, proj.x, proj.y, spec.accent, count=10, speed=190.0, rng=engine.rng)
            engine.floating_texts.append(FloatingText("劈碎石弹 +50!", proj.x, proj.y - 20.0, spec.accent))


def update_combat(engine, dt: float) -> bool:
    """推进火球、武器拾取、近战挥砍、炮台弹丸与哥布林巡逻/碰撞。玩家阵亡返回 True。"""
    p = engine.player
    p_rect = p.rect

    # 1. 更新玩家火球与火球命中哥布林
    for fb in engine.fireballs:
        exploded = fb.update(dt, engine.level.platforms, engine.level.qblocks, engine.level.world_width)
        if fb.alive and engine.rng.random() < 0.55:
            engine.particles.append(Particle(fb.x, fb.y, -fb.vx * 0.12, -25.0, 5, FIRE_ORANGE, 0.18, 0.18, 60.0))
        if fb.alive:
            fb_rect = fb.rect
            for gob in engine.level.goblins:
                if gob.alive and fb_rect.colliderect(gob.rect):
                    fb.alive = False
                    exploded = True
                    res = gob.take_hit(1, fb.facing, 210.0)
                    if res == "dead":
                        defeat_goblin(engine, gob, via="fireball")
                    else:
                        engine.sound.play("goblin_hit")
                        engine.floating_texts.append(FloatingText("-1 火球!", gob.x, gob.y - 52.0, FIRE_ORANGE))
                    break
        if exploded:
            engine.sound.play("fireball_hit")
            spawn_pixel_particles(engine.particles, fb.x, fb.y, FIRE_ORANGE, count=10, speed=170.0, rng=engine.rng)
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
            engine.floating_texts.append(FloatingText(f"装备 {spec.name}!", wp.x, wp.y - 26.0, spec.color))
            engine.banner_text = f"已装备【{spec.name}】！按 L 挥舞攻击，按 K 切换武器！"
            engine.banner_timer = 2.4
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

        # 马里奥式踩头判定：玩家下落且上一帧脚底位于哥布林上半身之上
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
