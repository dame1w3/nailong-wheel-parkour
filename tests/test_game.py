"""奶龙独轮车 v3.1：专属技能武器与顺畅操控版 — 完整自动化测试套件。"""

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
from game.combat import SKILLS, WEAPONS, EnemyProjectile, Goblin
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
from game.engine import GameEngine, disable_windows_ime, normalize_key, run_smoke_test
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
    assert len(WEAPONS) == 10
    assert len(SKILLS) == 5
    assert set(catlas.weapons_right.keys()) == set(WEAPONS.keys())
    assert set(catlas.skill_frames_right.keys()) == set(SKILLS.keys())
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


def test_wasd_vs_arrow_full_parity_and_ime_jkl_never_freeze(tmp_path: Path):
    """验证 WASD 与方向键 100% 物理轨迹一致、scancode 兜底、IME 禁用安全、按 J/K/L 永不暂停/卡死。"""
    # 1. Windows IME 禁用助手在无头模式下安全执行不抛错
    assert isinstance(disable_windows_ime(), bool)
    assert normalize_key(0, pygame.KSCAN_W) == pygame.K_w
    assert normalize_key(0, pygame.KSCAN_J) == pygame.K_j
    assert normalize_key(0, pygame.KSCAN_K) == pygame.K_k
    assert normalize_key(0, pygame.KSCAN_L) == pygame.K_l

    # 2. WASD 与 方向键 逐帧移动/起跳/松手收束/空中转向/快降 100% 等价
    e_wasd = GameEngine(sound_enabled=False, seed=99, leaderboard_path=tmp_path / "lb_w.json")
    e_arrow = GameEngine(sound_enabled=False, seed=99, leaderboard_path=tmp_path / "lb_a.json")
    e_wasd.start_run(char_index=0, level_num=1)
    e_arrow.start_run(char_index=0, level_num=1)
    e_wasd.level.goblins.clear()
    e_arrow.level.goblins.clear()

    # 右跑 -> 起跳 -> 松键可变高度 -> 空中反向左转二段跳 -> 下键快降
    e_wasd.handle_keydown(pygame.K_d, pygame.KSCAN_D)
    e_arrow.handle_keydown(pygame.K_RIGHT, pygame.KSCAN_RIGHT)
    for _ in range(10):
        e_wasd.update(1 / 60)
        e_arrow.update(1 / 60)
    assert e_wasd.player.x == pytest.approx(e_arrow.player.x)
    assert e_wasd.player.vx == pytest.approx(e_arrow.player.vx)

    e_wasd.handle_keydown(pygame.K_w, pygame.KSCAN_W)
    e_arrow.handle_keydown(pygame.K_UP, pygame.KSCAN_UP)
    for _ in range(4):
        e_wasd.update(1 / 60)
        e_arrow.update(1 / 60)
    e_wasd.handle_keyup(pygame.K_w, pygame.KSCAN_W)
    e_arrow.handle_keyup(pygame.K_UP, pygame.KSCAN_UP)
    assert e_wasd.player.vy == pytest.approx(e_arrow.player.vy)

    e_wasd.handle_keyup(pygame.K_d, pygame.KSCAN_D)
    e_arrow.handle_keyup(pygame.K_RIGHT, pygame.KSCAN_RIGHT)
    e_wasd.handle_keydown(pygame.K_a, pygame.KSCAN_A)
    e_arrow.handle_keydown(pygame.K_LEFT, pygame.KSCAN_LEFT)
    e_wasd.handle_keydown(pygame.K_w, pygame.KSCAN_W)
    e_arrow.handle_keydown(pygame.K_UP, pygame.KSCAN_UP)
    for _ in range(6):
        e_wasd.update(1 / 60)
        e_arrow.update(1 / 60)
    e_wasd.handle_keydown(pygame.K_s, pygame.KSCAN_S)
    e_arrow.handle_keydown(pygame.K_DOWN, pygame.KSCAN_DOWN)
    for _ in range(6):
        e_wasd.update(1 / 60)
        e_arrow.update(1 / 60)
    assert e_wasd.player.x == pytest.approx(e_arrow.player.x)
    assert e_wasd.player.y == pytest.approx(e_arrow.player.y)
    assert e_wasd.player.facing == e_arrow.player.facing == -1

    # 单向薄平台下穿：S 与 ↓ 完全等价
    oneway = Platform(100.0, -120.0, 240.0, 24.0, kind="oneway")
    for eng, down_key in ((e_wasd, pygame.K_s), (e_arrow, pygame.K_DOWN)):
        eng.level.platforms.append(oneway)
        eng.player.x, eng.player.y = 200.0, -120.0
        eng.player.on_ground = True
        eng.player.standing_platform = oneway
        eng.handle_keydown(down_key)
        assert eng.player.drop_through_timer > 0.0 and eng.player.on_ground is False

    # 双套键同时按下松开其一时仍保持移动，且 sync_keyboard_state 正确同步
    e_wasd._clear_held_keys()
    e_wasd.handle_keydown(pygame.K_a)
    e_wasd.handle_keydown(pygame.K_LEFT)
    e_wasd.handle_keyup(pygame.K_a)
    assert e_wasd.held_left is True
    e_wasd.handle_keyup(pygame.K_LEFT)
    assert e_wasd.held_left is False

    mock_keys = [False] * 512
    mock_keys[pygame.KSCAN_D] = True
    e_wasd.sync_keyboard_state(tuple(mock_keys))
    assert e_wasd.held_right is True and e_wasd.held_left is False

    # 3. 游戏中连按 J / K / L 绝不会触发暂停或画面冻结（state 始终为 PLAYING 且时间与物理正常推进）
    e_jkl = GameEngine(sound_enabled=False, seed=101, leaderboard_path=tmp_path / "lb_jkl.json")
    e_jkl.start_run(char_index=2, level_num=1)
    e_jkl.level.goblins.clear()
    e_jkl.handle_keydown(pygame.K_d, pygame.KSCAN_D)
    t_prev = e_jkl.elapsed_time
    x_prev = e_jkl.player.x
    for step in range(30):
        if step % 3 == 0:
            e_jkl.handle_keydown(pygame.K_j, pygame.KSCAN_J)
        elif step % 3 == 1:
            e_jkl.handle_keydown(pygame.K_k, pygame.KSCAN_K)
        else:
            e_jkl.handle_keydown(pygame.K_l, pygame.KSCAN_L)
        assert e_jkl.state == "PLAYING"
        e_jkl.update(1 / 60)
        assert e_jkl.state == "PLAYING"
        assert e_jkl.elapsed_time > t_prev
        t_prev = e_jkl.elapsed_time
    assert e_jkl.player.x > x_prev + 30.0


def test_five_characters_unique_skills_and_exclusive_weapons(tmp_path: Path):
    """验证 5 位角色各自拥有独特的 J 技能与专属初始/?砖升级武器（K 切换 + L 攻击命中哥布林）。"""
    expected = [
        ("naishu", "cheese_ball", 1, 1, "cheese_dagger", "golden_cheese_blade"),
        ("naiwa", "tidal_bubbles", 2, 1, "lotus_whip", "jade_trident"),
        ("nailong", "dragon_fireball", 1, 2, "dragonbone_broadsword", "flame_dragon_greatsword"),
        ("naimao", "star_shuriken", 1, 1, "cat_claw_daggers", "moonlight_twin_scythes"),
        ("naitu", "frost_carrot", 1, 1, "carrot_mallet", "starfrost_carrot_hammer"),
    ]
    seen_skills, seen_starters, seen_upgrades = set(), set(), set()
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))

    for idx, (cid, sid, proj_cnt, sk_dmg, w_start, w_upg) in enumerate(expected):
        engine = GameEngine(sound_enabled=False, seed=300 + idx, leaderboard_path=tmp_path / f"lb_{cid}.json")
        engine.start_run(char_index=idx, level_num=1)
        engine.level.goblins.clear()

        assert CHARACTERS[idx].id == cid
        assert engine.player.skill_spec.id == sid
        assert engine.player.equipped_weapon_id == w_start
        seen_skills.add(sid)
        seen_starters.add(w_start)
        seen_upgrades.add(w_upg)

        # J 专属技能释放测试
        engine.handle_keydown(pygame.K_j)
        assert engine.state == "PLAYING"
        assert len(engine.fireballs) == proj_cnt
        assert all(fb.skill_id == sid and fb.damage == sk_dmg for fb in engine.fireballs)
        engine.render(surf)
        if sid == "star_shuriken":
            assert engine.fireballs[0].gravity == 0.0 and abs(engine.fireballs[0].vx) >= 700.0
        if sid == "frost_carrot":
            # 极寒胡萝卜飞弹命中 2 血精英哥布林施加冰霜减速
            elite = Goblin(x=engine.player.x + 85.0, y=engine.player.y, patrol_left=60.0, patrol_right=500.0, tier="elite")
            engine.level.goblins.append(elite)
            for _ in range(18):
                engine.update(1 / 60)
            assert elite.hp == 1 and elite.chill_timer > 0.0

        # 顶撞 ? 武器砖掉落该角色专属升级武器，拾取后 K 循环切换、L 攻击击败哥布林
        engine.fireballs.clear()
        engine.level.goblins.clear()
        wqb = QuestionBlock(x=engine.player.x - 24.0, y=engine.player.y - 120.0, reward="weapon", weapon_id="")
        engine.level.qblocks.append(wqb)
        engine.player.y = wqb.y + wqb.h + 70.0
        engine.player.vy = -520.0
        engine.player.on_ground = False
        for _ in range(4):
            engine.update(1 / 60)
        assert len(engine.level.weapon_pickups) == 1
        wp = engine.level.weapon_pickups[0]
        assert wp.weapon_id == w_upg

        engine.player.x, engine.player.y = wp.x, wp.y + 30.0
        engine.update(1 / 60)
        assert engine.player.equipped_weapon_id == w_upg
        assert engine.player.weapon_drawn is True
        assert any("获得专属武器" in ft.text for ft in engine.floating_texts)

        # K 键循环切换：升级武器 -> 初始武器 -> 升级武器（同步验证渲染无异常）
        engine.handle_keydown(pygame.K_k)
        assert engine.player.equipped_weapon_id == w_start and engine.player.weapon_drawn is True
        engine.handle_keydown(pygame.K_l)
        engine.render(surf)
        engine.player.attack_cooldown = 0.0
        engine.handle_keydown(pygame.K_k)
        assert engine.player.equipped_weapon_id == w_upg and engine.player.weapon_drawn is True

        # L 键挥舞专属升级武器（2 伤害）一击斩杀 2 血精英哥布林
        target = Goblin(x=engine.player.x + 42.0, y=engine.player.y, patrol_left=40.0, patrol_right=400.0, tier="elite")
        engine.level.goblins.append(target)
        engine.handle_keydown(pygame.K_l)
        assert engine.state == "PLAYING"
        assert target.alive is False
        engine.render(surf)

    assert len(seen_skills) == 5 and len(seen_starters) == 5 and len(seen_upgrades) == 5


def test_fireball_weapon_qblock_draw_cycle_and_melee_combat(tmp_path: Path):
    engine = GameEngine(sound_enabled=False, seed=19, leaderboard_path=tmp_path / "lb.json")
    engine.start_run(char_index=2, level_num=1)
    engine.level.goblins.clear()

    # 1. 未拔出武器时按 L 提示「先按 K 拿出武器!」
    assert engine.player.weapon_drawn is False
    assert engine.player.equipped_weapon_id == "dragonbone_broadsword"
    engine.handle_keydown(pygame.K_l)
    assert any("先按 K" in ft.text for ft in engine.floating_texts)
    assert engine.player.active_slash is None

    # 2. 按 K 拿出龙骨阔剑，再按 L 挥砍击败近身哥布林并劈碎石弹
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

    # 3. 按 J 释放炽炎龙息火球（冷却生效 + 2伤命中击杀精英哥布林）
    gob2 = Goblin(x=engine.player.x + 95.0, y=engine.player.y, patrol_left=80.0, patrol_right=500.0, tier="elite")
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

    # 4. 顶撞武器 ? 问号砖掉落专属烈焰龙牙大剑，拾取后按 K 循环切换两把专属武器
    wqb = QuestionBlock(x=engine.player.x - 24.0, y=engine.player.y - 120.0, reward="weapon", weapon_id="")
    engine.level.qblocks.append(wqb)
    engine.player.y = wqb.y + wqb.h + 70.0
    engine.player.vy = -520.0
    engine.player.on_ground = False
    for _ in range(4):
        engine.update(1 / 60)
    assert wqb.used is True
    assert len(engine.level.weapon_pickups) == 1

    wp = engine.level.weapon_pickups[0]
    engine.player.x, engine.player.y = wp.x, wp.y + 30.0
    engine.update(1 / 60)
    assert "flame_dragon_greatsword" in engine.player.weapons
    assert engine.player.equipped_weapon_id == "flame_dragon_greatsword"
    assert engine.player.weapon_drawn is True
    engine.handle_keydown(pygame.K_k)
    assert engine.player.equipped_weapon_id == "dragonbone_broadsword"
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

    # 第 1 关过关 -> STAGE_CLEAR -> 按 Enter 进入第 2 关（保留积分与专属武器并回复 +2 HP）
    engine = GameEngine(sound_enabled=False, seed=55, leaderboard_path=tmp_path / "prog_lb.json")
    engine.start_run(char_index=0, level_num=1)
    engine.player.unlock_weapon("golden_cheese_blade")
    engine.player.hp = 4
    engine.score = 600
    engine.player.x = engine.level.flagpole.x
    engine.player.y = engine.level.flagpole.base_y
    engine.update(1 / 60)
    assert engine.state == "STAGE_CLEAR"

    engine.handle_keydown(pygame.K_RETURN)
    assert engine.state == "PLAYING"
    assert engine.current_level == 2
    assert "golden_cheese_blade" in engine.player.weapons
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


def test_floating_step_and_moving_platform_smooth_landing_no_bounce_back(tmp_path: Path):
    """回归测试：浮空台阶、上下移动平台与厚实地面边缘皆可顺畅跳上站稳，绝不向后推挤弹回，且 ? 砖仍可从下方顶撞。"""
    engine = GameEngine(sound_enabled=False, seed=77, leaderboard_path=tmp_path / "lb.json")
    engine.start_run(char_index=2, level_num=1)
    engine.level.goblins.clear()
    engine.level.hazards.clear()

    # 1. 上下移动平台正在向上运动时，从左边缘斜跳上来不会向后弹回，且可稳稳站立随平台升降
    moving_y = Platform(400.0, -140.0, 192.0, 48.0, kind="moving", move_axis="y", move_range=52.8, move_speed=1.8)
    engine.level.platforms = [
        Platform(0.0, 0.0, 360.0, 96.0, kind="ground"),
        moving_y,
    ]
    engine.level.qblocks = []
    moving_y.dy = -3.0  # 模拟平台本帧刚向上移动 3px，脚部略低于平台上沿
    engine.player.x = 394.0
    engine.player.y = -137.0
    engine.player.prev_y = -142.0
    engine.player.vx = 260.0
    engine.player.vy = 60.0
    engine.player.on_ground = False
    engine.player.standing_platform = None

    engine.player.update(1 / 60, engine.level, move_left=False, move_right=True, hold_down=False)
    assert engine.player.on_ground is True
    assert engine.player.standing_platform is moving_y
    assert engine.player.x >= 394.0  # 绝不被向后弹回左侧
    assert engine.player.vx > 0.0

    # 站稳后跟随平台连续升降 30 帧不脱脚
    engine.player.x = 480.0
    for step in range(30):
        moving_y.update(step / 60.0, 1 / 60.0)
        engine.player.update(1 / 60.0, engine.level, move_left=False, move_right=False, hold_down=False)
        assert engine.player.on_ground is True
        assert engine.player.standing_platform is moving_y

    # 2. 浮空 brick/stone/crumble 台阶支持从下方/斜侧顺畅起跳穿过并站上平面
    for pkind in ("brick", "stone", "crumble"):
        step_plat = Platform(300.0, -110.0, 240.0, 48.0, kind=pkind)
        engine.level.platforms = [Platform(0.0, 0.0, 600.0, 96.0, kind="ground"), step_plat]
        engine.player.x = 310.0
        engine.player.y = -65.0
        engine.player.prev_y = -55.0
        engine.player.vx = 220.0
        engine.player.vy = -520.0
        engine.player.on_ground = False
        engine.player.standing_platform = None
        # 持续上升应顺利穿过浮空阶梯而不是被向下撞头或向后弹回
        for _ in range(18):
            engine.player.update(1 / 60.0, engine.level, move_left=False, move_right=True, hold_down=False)
        assert engine.player.x > 340.0
        # 下落后应稳稳站上台阶平面
        for _ in range(40):
            engine.player.update(1 / 60.0, engine.level, move_left=False, move_right=False, hold_down=False)
            if engine.player.on_ground and engine.player.standing_platform is step_plat:
                break
        assert engine.player.on_ground is True
        assert engine.player.standing_platform is step_plat

    # 3. 厚实 ground 台阶脚部边缘宽容：脚底距顶面 12px 内右移不向后撞墙，顺利踏上顶面
    high_ground = Platform(300.0, -100.0, 240.0, 96.0, kind="ground")
    engine.level.platforms = [Platform(0.0, 0.0, 260.0, 96.0, kind="ground"), high_ground]
    engine.player.x = 290.0
    engine.player.y = -90.0  # 脚底距顶面 10px（<= 18px 宽容）
    engine.player.prev_y = -94.0
    engine.player.vx = 260.0
    engine.player.vy = 40.0
    engine.player.on_ground = False
    engine.player.standing_platform = None
    engine.player.update(1 / 60.0, engine.level, move_left=False, move_right=True, hold_down=False)
    assert engine.player.on_ground is True
    assert engine.player.standing_platform is high_ground
    assert engine.player.x > 290.0

    # 4. ? 问号砖块仍可正常从下方顶撞出奖励
    qb = QuestionBlock(x=180.0, y=-140.0, reward="coins")
    engine.level.platforms = [Platform(0.0, 0.0, 500.0, 96.0, kind="ground")]
    engine.level.qblocks = [qb]
    engine.player.x = 204.0
    engine.player.y = qb.y + qb.h + 70.0
    engine.player.vx = 0.0
    engine.player.vy = -520.0
    engine.player.on_ground = False
    bumped_any = False
    for _ in range(5):
        _, bumped = engine.player.update(1 / 60.0, engine.level, move_left=False, move_right=False, hold_down=False)
        if qb in bumped:
            bumped_any = True
            break
    assert bumped_any is True


def test_all_platform_kinds_no_edge_bounce_and_zero_horizontal_lockup(tmp_path: Path):
    """回归测试：
    (a) 跳上所有平台类型（抬升 ground/平地 ground/brick/stone/oneway/moving_x/moving_y/crumble/qblock）左右边缘绝不向后弹回；
    (b) 着陆任意平台（含移动平台、碎裂砖、同高相邻接缝平台、问号砖及其附近）后按左/右键立刻流畅移动，绝不左右卡死；
    (c) 全部 1~10 关无抬升实心墙阻挡，且无问号砖卡在平台起跳边缘。
    """
    engine = GameEngine(sound_enabled=False, seed=88, leaderboard_path=tmp_path / "lb.json")
    engine.start_run(char_index=2, level_num=1)
    engine.level.goblins.clear()
    engine.level.hazards.clear()

    # (a) 逐一验证全部平台类型（左缘右跳 & 右缘左跳）均不向后弹飞或水平归零
    platform_cases = [
        ("elevated_ground", Platform(300.0, -120.0, 240.0, 96.0, kind="ground")),
        ("flat_ground", Platform(300.0, 0.0, 240.0, 96.0, kind="ground")),
        ("brick", Platform(300.0, -120.0, 240.0, 48.0, kind="brick")),
        ("stone", Platform(300.0, -120.0, 240.0, 48.0, kind="stone")),
        ("oneway", Platform(300.0, -120.0, 240.0, 48.0, kind="oneway")),
        ("moving_x", Platform(300.0, -120.0, 192.0, 48.0, kind="moving", move_axis="x", move_range=72.0, move_speed=1.6)),
        ("moving_y", Platform(300.0, -120.0, 192.0, 48.0, kind="moving", move_axis="y", move_range=52.8, move_speed=1.8)),
        ("crumble", Platform(300.0, -120.0, 192.0, 48.0, kind="crumble")),
    ]
    for label, plat in platform_cases:
        # 从左边缘接近顶面（脚低 14px）向右跳上 -> 绝不向左弹回
        engine.level.platforms = [Platform(0.0, 120.0, 900.0, 96.0, kind="ground"), plat]
        engine.level.qblocks = []
        engine.player.x = plat.x - 10.0
        engine.player.y = plat.y + 14.0
        engine.player.prev_y = plat.y + 10.0
        engine.player.vx = 280.0
        engine.player.vy = 40.0
        engine.player.on_ground = False
        engine.player.standing_platform = None
        engine.player.update(1 / 60.0, engine.level, move_left=False, move_right=True, hold_down=False)
        assert engine.player.x > plat.x - 10.0, f"{label} left-edge bounced backward"
        assert engine.player.vx > 0.0, f"{label} left-edge zeroed vx"
        assert engine.player.on_ground is True, f"{label} left-edge failed to land"

        # 从右边缘接近顶面（脚低 14px）向左跳上 -> 绝不向右弹回
        engine.player.x = plat.x + plat.w + 10.0
        engine.player.y = plat.y + 14.0
        engine.player.prev_y = plat.y + 10.0
        engine.player.vx = -280.0
        engine.player.vy = 40.0
        engine.player.on_ground = False
        engine.player.standing_platform = None
        engine.player.update(1 / 60.0, engine.level, move_left=True, move_right=False, hold_down=False)
        assert engine.player.x < plat.x + plat.w + 10.0, f"{label} right-edge bounced backward"
        assert engine.player.vx < 0.0, f"{label} right-edge zeroed vx"
        assert engine.player.on_ground is True, f"{label} right-edge failed to land"

        # (b) 着陆在该平台正中后，左右连续移动均立刻顺畅响应（零水平卡死）
        plat.crumble_state = "solid"
        plat.crumble_timer = 0.0
        engine.player.x = plat.x + plat.w * 0.5
        engine.player.y = float(plat.rect.top)
        engine.player.vx = 0.0
        engine.player.vy = 0.0
        engine.player.on_ground = True
        engine.player.standing_platform = plat
        rel_start = engine.player.x - plat.x
        for step in range(8):
            plat.update(step / 60.0, 1 / 60.0)
            engine.player.update(1 / 60.0, engine.level, move_left=False, move_right=True, hold_down=False)
        rel_after_right = engine.player.x - plat.x
        assert rel_after_right > rel_start + 10.0 and engine.player.vx > 150.0, f"{label} locked moving right after landing"
        for step in range(8, 22):
            plat.update(step / 60.0, 1 / 60.0)
            engine.player.update(1 / 60.0, engine.level, move_left=True, move_right=False, hold_down=False)
        rel_after_left = engine.player.x - plat.x
        assert rel_after_left < rel_after_right - 15.0 and engine.player.vx < -150.0, f"{label} locked moving left after landing"

    # (a)+(b) ? 问号砖左右边缘跳上不弹回 + 站上抖动中的 ? 砖后左右移动不卡死
    qb = QuestionBlock(x=320.0, y=-148.8, reward="coins")
    engine.level.platforms = [Platform(0.0, 0.0, 700.0, 96.0, kind="ground")]
    engine.level.qblocks = [qb]
    engine.player.x = qb.x - 10.0
    engine.player.y = qb.y + 14.0
    engine.player.prev_y = qb.y + 10.0
    engine.player.vx = 260.0
    engine.player.vy = 30.0
    engine.player.on_ground = False
    engine.player.standing_platform = None
    engine.player.update(1 / 60.0, engine.level, move_left=False, move_right=True, hold_down=False)
    assert engine.player.x > qb.x - 10.0 and engine.player.vx > 0.0 and engine.player.on_ground is True

    # 问号砖弹跳动画期间站在其顶部向左右走均不卡死
    qb.trigger_bump()
    qb.update(1 / 60.0)
    engine.player.x = qb.x + 24.0
    engine.player.y = float(qb.rect.top)
    engine.player.vx = 0.0
    engine.player.vy = 0.0
    engine.player.on_ground = True
    engine.player.standing_platform = None
    x0 = engine.player.x
    for _ in range(5):
        qb.update(1 / 60.0)
        engine.player.update(1 / 60.0, engine.level, move_left=False, move_right=True, hold_down=False)
    assert engine.player.x > x0 + 8.0
    x1 = engine.player.x
    for _ in range(10):
        qb.update(1 / 60.0)
        engine.player.update(1 / 60.0, engine.level, move_left=True, move_right=False, hold_down=False)
    assert engine.player.x < x1 - 12.0

    # (b) 同高度相邻接缝实心地面平台：跨过接缝左右自由行走绝不卡死
    g_left = Platform(0.0, 0.0, 240.0, 96.0, kind="ground")
    g_right = Platform(240.0, 0.0, 240.0, 96.0, kind="ground")
    engine.level.platforms = [g_left, g_right]
    engine.level.qblocks = []
    engine.player.x = 210.0
    engine.player.y = 0.0
    engine.player.vx = 0.0
    engine.player.vy = 0.0
    engine.player.on_ground = True
    engine.player.standing_platform = g_left
    for _ in range(18):
        engine.player.update(1 / 60.0, engine.level, move_left=False, move_right=True, hold_down=False)
    assert engine.player.x > 265.0 and engine.player.standing_platform is g_right
    for _ in range(30):
        engine.player.update(1 / 60.0, engine.level, move_left=True, move_right=False, hold_down=False)
    assert engine.player.x < 200.0 and engine.player.standing_platform is g_left

    # (c) 全部 1~10 关：所有抬升台阶均为 passthrough_ledge，且所有问号砖距离右侧起跳边缘 >= 80px
    for lv_num in range(1, TOTAL_LEVELS + 1):
        lv = build_level(lv_num)
        for plat in lv.platforms:
            if plat.y < -1.0:
                assert plat.is_passthrough_ledge is True
        for block in lv.qblocks:
            for plat in lv.platforms:
                if plat.x <= block.x <= plat.x + plat.w and 0.0 < (plat.y - block.y) < 200.0:
                    right_clearance = (plat.x + plat.w) - (block.x + block.w)
                    assert right_clearance >= 80.0, f"Lv{lv_num} qblock too close to right takeoff edge: {right_clearance}"


