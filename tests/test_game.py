"""奶龙独轮车 v2.0：像素百米攀登 — 完整自动化测试套件。"""

from __future__ import annotations

import io
import os
import wave
from pathlib import Path

import pygame
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from game.audio import SoundManager, generate_bgm_wav, generate_sfx_wavs
from game.characters import CHARACTERS, get_character_sprite
from game.config import (
    COINS_PER_POWERUP,
    HEAL_FULL_BONUS_SCORE,
    MAX_ALTITUDE,
    MAX_HP,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SPEED_BOOST_DURATION,
    SHIELD_DURATION,
)
from game.engine import GameEngine, run_smoke_test
from game.fonts import get_font_manager, resolve_chinese_font_path
from game.leaderboard import LeaderboardManager
from game.level import Hazard, PowerUpItem, build_level
from game.pixel_art import get_pixel_atlas


@pytest.fixture(scope="module", autouse=True)
def pygame_headless_session():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    pygame.init()
    yield
    pygame.quit()


def test_five_pixel_characters_and_sprites(tmp_path: Path):
    assert len(CHARACTERS) == 5
    names = [c.name for c in CHARACTERS]
    assert names == ["奶鼠", "奶蛙", "奶龙", "奶猫", "奶兔"]

    # 验证每位角色都能生成双帧像素组合精灵与左右翻转精灵
    for spec in CHARACTERS:
        s0 = get_character_sprite(spec.id, anim_frame=0, wheel_frame=0, scale=3, facing_left=False)
        s1 = get_character_sprite(spec.id, anim_frame=1, wheel_frame=2, scale=3, facing_left=True)
        assert s0.get_width() >= 60 and s0.get_height() >= 80
        assert s1.get_size() == s0.get_size()

    # 选人界面循环切换全部 5 位角色
    engine = GameEngine(sound_enabled=False, seed=1, leaderboard_path=tmp_path / "lb.json")
    engine.handle_keydown(pygame.K_RETURN)
    assert engine.state == "CHAR_SELECT"
    seen = []
    for _ in range(5):
        seen.append(CHARACTERS[engine.selected_char_index].name)
        engine.handle_keydown(pygame.K_RIGHT)
    assert seen == names
    assert engine.selected_char_index == 0

    # 验证像素图集瓦片与图标尺寸
    atlas = get_pixel_atlas()
    assert atlas.grass_brick.get_size() == (48, 48)
    assert len(atlas.question_frames) == 3
    assert len(atlas.coin_frames) == 4
    assert set(atlas.powerups.keys()) == {"speed", "heal", "shield"}


def test_platforming_movement_jump_double_jump_qblock_and_fall_recovery(tmp_path: Path):
    engine = GameEngine(sound_enabled=False, seed=7, leaderboard_path=tmp_path / "lb.json")
    engine.start_run(char_index=0)
    assert engine.player.hp == MAX_HP == 7

    # 水平向右移动并保持落地
    start_x = engine.player.x
    engine.handle_keydown(pygame.K_RIGHT)
    for _ in range(15):
        engine.update(1 / 60)
    assert engine.player.x > start_x + 20.0
    assert engine.player.on_ground is True
    engine.handle_keyup(pygame.K_RIGHT)

    # 跳跃 + 二段跳
    ground_y = engine.player.y
    engine.handle_keydown(pygame.K_SPACE)
    engine.update(1 / 60)
    assert engine.player.on_ground is False
    assert engine.player.jumps_used == 1
    assert engine.player.y < ground_y

    for _ in range(10):
        engine.update(1 / 60)
    engine.handle_keydown(pygame.K_UP)
    engine.update(1 / 60)
    assert engine.player.jumps_used == 2

    # 自然落回起点地面
    for _ in range(90):
        engine.update(1 / 60)
    assert engine.player.on_ground is True

    # 顶撞 ? 问号砖块获得奖励
    qb = engine.level.qblocks[0]
    assert qb.used is False
    coins_before = engine.coins
    engine.player.x = qb.x + qb.w * 0.5
    engine.player.y = qb.y + qb.h + 70.0
    engine.player.vy = -520.0
    engine.player.on_ground = False
    for _ in range(4):
        engine.update(1 / 60)
    assert qb.used is True
    assert engine.coins > coins_before

    # 跌落深渊触发公平复活：扣 1 颗爱心并回到安全平台
    hp_before = engine.player.hp
    safe_x, safe_y = engine.player.safe_x, engine.player.safe_y
    engine.player.invuln_timer = 0.0
    engine.player.y = safe_y + 500.0
    engine.update(1 / 60)
    assert engine.player.hp == hp_before - 1
    assert engine.state == "PLAYING"
    assert abs(engine.player.x - safe_x) < 1.0
    assert abs(engine.player.y - safe_y) < 1.0


def test_max_hp_seven_damage_and_heal_cap(tmp_path: Path):
    assert MAX_HP == 7
    engine = GameEngine(sound_enabled=False, seed=11, leaderboard_path=tmp_path / "lb.json")
    engine.start_run(char_index=1)
    assert engine.player.hp == 7

    # 满血吃加血道具：血量上限保持 7 并给 +300 满血奖励分
    score_before = engine.score
    engine.apply_powerup(PowerUpItem(x=200, y=0, kind="heal"))
    assert engine.player.hp == 7
    assert engine.score >= score_before + HEAL_FULL_BONUS_SCORE

    # 受伤扣血后，吃加血道具恢复 +1 心且不超过 7
    assert engine.player.take_damage() == "damaged"
    assert engine.player.hp == 6
    engine.apply_powerup(PowerUpItem(x=200, y=0, kind="heal"))
    assert engine.player.hp == 7


def test_coins_spawn_powerup_and_all_three_powerups(tmp_path: Path):
    engine = GameEngine(sound_enabled=False, seed=22, leaderboard_path=tmp_path / "lb.json")
    engine.start_run(char_index=0)
    assert len(engine.level.powerups) == 0

    # 收集 9 枚金币尚未刷道具，第 10 枚触发道具生成并重置进度槽
    for _ in range(COINS_PER_POWERUP - 1):
        res = engine.add_coins(1, engine.player.x, engine.player.y - 30)
        assert res is None
    assert engine.coin_gauge == COINS_PER_POWERUP - 1

    spawned = engine.add_coins(1, engine.player.x, engine.player.y - 30)
    assert spawned is not None
    assert engine.coin_gauge == 0
    assert spawned in engine.level.powerups
    assert spawned.kind in ("speed", "heal", "shield")

    # 1. 加速道具
    engine.apply_powerup(PowerUpItem(x=200, y=0, kind="speed"))
    assert engine.player.has_speed_boost is True
    assert engine.player.speed_boost_timer == pytest.approx(SPEED_BOOST_DURATION)

    # 2. 护盾道具：抵挡一次陷阱伤害且不扣血
    engine.apply_powerup(PowerUpItem(x=200, y=0, kind="shield"))
    assert engine.player.has_shield is True
    assert engine.player.shield_timer == pytest.approx(SHIELD_DURATION)
    hp_before = engine.player.hp
    engine.player.invuln_timer = 0.0
    engine.level.hazards.append(Hazard(kind="spike", x=engine.player.x - 24, y=engine.player.y))
    engine.update(1 / 60)
    assert engine.player.hp == hp_before  # 护盾完美挡下
    assert engine.player.has_shield is False


def test_hazards_flagpole_victory_and_zero_hp_game_over(tmp_path: Path):
    lb_path = tmp_path / "lb.json"
    engine = GameEngine(sound_enabled=False, seed=33, leaderboard_path=lb_path)
    engine.start_run(char_index=2)

    # 验证关卡包含全部机关、检查点与 100m 旗杆
    lv = build_level()
    kinds = {h.kind for h in lv.hazards}
    assert {"spike", "pendulum_hammer", "smash_hammer"}.issubset(kinds)
    assert [cp.altitude_m for cp in lv.checkpoints] == [25, 50, 75]

    # 重击锤待机不致命，impact 窗口致命
    smash = Hazard(kind="smash_hammer", x=300, y=0, ceiling_y=-180, cycle_period=2.0, phase=0.0)
    smash.timer = 0.2
    assert smash.is_lethal_now() is False
    smash.timer = 1.64  # p = 0.82 -> impact
    assert smash.smash_state() == "impact"
    assert smash.is_lethal_now() is True

    # 摆荡锤最低点可与玩家相交
    pend = Hazard(kind="pendulum_hammer", x=300, y=-132, arm_len=132, phase=0.0, timer=0.0)
    hx, hy = pend.pendulum_head_pos()
    assert abs(hx - 300.0) < 1e-4 and abs(hy - 0.0) < 1e-4

    # 100m 旗杆胜利 + 自动写入排行榜
    engine.player.x = engine.level.flagpole.x
    engine.player.y = engine.level.flagpole.base_y
    engine.update(1 / 60)
    assert engine.state == "VICTORY"
    assert engine.altitude == MAX_ALTITUDE
    assert engine.last_rank == 1
    assert engine.last_is_new_record is True

    # 7 颗爱心全部扣完触发 GAME_OVER
    engine.start_run(char_index=3)
    for expected in range(MAX_HP - 1, -1, -1):
        engine.player.invuln_timer = 0.0
        engine.level.hazards = [Hazard(kind="spike", x=engine.player.x - 24, y=engine.player.y)]
        engine.update(1 / 60)
        assert engine.player.hp == expected
    assert engine.state == "GAME_OVER"


def test_leaderboard_persistence_sorting_and_top10_cap(tmp_path: Path):
    lb_file = tmp_path / "subdir" / "leaderboard.json"
    lb = LeaderboardManager(path=lb_file)
    assert lb.entries == []

    # 写入 12 条不同海拔、登顶、积分与用时的成绩
    lb.record_run(char_id="naishu", char_name="奶鼠", altitude=60.0, score=2000, elapsed_time=45.0, coins=18)
    lb.record_run(char_id="naiwa", char_name="奶蛙", altitude=100.0, score=3500, elapsed_time=62.0, coins=25)
    lb.record_run(char_id="nailong", char_name="奶龙", altitude=100.0, score=3500, elapsed_time=54.0, coins=24)
    lb.record_run(char_id="naimao", char_name="奶猫", altitude=100.0, score=4100, elapsed_time=70.0, coins=32)
    for i in range(8):
        lb.record_run(
            char_id="naitu",
            char_name="奶兔",
            altitude=15.0 + i * 5.0,
            score=400 + i * 100,
            elapsed_time=30.0 + i,
            coins=i,
        )

    assert lb_file.is_file()
    # 重新加载持久化 JSON，验证 Top 10 上限与排序优先级
    reloaded = LeaderboardManager(path=lb_file)
    assert len(reloaded.entries) == 10
    # 规则：登顶优先 -> 海拔降序 -> 积分降序 -> 用时升序
    assert reloaded.entries[0].char_name == "奶猫"   # 100m, 4100分
    assert reloaded.entries[1].char_name == "奶龙"   # 100m, 3500分, 54s（快于奶蛙 62s）
    assert reloaded.entries[2].char_name == "奶蛙"   # 100m, 3500分, 62s
    assert reloaded.entries[3].char_name == "奶鼠"   # 60m 未登顶最高


def test_procedural_audio_chinese_font_and_all_screens_render(tmp_path: Path):
    sfx = generate_sfx_wavs()
    required = {
        "jump",
        "double_jump",
        "spring_bounce",
        "coin",
        "block_bump",
        "powerup_spawn",
        "powerup_speed",
        "powerup_heal",
        "powerup_shield",
        "shield_block",
        "hit",
        "hammer_slam",
        "checkpoint",
        "victory",
        "game_over",
    }
    assert required.issubset(sfx.keys())
    for name, payload in sfx.items():
        with wave.open(io.BytesIO(payload), "rb") as wf:
            assert wf.getnchannels() == 1 and wf.getnframes() > 0, f"bad wav: {name}"

    bgm = generate_bgm_wav()
    with wave.open(io.BytesIO(bgm), "rb") as wf:
        assert wf.getnframes() > 22050 * 4

    sm = SoundManager(enabled=True)
    sm.play("coin")
    sm.toggle_mute()

    font_path = resolve_chinese_font_path(bold=False)
    assert font_path is not None and os.path.isfile(font_path)
    rendered = get_font_manager().get(24, bold=True).render("奶龙独轮车 v2.0", False, (255, 255, 255))
    assert rendered.get_width() > 60

    # 无头渲染所有 7 个游戏状态画面
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    engine = GameEngine(sound_enabled=False, seed=2026, leaderboard_path=tmp_path / "render_lb.json")

    engine.render(surf)  # TITLE
    engine.handle_keydown(pygame.K_l)
    assert engine.state == "LEADERBOARD"
    engine.render(surf)  # LEADERBOARD
    engine.handle_keydown(pygame.K_ESCAPE)

    engine.handle_keydown(pygame.K_RETURN)
    assert engine.state == "CHAR_SELECT"
    engine.render(surf)  # CHAR_SELECT

    engine.handle_keydown(pygame.K_RETURN)
    assert engine.state == "PLAYING"
    engine.apply_powerup(PowerUpItem(x=200, y=0, kind="speed"))
    engine.apply_powerup(PowerUpItem(x=200, y=0, kind="shield"))
    engine.update(1 / 60)
    engine.render(surf)  # PLAYING (含护盾+加速HUD)

    engine.handle_keydown(pygame.K_p)
    assert engine.state == "PAUSED"
    engine.render(surf)  # PAUSED

    engine.handle_keydown(pygame.K_p)
    engine._finish_run(victory=True)
    assert engine.state == "VICTORY"
    engine.render(surf)  # VICTORY

    engine.start_run(char_index=4)
    engine._finish_run(victory=False)
    assert engine.state == "GAME_OVER"
    engine.render(surf)  # GAME_OVER

    assert run_smoke_test() == 0
