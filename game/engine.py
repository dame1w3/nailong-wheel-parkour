"""v3.0 核心游戏引擎：10 关无缝递进、动作战斗状态机、Rage-Synth 多轨音乐与无头冒烟验证。"""

from __future__ import annotations

import os
import random
import tempfile
from pathlib import Path

import pygame

from .audio import SoundManager
from .characters import CHARACTERS
from .combat import EnemyProjectile, Fireball
from .combat_logic import (
    _apply_player_hit,
    cast_fireball,
    execute_weapon_attack,
    spawn_weapon_pickup,
    toggle_or_cycle_weapon,
    update_combat,
)
from .config import (
    COIN_GOLD,
    COIN_SCORE,
    COINS_PER_POWERUP,
    CORAL_RED,
    FIRE_ORANGE,
    FPS,
    GOLD_ACCENT,
    HEAL_FULL_BONUS_SCORE,
    MAX_ALTITUDE,
    MAX_HP,
    MINT_GREEN,
    POWERUP_PICKUP_SCORE,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SHIELD_CYAN,
    SPEED_AMBER,
    WINDOW_TITLE,
    altitude_from_y,
)
from .entities import Afterimage, FloatingText, Particle, Player, spawn_pixel_particles
from .leaderboard import LeaderboardManager
from .level import LevelData, PowerUpItem, build_level
from .renderer import GameRenderer
from .themes import TOTAL_LEVELS, get_level_theme

POWERUP_LABELS = {"speed": "[加速] 极速道具", "heal": "[加血] 爱心补给", "shield": "[护盾] 能量护盾"}

_DIGIT_TO_LEVEL = {
    pygame.K_1: 1, pygame.K_2: 2, pygame.K_3: 3, pygame.K_4: 4, pygame.K_5: 5,
    pygame.K_6: 6, pygame.K_7: 7, pygame.K_8: 8, pygame.K_9: 9, pygame.K_0: 10,
}


class GameEngine:
    """v3.0 完整动作平台攀登游戏状态机，支持桌面端与无头自动化测试。"""

    def __init__(
        self,
        *,
        sound_enabled: bool = True,
        seed: int | None = None,
        leaderboard_path: str | Path | None = None,
    ) -> None:
        self.rng = random.Random(seed)
        self.sound = SoundManager(enabled=sound_enabled)
        self.renderer = GameRenderer()
        self.leaderboard = LeaderboardManager(path=leaderboard_path)

        # TITLE | CHAR_SELECT | LEADERBOARD | PLAYING | PAUSED | STAGE_CLEAR | VICTORY | GAME_OVER
        self.state = "TITLE"
        self._return_state = "TITLE"
        self.menu_index = 0
        self.selected_char_index = 0
        self.selected_level = 1
        self.current_level = 1

        self.level: LevelData = build_level(1)
        self.player = Player(char_index=0)
        self.cam_x = 0.0
        self.cam_y = -SCREEN_HEIGHT * 0.65

        self.time = 0.0
        self.run_time = 0.0
        self.altitude = 0.0
        self.max_altitude = 0.0
        self.score = 0
        self.coins = 0
        self.coin_gauge = 0
        self.goblins_defeated = 0
        self.stage_clear_heal = 0

        self.banner_text = ""
        self.banner_timer = 0.0
        self.last_rank: int | None = None
        self.last_is_new_record = False
        self._run_recorded = False

        self.particles: list[Particle] = []
        self.floating_texts: list[FloatingText] = []
        self.afterimages: list[Afterimage] = []
        self.fireballs: list[Fireball] = []
        self.enemy_projectiles: list[EnemyProjectile] = []
        self._afterimage_accum = 0.0
        self._dust_accum = 0.0
        self.shake_timer = 0.0
        self.shake_intensity = 0.0

        self.held_left = False
        self.held_right = False
        self.held_down = False
        self.running = True

    def start_run(
        self,
        char_index: int | None = None,
        level_num: int | None = None,
        *,
        continue_progress: bool = False,
    ) -> None:
        if char_index is not None:
            self.selected_char_index = char_index % len(CHARACTERS)
        target_lvl = level_num if level_num is not None else self.selected_level
        self.current_level = max(1, min(TOTAL_LEVELS, target_lvl))
        self.level = build_level(self.current_level)
        theme = get_level_theme(self.current_level)

        if continue_progress:
            new_hp = min(MAX_HP, self.player.hp + 2)
            self.stage_clear_heal = max(0, new_hp - self.player.hp)
            self.player.char_index = self.selected_char_index
            self.player.reset(self.level.spawn_x, self.level.spawn_y, keep_weapons=True, keep_hp=new_hp)
        else:
            self.player = Player(char_index=self.selected_char_index)
            self.player.reset(self.level.spawn_x, self.level.spawn_y)
            self.run_time = 0.0
            self.score = 0
            self.coins = 0
            self.coin_gauge = 0
            self.goblins_defeated = 0
            self.stage_clear_heal = 0
            self.last_rank = None
            self.last_is_new_record = False
            self._run_recorded = False

        self.cam_x = max(0.0, self.player.x - SCREEN_WIDTH * 0.34)
        self.cam_y = self.player.y - SCREEN_HEIGHT * 0.66
        self.altitude = 0.0
        self.max_altitude = 0.0
        self.banner_text = f"第 {self.current_level}/{TOTAL_LEVELS} 关 · {theme.name} — 冲向 100m 旗杆！"
        self.banner_timer = 2.6

        self.particles.clear()
        self.floating_texts.clear()
        self.afterimages.clear()
        self.fireballs.clear()
        self.enemy_projectiles.clear()
        self.shake_timer = 0.0
        self.held_left = False
        self.held_right = False
        self.held_down = False
        self.state = "PLAYING"
        self.sound.start_bgm(theme.bgm_id)

    def advance_to_next_level(self) -> None:
        if self.current_level < TOTAL_LEVELS:
            self.start_run(self.selected_char_index, self.current_level + 1, continue_progress=True)
        else:
            self._finish_run(victory=True)

    def trigger_shake(self, duration: float, intensity: float) -> None:
        self.shake_timer = max(self.shake_timer, duration)
        self.shake_intensity = max(self.shake_intensity, intensity)

    def shake_offset(self) -> tuple[int, int]:
        if self.shake_timer <= 0.0:
            return (0, 0)
        mag = int(self.shake_intensity * min(1.0, self.shake_timer * 4.5))
        if mag <= 0:
            return (0, 0)
        return (self.rng.randint(-mag, mag), self.rng.randint(-mag, mag))

    def open_leaderboard(self, return_to: str | None = None) -> None:
        self._return_state = return_to or self.state
        self.leaderboard.load()
        self.state = "LEADERBOARD"
        self.sound.play("ui_select")

    def handle_keydown(self, key: int) -> None:
        if key == pygame.K_m:
            self.sound.toggle_mute()
            return
        if key == pygame.K_n:
            _, name = self.sound.next_bgm_track()
            self.banner_text = f"♪ BGM 切换：{name}"
            self.banner_timer = 1.6
            return

        if self.state == "TITLE":
            if key in (pygame.K_UP, pygame.K_w):
                self.menu_index = (self.menu_index - 1) % 3
                self.sound.play("ui_select")
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.menu_index = (self.menu_index + 1) % 3
                self.sound.play("ui_select")
            elif key == pygame.K_l:
                self.open_leaderboard("TITLE")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self.sound.play("ui_confirm")
                if self.menu_index == 0:
                    self.state = "CHAR_SELECT"
                elif self.menu_index == 1:
                    self.open_leaderboard("TITLE")
                else:
                    self.running = False
            elif key == pygame.K_ESCAPE:
                self.running = False
            return

        if self.state == "LEADERBOARD":
            if key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE, pygame.K_l):
                self.state = self._return_state
                self.sound.play("ui_select")
            return

        if self.state == "CHAR_SELECT":
            if key in (pygame.K_LEFT, pygame.K_a):
                self.selected_char_index = (self.selected_char_index - 1) % len(CHARACTERS)
                self.sound.play("ui_select")
            elif key in (pygame.K_RIGHT, pygame.K_d):
                self.selected_char_index = (self.selected_char_index + 1) % len(CHARACTERS)
                self.sound.play("ui_select")
            elif key in (pygame.K_q, pygame.K_UP, pygame.K_w):
                self.selected_level = ((self.selected_level - 2) % TOTAL_LEVELS) + 1
                self.sound.play("ui_select")
            elif key in (pygame.K_e, pygame.K_DOWN, pygame.K_s):
                self.selected_level = (self.selected_level % TOTAL_LEVELS) + 1
                self.sound.play("ui_select")
            elif key in _DIGIT_TO_LEVEL:
                self.selected_level = _DIGIT_TO_LEVEL[key]
                self.sound.play("ui_select")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self.sound.play("ui_confirm")
                self.start_run(self.selected_char_index, self.selected_level)
            elif key == pygame.K_ESCAPE:
                self.state = "TITLE"
                self.sound.play("ui_select")
            return

        if self.state == "PLAYING":
            if key in (pygame.K_LEFT, pygame.K_a):
                self.held_left = True
            elif key in (pygame.K_RIGHT, pygame.K_d):
                self.held_right = True
            elif key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                self.player.request_jump()
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.held_down = True
                self.player.request_drop_through()
            elif key == pygame.K_j:
                cast_fireball(self)
            elif key == pygame.K_k:
                toggle_or_cycle_weapon(self)
            elif key == pygame.K_l:
                execute_weapon_attack(self)
            elif key in (pygame.K_p, pygame.K_ESCAPE):
                self.state = "PAUSED"
                self.sound.play("ui_select")
            elif key == pygame.K_r:
                self.start_run(self.selected_char_index, self.current_level)
            return

        if self.state == "STAGE_CLEAR":
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self.sound.play("ui_confirm")
                self.advance_to_next_level()
            elif key == pygame.K_r:
                self.start_run(self.selected_char_index, self.current_level)
            elif key == pygame.K_ESCAPE:
                self.state = "TITLE"
                self.sound.play("ui_select")
            return

        if self.state == "PAUSED":
            if key in (pygame.K_p, pygame.K_ESCAPE, pygame.K_RETURN):
                self.state = "PLAYING"
                self.sound.play("ui_select")
            elif key == pygame.K_r:
                self.start_run(self.selected_char_index, self.current_level)
            elif key == pygame.K_c:
                self.state = "CHAR_SELECT"
                self.sound.play("ui_select")
            elif key == pygame.K_l:
                self.open_leaderboard("PAUSED")
            return

        if self.state in ("VICTORY", "GAME_OVER"):
            if key in (pygame.K_RETURN, pygame.K_r, pygame.K_SPACE):
                self.sound.play("ui_confirm")
                self.start_run(self.selected_char_index, 1 if self.state == "VICTORY" else self.current_level)
            elif key == pygame.K_c:
                self.state = "CHAR_SELECT"
                self.sound.play("ui_select")
            elif key == pygame.K_l:
                self.open_leaderboard(self.state)
            elif key == pygame.K_ESCAPE:
                self.state = "TITLE"
                self.sound.play("ui_select")

    def handle_keyup(self, key: int) -> None:
        if key in (pygame.K_LEFT, pygame.K_a):
            self.held_left = False
        elif key in (pygame.K_RIGHT, pygame.K_d):
            self.held_right = False
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.held_down = False
        elif key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w) and self.state == "PLAYING":
            self.player.release_jump()

    def choose_powerup_kind(self) -> str:
        if self.player.hp < MAX_HP:
            kinds, weights = ("heal", "shield", "speed"), (0.48, 0.27, 0.25)
        else:
            kinds, weights = ("speed", "shield", "heal"), (0.45, 0.40, 0.15)
        return self.rng.choices(kinds, weights=weights, k=1)[0]

    def spawn_powerup(self, x: float, y: float, kind: str | None = None, banner: str = "") -> PowerUpItem:
        chosen = kind or self.choose_powerup_kind()
        item = PowerUpItem(x=x, y=y, kind=chosen, vx=0.0, vy=-170.0, bob_phase=self.time)
        self.level.powerups.append(item)
        self.sound.play("powerup_spawn")
        col = SPEED_AMBER if chosen == "speed" else (CORAL_RED if chosen == "heal" else SHIELD_CYAN)
        spawn_pixel_particles(self.particles, x, y, col, count=14, speed=190.0, rng=self.rng)
        self.banner_text = banner or f"道具出现：{POWERUP_LABELS[chosen]}！"
        self.banner_timer = 2.2
        return item

    def add_coins(self, count: int, x: float, y: float) -> PowerUpItem | None:
        self.coins += count
        self.coin_gauge += count
        self.score += COIN_SCORE * count
        self.sound.play("coin")
        spawn_pixel_particles(self.particles, x, y, COIN_GOLD, count=7, speed=140.0, rng=self.rng)
        self.floating_texts.append(FloatingText(f"+{COIN_SCORE * count}", x, y - 16, COIN_GOLD))

        spawned: PowerUpItem | None = None
        while self.coin_gauge >= COINS_PER_POWERUP:
            self.coin_gauge -= COINS_PER_POWERUP
            px = min(self.level.world_width - 80.0, self.player.x + self.player.facing * 120.0)
            py = self.player.y - 76.0
            kind = self.choose_powerup_kind()
            spawned = self.spawn_powerup(
                px, py, kind=kind, banner=f"满 {COINS_PER_POWERUP} 金币！{POWERUP_LABELS[kind]} 已降临！"
            )
        return spawned

    def apply_powerup(self, item: PowerUpItem) -> None:
        item.collected = True
        self.score += POWERUP_PICKUP_SCORE
        if item.kind == "speed":
            self.player.activate_speed()
            self.sound.play("powerup_speed")
            spawn_pixel_particles(self.particles, item.x, item.y, SPEED_AMBER, count=14, speed=200.0, rng=self.rng)
            self.floating_texts.append(FloatingText("极速冲刺 6s!", item.x, item.y - 24, SPEED_AMBER))
        elif item.kind == "heal":
            healed = self.player.heal(1)
            self.sound.play("powerup_heal")
            spawn_pixel_particles(self.particles, item.x, item.y, CORAL_RED, count=14, speed=190.0, rng=self.rng)
            if healed:
                self.floating_texts.append(FloatingText("生命 +1 心!", item.x, item.y - 24, CORAL_RED))
            else:
                self.score += HEAL_FULL_BONUS_SCORE
                self.floating_texts.append(FloatingText(f"满血奖励 +{HEAL_FULL_BONUS_SCORE}!", item.x, item.y - 24, GOLD_ACCENT))
        elif item.kind == "shield":
            self.player.activate_shield()
            self.sound.play("powerup_shield")
            spawn_pixel_particles(self.particles, item.x, item.y, SHIELD_CYAN, count=14, speed=195.0, rng=self.rng)
            self.floating_texts.append(FloatingText("护盾保护 8s!", item.x, item.y - 24, SHIELD_CYAN))

    def _on_stage_clear(self) -> None:
        self.altitude = MAX_ALTITUDE
        self.max_altitude = MAX_ALTITUDE
        self.score += 500
        self.level.flagpole.reached = True
        self.state = "STAGE_CLEAR"
        self.sound.play("stage_clear")
        for col in (GOLD_ACCENT, CORAL_RED, MINT_GREEN, SHIELD_CYAN):
            spawn_pixel_particles(
                self.particles,
                self.level.flagpole.x + self.rng.uniform(-60, 60),
                self.level.flagpole.base_y - self.rng.uniform(70, 200),
                col,
                count=14,
                speed=240.0,
                shape="confetti",
                rng=self.rng,
            )

    def _finish_run(self, victory: bool) -> None:
        if self._run_recorded:
            return
        self._run_recorded = True
        spec = CHARACTERS[self.player.char_index]
        if victory:
            self.altitude = MAX_ALTITUDE
            self.max_altitude = MAX_ALTITUDE
            self.score += 1500
            self.state = "VICTORY"
            self.level.flagpole.reached = True
            self.sound.play("victory")
            for col in (GOLD_ACCENT, CORAL_RED, MINT_GREEN, SHIELD_CYAN):
                spawn_pixel_particles(
                    self.particles,
                    self.level.flagpole.x + self.rng.uniform(-70, 70),
                    self.level.flagpole.base_y - self.rng.uniform(80, 220),
                    col,
                    count=18,
                    speed=260.0,
                    shape="confetti",
                    rng=self.rng,
                )
        else:
            self.state = "GAME_OVER"
            self.sound.stop_bgm()
            self.sound.play("game_over")

        rank, is_new = self.leaderboard.record_run(
            char_id=spec.id,
            char_name=spec.name,
            altitude=self.max_altitude,
            score=self.score,
            elapsed_time=self.run_time,
            coins=self.coins,
            level_num=self.current_level,
            all_cleared=(victory and self.current_level >= TOTAL_LEVELS),
        )
        self.last_rank = rank
        self.last_is_new_record = is_new

    def update(self, dt: float) -> None:
        dt = min(dt, 0.05)
        self.time += dt
        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
        if self.banner_timer > 0.0:
            self.banner_timer = max(0.0, self.banner_timer - dt)

        if self.state in ("TITLE", "CHAR_SELECT", "LEADERBOARD"):
            return

        self.particles = [pt for pt in self.particles if pt.update(dt)]
        self.floating_texts = [ft for ft in self.floating_texts if ft.update(dt)]
        self.afterimages = [ag for ag in self.afterimages if ag.update(dt)]

        if self.state in ("VICTORY", "STAGE_CLEAR"):
            target_fy = self.level.flagpole.base_y - 60.0
            self.level.flagpole.flag_y = min(target_fy, self.level.flagpole.flag_y + 220.0 * dt)
            return

        if self.state != "PLAYING":
            return

        self.run_time += dt

        # 1. 更新平台（移动/碎裂）、问号砖、弹簧、道具与各类机关
        for plat in self.level.platforms:
            if plat.update(self.run_time, dt) == "crumbled":
                self.sound.play("crumble")
                spawn_pixel_particles(self.particles, plat.x + plat.w * 0.5, plat.y + 16, (182, 132, 92), count=12, speed=165.0, rng=self.rng)
        for qb in self.level.qblocks:
            qb.update(dt)
        for sp in self.level.springs:
            sp.update(dt)
        for item in self.level.powerups:
            if not item.collected:
                item.update(dt)
        for hz in self.level.hazards:
            ev = hz.update(dt)
            near = abs(hz.x - self.player.x) < SCREEN_WIDTH * 0.72
            if ev == "slam" and near:
                self.sound.play("hammer_slam")
                self.trigger_shake(0.14, 5.0)
                spawn_pixel_particles(self.particles, hz.x, hz.y, (214, 206, 192), count=8, speed=150.0, rng=self.rng)
            elif ev == "flame" and near:
                self.sound.play("flame_erupt")
                spawn_pixel_particles(self.particles, hz.x + 24, hz.y - 36, FIRE_ORANGE, count=10, speed=160.0, rng=self.rng)
            elif ev == "cannon_fire" and near:
                self.sound.play("cannon_fire")
                px = hz.x + (4.0 if hz.direction < 0 else 44.0)
                py = hz.y - 22.0
                self.enemy_projectiles.append(EnemyProjectile(x=px, y=py, vx=hz.direction * (265.0 + self.current_level * 8.0)))
                spawn_pixel_particles(self.particles, px, py, (220, 214, 196), count=7, speed=130.0, rng=self.rng)

        # 2. 更新玩家平台跳跃物理
        events, bumped = self.player.update(
            dt, self.level, move_left=self.held_left, move_right=self.held_right, hold_down=self.held_down
        )
        spec = CHARACTERS[self.player.char_index]
        for ev in events:
            if ev == "jump":
                self.sound.play("jump")
                spawn_pixel_particles(self.particles, self.player.x, self.player.y, spec.trail_color, count=7, speed=130.0, rng=self.rng)
            elif ev == "double_jump":
                self.sound.play("double_jump")
                self.particles.append(Particle(self.player.x, self.player.y - 10, 0, 0, 14, GOLD_ACCENT, 0.25, 0.25, 0.0, "ring"))
                spawn_pixel_particles(self.particles, self.player.x, self.player.y, GOLD_ACCENT, count=9, speed=165.0, rng=self.rng)
            elif ev == "spring":
                self.sound.play("spring_bounce")
                spawn_pixel_particles(self.particles, self.player.x, self.player.y, MINT_GREEN, count=12, speed=210.0, rng=self.rng)
            elif ev == "land":
                spawn_pixel_particles(self.particles, self.player.x, self.player.y, (226, 214, 188), count=5, speed=85.0, rng=self.rng)
            elif ev == "crumble_start":
                self.sound.play("crumble")
            elif ev == "fall_pit":
                self.player.take_damage(ignore_shield=True)
                self.trigger_shake(0.24, 9.0)
                if self.player.hp <= 0:
                    self._finish_run(victory=False)
                    return
                self.player.respawn_at_safe()
                self.sound.play("fall_respawn")
                self.banner_text = f"跌落安全回档 (-1 爱心，剩余 {self.player.hp}/{MAX_HP})"
                self.banner_timer = 1.9

        # 3. 顶撞 ? 问号砖块（金币 / 强化道具 / 武器掉落）
        for qb in bumped:
            self.sound.play("block_bump")
            if qb.trigger_bump():
                cx, cy = qb.x + qb.w * 0.5, qb.y - 24.0
                if qb.reward == "weapon":
                    spawn_weapon_pickup(self, cx, cy, qb.weapon_id)
                elif qb.reward == "powerup":
                    self.spawn_powerup(cx, cy, banner="顶开幸运 ? 砖！道具出现！")
                else:
                    self.add_coins(3, cx, cy)

        # 4. 移动尾尘与加速残影
        if self.player.on_ground and abs(self.player.vx) > 90.0:
            self._dust_accum += dt
            if self._dust_accum >= 0.09:
                self._dust_accum = 0.0
                self.particles.append(
                    Particle(self.player.x - self.player.facing * 12, self.player.y - 4, -self.player.vx * 0.25, -35.0, 5, spec.trail_color, 0.26, 0.26, 90.0)
                )
        if self.player.has_speed_boost:
            self._afterimage_accum += dt
            if self._afterimage_accum >= 0.045:
                self._afterimage_accum = 0.0
                self.afterimages.append(
                    Afterimage(self.player.x, self.player.y, self.player.wheel_angle, self.player.anim_time, self.player.facing < 0)
                )

        # 5. 金币、道具、检查点与陷阱结算
        p_rect = self.player.rect
        for coin in self.level.coins:
            if not coin.collected and p_rect.colliderect(coin.rect):
                coin.collected = True
                self.add_coins(1, coin.x, coin.y)

        for item in self.level.powerups:
            if not item.collected and p_rect.colliderect(item.rect):
                self.apply_powerup(item)
        self.level.powerups = [it for it in self.level.powerups if not it.collected]

        for cp in self.level.checkpoints:
            if not cp.activated and p_rect.colliderect(cp.rect):
                cp.activated = True
                self.player.safe_x = cp.x
                self.player.safe_y = cp.y
                self.score += 250
                self.sound.play("checkpoint")
                self.banner_text = f"★ 已激活 {cp.altitude_m}m 检查点！★"
                self.banner_timer = 2.2
                spawn_pixel_particles(self.particles, cp.x, cp.y - 40, GOLD_ACCENT, count=16, speed=210.0, shape="confetti", rng=self.rng)

        for hz in self.level.hazards:
            if hz.collides_rect(p_rect):
                kb = -1 if self.player.x < hz.x else 1
                if _apply_player_hit(self, knockback_dir=kb):
                    self._finish_run(victory=False)
                    return

        # 6. v3.0 战斗更新（火球 / 武器拾取 / 挥砍 / 炮弹 / 哥布林）
        if update_combat(self, dt):
            self._finish_run(victory=False)
            return

        # 7. 海拔与 100m 旗杆过关 / 全 10 关胜利判定
        self.altitude = altitude_from_y(self.player.y)
        self.max_altitude = max(self.max_altitude, self.altitude)
        self.score = max(self.score, int(self.max_altitude * 20) + self.coins * COIN_SCORE)

        if self.player.rect.colliderect(self.level.flagpole.rect):
            if self.current_level < TOTAL_LEVELS:
                self._on_stage_clear()
            else:
                self._finish_run(victory=True)
            return

        # 8. 双轴平滑相机
        target_cx = max(0.0, min(self.level.world_width - SCREEN_WIDTH, self.player.x - SCREEN_WIDTH * 0.36 + self.player.facing * 55.0))
        target_cy = self.player.y - SCREEN_HEIGHT * 0.62
        self.cam_x += (target_cx - self.cam_x) * min(1.0, dt * 7.5)
        self.cam_y += (target_cy - self.cam_y) * min(1.0, dt * 6.5)

    def render(self, surface: pygame.Surface) -> None:
        self.renderer.render(surface, self)

    def run_desktop(self) -> None:
        pygame.init()
        pygame.display.set_caption(WINDOW_TITLE)
        screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        clock = pygame.time.Clock()
        while self.running:
            dt = clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    self.handle_keydown(event.key)
                elif event.type == pygame.KEYUP:
                    self.handle_keyup(event.key)
            self.update(dt)
            self.render(screen)
            pygame.display.flip()
        self.sound.stop_bgm()
        pygame.quit()


def run_smoke_test() -> int:
    """无头多状态快速冒烟验证（绝不污染真实用户排行榜数据）。"""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    surface = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))

    with tempfile.TemporaryDirectory() as tmpdir:
        lb_path = Path(tmpdir) / "smoke_leaderboard.json"
        engine = GameEngine(sound_enabled=True, seed=42, leaderboard_path=lb_path)

        assert engine.state == "TITLE"
        engine.update(1 / 60)
        engine.render(surface)

        engine.handle_keydown(pygame.K_RETURN)
        assert engine.state == "CHAR_SELECT"
        engine.render(surface)

        # 进入第 1 关，测试 WASD、火球 J、武器 K/L、十金币道具与过关进阶
        engine.handle_keydown(pygame.K_RETURN)
        assert engine.state == "PLAYING" and engine.current_level == 1
        assert engine.player.hp == MAX_HP == 7
        engine.handle_keydown(pygame.K_d)
        engine.handle_keydown(pygame.K_w)
        engine.handle_keydown(pygame.K_j)
        engine.handle_keydown(pygame.K_k)
        engine.handle_keydown(pygame.K_l)
        for _ in range(12):
            engine.update(1 / 60)
            engine.render(surface)

        spawned = engine.add_coins(COINS_PER_POWERUP, engine.player.x, engine.player.y - 40)
        assert spawned is not None
        engine.apply_powerup(spawned)

        # 第 1 关旗杆 -> STAGE_CLEAR -> 进阶第 2 关
        engine.player.x = engine.level.flagpole.x
        engine.player.y = engine.level.flagpole.base_y
        engine.update(1 / 60)
        assert engine.state == "STAGE_CLEAR"
        engine.render(surface)
        engine.handle_keydown(pygame.K_RETURN)
        assert engine.state == "PLAYING" and engine.current_level == 2
        engine.render(surface)

        # 第 10 关旗杆 -> VICTORY 并写入临时排行榜
        engine.start_run(char_index=2, level_num=TOTAL_LEVELS)
        engine.player.x = engine.level.flagpole.x
        engine.player.y = engine.level.flagpole.base_y
        engine.update(1 / 60)
        assert engine.state == "VICTORY"
        assert len(engine.leaderboard.entries) == 1
        engine.render(surface)

    pygame.quit()
    return 0
