"""奶龙独轮车 v3.0：动作战斗与十关机关版 — 完整自动化测试套件。"""

from __future__ import annotations

import io
import os
import wave
from pathlib import Path

import pygame
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from game.audio import BGM_TRACKS, SoundManager, generate_bgm_tracks, generate_bgm_wav, generate_sfx_wavs
from game.characters import CHARACTERS, get_character_sprite
from game.combat import WEAPONS, EnemyProjectile, Goblin
from game.combat_art import get_combat_atlas, get_goblin_sprite, get_themed_tiles
from game.config import (
    COINS_PER_POWERUP,
    CRUMBLE_RESPAWN_TIME,
    CRUMBLE_SHAKE_TIME,
    HEAL_FULL_BONUS_SCORE,
    MAX_ALTITUDE,
    MAX_HP,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SHIELD_DURATION,
    SPEED_BOOST_DURATION,
)
from game.engine import GameEngine, run_smoke_test
from game.fonts import get_font_manager, resolve_chinese_font_path
from game.leaderboard import LeaderboardManager
from game.level import Hazard, Platform, PowerUpItem, QuestionBlock, build_level
from game.pixel_art import get_pixel_atlas
from game.themes import LEVEL_THEMES, TOTAL_LEVELS


@pytest.fixture(scope="module", autouse=True)
def pygame_headless_session():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    pygame.init()
    yield
    pygame.quit()


def test_five_pixel_characters_and_atlases(tmp_path: Path):
    assert len(CHARACTERS) == 5
    assert [c.name for c in CHARACTERS] == ["奶鼠", "奶蛙", "奶龙", "奶猫", "奶兔"]
    for spec in CHARACTERS:
        s0 = get_character_sprite(spec.id, anim_frame=0, wheel_frame=0, scale=3, facing_left=False)
        s1 = get_character_sprite(spec.id, anim_frame=1, wheel_frame=2, scale=3, facing_left=True)
        assert s0.get_width() >= 60 and s0.get_height() >= 80
        assert s1.get_size() == s0.get_size()

    atlas = get_pixel_atlas()
    assert atlas.grass_brick.get_size() == (48, 48)
    assert set(atlas.powerups.keys()) == {"speed", "heal", "shield"}

    catlas = get_combat_atlas()
    assert set(catlas.weapons_right.keys()) == set(WEAPONS.keys())
    assert len(catlas.fireball_frames) == 2
    assert len(catlas.sawblade_frames) == 2

    engine = GameEngine(sound_enabled=False, seed=1, leaderboard_path=tmp_path / "lb.json")
    engine.handle_keydown(pygame.K_RETURN)
    assert engine.state == "CHAR_SELECT"
    seen = []
    for _ in range(5):
        seen.append(CHARACTERS[engine.selected_char_index].name)
        engine.handle_keydown(pygame.K_d)  # 验证 WASD 右键切换角色
    assert seen == ["奶鼠", "奶蛙", "奶龙", "奶猫", "奶兔"]


def test_wasd_parity_midair_turn_variable_jump_and_reverse_double_jump(tmp_path: Path):
    engine = GameEngine(sound_enabled=False, seed=7, leaderboard_path=tmp_path / "lb.json")
    engine.start_run(char_index=0, level_num=1)
    assert engine.player.hp == MAX_HP == 7

    # 1. WASD 向右起跑并起跳（W 触发跳跃）
    start_x = engine.player.x
    engine.handle_keydown(pygame.K_d)
    for _ in range(12):
        engine.update(1 / 60)
    assert engine.player.x > start_x + 18.0 and engine.player.facing == 1

    engine.handle_keydown(pygame.K_w)
    engine.update(1 / 60)
    assert engine.player.on_ground is False and engine.player.jumps_used == 1
    vy_before_cut = engine.player.vy
    engine.handle_keyup(pygame.K_w)  # 松开跳跃键收束高度
    assert engine.player.vy > vy_before_cut  # 向上速度绝对值变小

    # 2. 空中转体反向二段跳（按 A + Space 立刻转身并反向回跳）
    engine.handle_keyup(pygame.K_d)
    engine.handle_keydown(pygame.K_a)
    engine.handle_keydown(pygame.K_SPACE)
    engine.update(1 / 60)
    assert engine.player.facing == -1
    assert engine.player.vx < -100.0
    assert engine.player.jumps_used == 2
    assert engine.player.flip_timer > 0.0
    engine.handle_keyup(pygame.K_a)

    # 3. 方向键与 S/↓ 单向平台下穿 & 公平坠落复活
    for _ in range(80):
        engine.update(1 / 60)
    assert engine.player.on_ground is True
    hp_before = engine.player.hp
    safe_x, safe_y = engine.player.safe_x, engine.player.safe_y
    engine.player.invuln_timer = 0.0
    engine.player.y = safe_y + 500.0
    engine.update(1 / 60)
    assert engine.player.hp == hp_before - 1
    assert abs(engine.player.x - safe_x) < 1.0


def test_fireball_weapon_qblock_draw_cycle_and_melee_combat(tmp_path: Path):
    engine = GameEngine(sound_enabled=False, seed=19, leaderboard_path=tmp_path / "lb.json")
    engine.start_run(char_index=2, level_num=1)
    engine.level.goblins.clear()

    # 1. 未拔出武器时按 L 提示「先按 K 拿出武器!」
    assert engine.player.weapon_drawn is False
    assert engine.player.equipped_weapon_id == "hero_sword"
    engine.handle_keydown(pygame.K_l)
    assert any("先按 K" in ft.text for ft in engine.floating_texts)
    assert engine.player.active_slash is None

    # 2. 按 K 拿出勇者铁剑，再按 L 挥砍击败近身哥布林并劈碎石弹
    engine.handle_keydown(pygame.K_k)
    assert engine.player.weapon_drawn is True
    gob1 = Goblin(x=engine.player.x + 36.0, y=engine.player.y, patrol_left=80.0, patrol_right=400.0, tier="forest")
    proj = EnemyProjectile(x=engine.player.x + 34.0, y=engine.player.y - 36.0, vx=-220.0)
    engine.level.goblins.append(gob1)
    engine.enemy_projectiles.append(proj)
    coins_before = len(engine.level.coins)

    engine.handle_keydown(pygame.K_l)
    assert gob1.alive is False
    assert proj.alive is False
    assert engine.goblins_defeated == 1
    assert len(engine.level.coins) > coins_before  # 击败哥布林掉落像素金币

    # 3. 按 J 释放火球术（冷却生效 + 命中击杀哥布林）
    gob2 = Goblin(x=engine.player.x + 95.0, y=engine.player.y, patrol_left=80.0, patrol_right=500.0, tier="forest")
    engine.level.goblins.append(gob2)
    engine.handle_keydown(pygame.K_j)
    assert len(engine.fireballs) == 1
    assert engine.player.fireball_cooldown > 0.0
    engine.handle_keydown(pygame.K_j)  # 冷却中不连发
    assert len(engine.fireballs) == 1
    for _ in range(20):
        engine.update(1 / 60)
    assert gob2.alive is False
    assert engine.goblins_defeated == 2

    # 4. 顶撞武器 ? 问号砖掉落新武器，拾取后按 K 循环切换多把武器
    wqb = QuestionBlock(x=engine.player.x - 24.0, y=engine.player.y - 120.0, reward="weapon", weapon_id="flame_greatsword")
    engine.level.qblocks.append(wqb)
    engine.player.y = wqb.y + wqb.h + 70.0
    engine.player.vy = -520.0
    engine.player.on_ground = False
    for _ in range(4):
        engine.update(1 / 60)
    assert wqb.used is True
    assert len(engine.level.weapon_pickups) == 1

    # 拾取烈焰大剑 -> 背包共有 2 把武器 -> 按 K 切回勇者铁剑再切烈焰大剑
    wp = engine.level.weapon_pickups[0]
    engine.player.x, engine.player.y = wp.x, wp.y + 30.0
    engine.update(1 / 60)
    assert "flame_greatsword" in engine.player.weapons
    assert engine.player.equipped_weapon_id == "flame_greatsword"
    assert engine.player.weapon_drawn is True
    engine.handle_keydown(pygame.K_k)
    assert engine.player.equipped_weapon_id == "hero_sword"
    assert engine.player.weapon_drawn is True


def test_goblin_patrol_stomp_side_hit_and_elite_hp(tmp_path: Path):
    engine = GameEngine(sound_enabled=False, seed=29, leaderboard_path=tmp_path / "lb.json")
    engine.start_run(char_index=1, level_num=8)
    engine.level.goblins.clear()
    engine.level.hazards.clear()

    # 1. 哥布林巡逻到边缘自动掉头
    patrol_gob = Goblin(x=240.0, y=0.0, patrol_left=220.0, patrol_right=260.0, tier="forest", facing=-1)
    for _ in range(40):
        patrol_gob.update(1 / 60, [])
    assert 220.0 <= patrol_gob.x <= 260.0

    # 2. 精英哥布林拥有 2 HP，踩头一次扣 1 HP 并弹起玩家，再踩一次击败
    elite = Goblin(x=260.0, y=0.0, patrol_left=200.0, patrol_right=360.0, tier="elite")
    assert elite.hp == 2 and elite.max_hp == 2
    engine.level.goblins.append(elite)
    engine.player.x = 260.0
    engine.player.y = -62.0
    engine.player.prev_y = -68.0
    engine.player.vy = 260.0
    engine.player.on_ground = False
    for _ in range(4):
        engine.update(1 / 60)
        if elite.hp < 2:
            break
    assert elite.hp == 1 and elite.alive is True
    assert engine.player.vy < 0.0  # 踩头成功弹起！

    # 3. 侧面碰撞哥布林扣 1 颗爱心
    hp_before = engine.player.hp
    engine.player.invuln_timer = 0.0
    engine.player.x = elite.x - 16.0
    engine.player.y = 0.0
    engine.player.prev_y = 0.0
    engine.player.vy = 0.0
    engine.update(1 / 60)
    assert engine.player.hp == hp_before - 1


def test_new_mechanisms_flame_saw_firebar_crumble_and_cannon(tmp_path: Path):
    # 1. 火焰喷口：待机/预警不致命，喷发窗口致命
    flame = Hazard(kind="flame_jet", x=200, y=0, cycle_period=2.0, phase=0.0)
    flame.timer = 1.1  # p = 0.55 -> warn
    assert flame.flame_state() == "warn" and flame.is_lethal_now() is False
    flame.timer = 1.6  # p = 0.80 -> erupt
    assert flame.flame_state() == "erupt" and flame.is_lethal_now() is True

    # 2. 轨道锯齿轮沿导轨左右移动
    saw = Hazard(kind="sawblade", x=300, y=0, rail_range=80.0, speed=2.0, phase=0.0)
    x0, _ = saw.saw_pos()
    saw.update(0.6)
    x1, _ = saw.saw_pos()
    assert abs(x1 - x0) > 20.0

    # 3. 旋转火球链返回 4 颗火球并可精确碰撞
    fbar = Hazard(kind="fire_bar", x=300, y=-100, arm_len=100.0, speed=2.0)
    orbs = fbar.fire_bar_orbs()
    assert len(orbs) == 4
    ox, oy = orbs[2]
    assert fbar.collides_rect(pygame.Rect(int(ox - 5), int(oy - 5), 10, 10)) is True

    # 4. 碎裂砖块：踩踏 -> 抖动 0.75s -> 碎裂不可站立 -> 3.5s 后自动重生
    cp = Platform(100, 0, 96, 48, kind="crumble")
    assert cp.is_solid_now is True
    assert cp.trigger_crumble() is True
    assert cp.crumble_state == "shaking"
    assert cp.update(1.0, CRUMBLE_SHAKE_TIME + 0.05) == "crumbled"
    assert cp.crumble_state == "broken" and cp.is_solid_now is False
    cp.update(5.0, CRUMBLE_RESPAWN_TIME + 0.1)
    assert cp.crumble_state == "solid" and cp.is_solid_now is True

    # 5. 弹射炮台定时发射石弹
    engine = GameEngine(sound_enabled=False, seed=41, leaderboard_path=tmp_path / "lb.json")
    engine.start_run(char_index=0, level_num=8)
    engine.level.hazards = [Hazard(kind="cannon", x=engine.player.x + 180.0, y=0.0, fire_timer=0.02)]
    engine.update(0.04)
    assert len(engine.enemy_projectiles) == 1


def test_ten_themed_levels_and_progression_flow(tmp_path: Path):
    assert TOTAL_LEVELS == 10
    assert len(LEVEL_THEMES) == 10
    names = [t.name for t in LEVEL_THEMES]
    skies = [t.sky_top for t in LEVEL_THEMES]
    assert len(set(names)) == 10
    assert len(set(skies)) == 10

    # 逐关验证第 1~10 关皆可确定性构建完整 0m->100m 关卡与主题砖块/哥布林精灵
    for n in range(1, TOTAL_LEVELS + 1):
        lv = build_level(n)
        assert lv.level_num == n
        assert [cp.altitude_m for cp in lv.checkpoints] == [25, 50, 75]
        assert lv.flagpole.x > 0.0
        assert len(lv.goblins) >= 3
        assert any(qb.reward == "weapon" for qb in lv.qblocks)
        tiles = get_themed_tiles(n)
        assert len(tiles) == 3 and tiles[0].get_size() == (48, 48)
        gs = get_goblin_sprite(n, LEVEL_THEMES[n - 1].goblin_tier)
        assert gs.get_width() >= 36

    # 第 1 关过关 -> STAGE_CLEAR -> 按 Enter 进入第 2 关（保留积分与武器并回复 +2 HP）
    engine = GameEngine(sound_enabled=False, seed=55, leaderboard_path=tmp_path / "prog_lb.json")
    engine.start_run(char_index=0, level_num=1)
    engine.player.unlock_weapon("thunder_spear")
    engine.player.hp = 4
    engine.score = 600
    engine.player.x = engine.level.flagpole.x
    engine.player.y = engine.level.flagpole.base_y
    engine.update(1 / 60)
    assert engine.state == "STAGE_CLEAR"

    engine.handle_keydown(pygame.K_RETURN)
    assert engine.state == "PLAYING"
    assert engine.current_level == 2
    assert "thunder_spear" in engine.player.weapons
    assert engine.score >= 1100
    assert engine.player.hp == 6  # 4 + 2 回复

    # 第 10 关通关 -> 终极 VICTORY 并写入 Top-10 排行榜
    engine.start_run(char_index=2, level_num=10)
    engine.player.x = engine.level.flagpole.x
    engine.player.y = engine.level.flagpole.base_y
    engine.update(1 / 60)
    assert engine.state == "VICTORY"
    assert engine.altitude == MAX_ALTITUDE
    assert engine.leaderboard.entries[0].level_num == 10
    assert engine.leaderboard.entries[0].all_cleared is True


def test_coins_powerups_hp7_and_leaderboard_top10(tmp_path: Path):
    engine = GameEngine(sound_enabled=False, seed=22, leaderboard_path=tmp_path / "lb.json")
    engine.start_run(char_index=0, level_num=1)
    assert engine.player.hp == MAX_HP == 7

    # 满血加血得满血奖励分
    s0 = engine.score
    engine.apply_powerup(PowerUpItem(x=200, y=0, kind="heal"))
    assert engine.player.hp == 7 and engine.score >= s0 + HEAL_FULL_BONUS_SCORE

    # 10 金币自动刷强化道具
    for _ in range(COINS_PER_POWERUP - 1):
        assert engine.add_coins(1, 200, -30) is None
    spawned = engine.add_coins(1, 200, -30)
    assert spawned is not None and engine.coin_gauge == 0
    engine.apply_powerup(PowerUpItem(x=200, y=0, kind="speed"))
    assert engine.player.speed_boost_timer == pytest.approx(SPEED_BOOST_DURATION)
    engine.apply_powerup(PowerUpItem(x=200, y=0, kind="shield"))
    assert engine.player.shield_timer == pytest.approx(SHIELD_DURATION)

    # 排行榜持久化与 Top 10 上限
    lb_file = tmp_path / "subdir" / "leaderboard.json"
    lb = LeaderboardManager(path=lb_file)
    for i in range(12):
        lb.record_run(char_id="naishu", char_name="奶鼠", altitude=40.0 + i * 5.0, score=500 + i * 100, elapsed_time=40.0, coins=i, level_num=1 + (i % 5))
    reloaded = LeaderboardManager(path=lb_file)
    assert len(reloaded.entries) == 10
    assert reloaded.entries[0].level_num == 5


def test_four_rage_synth_bgms_sfx_font_and_all_screens_render(tmp_path: Path):
    # 验证 4 首原创 Rage-Synth BGM 皆可无误生成有效 WAV
    assert len(BGM_TRACKS) == 4
    bgms = generate_bgm_tracks()
    assert set(bgms.keys()) == {"crimson_saw", "vamp_808", "hyper_punk", "neon_synth"}
    for tid, payload in bgms.items():
        with wave.open(io.BytesIO(payload), "rb") as wf:
            assert wf.getnchannels() == 1 and wf.getnframes() > 22050 * 2, f"bad bgm: {tid}"
    assert len(generate_bgm_wav()) > 1000

    # 验证全部战斗与机关 SFX
    sfx = generate_sfx_wavs()
    required = {
        "jump", "double_jump", "coin", "block_bump", "fireball", "fireball_hit",
        "weapon_draw", "weapon_slash", "weapon_pickup", "goblin_hit", "goblin_defeat",
        "stomp", "crumble", "flame_erupt", "cannon_fire", "stage_clear", "victory", "game_over",
    }
    assert required.issubset(sfx.keys())
    sm = SoundManager(enabled=True)
    first_id = sm.current_bgm_id
    nxt_id, _ = sm.next_bgm_track()
    assert nxt_id != first_id

    font_path = resolve_chinese_font_path(bold=False)
    assert font_path is not None and os.path.isfile(font_path)
    assert get_font_manager().get(24, bold=True).render("奶龙独轮车 v3.0", False, (255, 255, 255)).get_width() > 60

    # 无头渲染全部 8 个游戏状态（含第 8 关赛博城背景 & STAGE_CLEAR 画面）
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    engine = GameEngine(sound_enabled=False, seed=2026, leaderboard_path=tmp_path / "render_lb.json")
    engine.render(surf)  # TITLE
    engine.handle_keydown(pygame.K_l)
    engine.render(surf)  # LEADERBOARD
    engine.handle_keydown(pygame.K_ESCAPE)
    engine.handle_keydown(pygame.K_RETURN)
    engine.handle_keydown(pygame.K_8)  # 快捷选第 8 关紫霓赛博城
    assert engine.selected_level == 8
    engine.render(surf)  # CHAR_SELECT

    engine.handle_keydown(pygame.K_RETURN)
    engine.handle_keydown(pygame.K_k)
    engine.handle_keydown(pygame.K_l)
    engine.handle_keydown(pygame.K_j)
    engine.handle_keydown(pygame.K_n)
    engine.update(1 / 60)
    engine.render(surf)  # PLAYING

    engine.handle_keydown(pygame.K_p)
    engine.render(surf)  # PAUSED
    engine.handle_keydown(pygame.K_p)

    engine._on_stage_clear()
    engine.render(surf)  # STAGE_CLEAR
    engine._finish_run(victory=True)
    engine.render(surf)  # VICTORY
    engine.start_run(char_index=4, level_num=3)
    engine._finish_run(victory=False)
    engine.render(surf)  # GAME_OVER

    assert run_smoke_test() == 0
