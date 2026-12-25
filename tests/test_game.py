"""奶龙独轮车：百米爬升跑酷 — 自动化测试套件。"""

from __future__ import annotations

import io
import os
import wave

import pygame
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from game.audio import SoundManager, generate_bgm_wav, generate_sfx_wavs
from game.characters import CHARACTERS
from game.config import MAX_ALTITUDE, MAX_HP, NUM_LANES, SCREEN_HEIGHT, SCREEN_WIDTH
from game.engine import GameEngine, run_smoke_test
from game.fonts import get_font_manager, resolve_chinese_font_path
from game.obstacles import Obstacle, ObstacleSpawner


@pytest.fixture(scope="module", autouse=True)
def pygame_headless_session():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    pygame.init()
    yield
    pygame.quit()


def test_five_selectable_characters():
    assert len(CHARACTERS) == 5
    names = [c.name for c in CHARACTERS]
    assert names == ["奶龙", "奶蛙", "奶猫", "奶兔", "奶熊"]

    engine = GameEngine(sound_enabled=False, seed=1)
    engine.handle_keydown(pygame.K_RETURN)
    assert engine.state == "CHAR_SELECT"

    seen = []
    for _ in range(5):
        seen.append(CHARACTERS[engine.selected_char_index].name)
        engine.handle_keydown(pygame.K_RIGHT)
    assert seen == names
    # 循环回到首位
    assert engine.selected_char_index == 0


def test_controls_lane_switch_jump_and_horizontal_speed():
    engine = GameEngine(sound_enabled=False, seed=7)
    engine.start_run(char_index=0, seed=7)
    assert engine.player.target_lane == 1

    # 上/下切轨
    engine.handle_keydown(pygame.K_UP)
    assert engine.player.target_lane == 0
    engine.handle_keydown(pygame.K_DOWN)
    engine.handle_keydown(pygame.K_DOWN)
    assert engine.player.target_lane == 2

    # 空格跳跃 + 二段跳
    engine.handle_keydown(pygame.K_SPACE)
    engine.update(1.0 / 60.0)
    assert engine.player.jump_z > 0.0
    assert engine.player.jumps_used == 1
    engine.handle_keydown(pygame.K_SPACE)
    engine.update(1.0 / 60.0)
    assert engine.player.jumps_used == 2

    # 右键加速前倾，左键刹车后仰
    start_x = engine.player.x
    engine.handle_keydown(pygame.K_RIGHT)
    for _ in range(15):
        engine.update(1.0 / 60.0)
    assert engine.player.speed_mult > 1.05
    assert engine.player.x > start_x
    engine.handle_keyup(pygame.K_RIGHT)

    accel_x = engine.player.x
    engine.handle_keydown(pygame.K_LEFT)
    for _ in range(25):
        engine.update(1.0 / 60.0)
    assert engine.player.speed_mult < 0.95
    assert engine.player.x < accel_x
    engine.handle_keyup(pygame.K_LEFT)

    # 暂停与静音切换
    engine.handle_keydown(pygame.K_p)
    assert engine.state == "PAUSED"
    engine.handle_keydown(pygame.K_p)
    assert engine.state == "PLAYING"
    muted_before = engine.sound.muted
    engine.handle_keydown(pygame.K_m)
    assert engine.sound.muted is (not muted_before)


def test_obstacle_spawner_fairness_guarantee():
    spawner = ObstacleSpawner(seed=123)
    hazard_kinds = {"spike", "pendulum_hammer", "smash_hammer"}
    for step in range(120):
        altitude = (step / 120.0) * 95.0
        wave = spawner.generate_wave(altitude=altitude, spawn_x=1300.0)
        blocked_lanes = {ob.lane for ob in wave if ob.kind in hazard_kinds}
        # 硬性公平保障：绝不能同时封死全部 3 条轨道
        assert len(blocked_lanes) < NUM_LANES
        assert len(blocked_lanes) >= 1


def test_spike_and_hammer_collisions():
    # 地刺：低空撞击，跳起可越过
    spike = Obstacle(kind="spike", x=320.0, lane=1)
    assert spike.collides_with_player(320.0, 1.0, 0.0) is True
    assert spike.collides_with_player(320.0, 1.0, 65.0) is False
    assert spike.collides_with_player(320.0, 0.0, 0.0) is False

    # 重击锤：待机不伤人，impact 窗口命中
    smash = Obstacle(kind="smash_hammer", x=320.0, lane=1, cycle_period=2.0, phase=0.0)
    smash.timer = 0.2  # idle
    assert smash.smash_state() == "idle"
    assert smash.collides_with_player(320.0, 1.0, 0.0) is False
    smash.timer = 1.62  # impact (p = 0.81)
    assert smash.smash_state() == "impact"
    assert smash.collides_with_player(320.0, 1.0, 0.0) is True

    # 摆荡锤：角度为 0（最低点正下方）时命中
    pend = Obstacle(kind="pendulum_hammer", x=320.0, lane=1, phase=0.0, timer=0.0)
    assert pend.collides_with_player(320.0, 1.0, 0.0) is True
    assert pend.collides_with_player(320.0, 2.0, 0.0) is False


def test_altitude_milestones_victory_and_game_over():
    engine = GameEngine(sound_enabled=False, seed=99)
    engine.start_run(char_index=2, seed=99)

    # 正常爬升增加海拔
    for _ in range(30):
        engine.update(1.0 / 60.0)
    assert engine.altitude > 0.0

    # 依次跨越里程碑并最终登顶 100m
    engine._advance_altitude(30.0)
    assert 25 in engine.milestones_reached
    engine._advance_altitude(50.0)
    assert {25, 50, 75}.issubset(engine.milestones_reached)
    engine._advance_altitude(30.0)
    assert engine.altitude == MAX_ALTITUDE
    assert engine.state == "VICTORY"

    # 3 颗爱心归零触发 GAME_OVER（验证无敌帧防连扣）
    engine.start_run(char_index=1, seed=100)
    assert engine.player.hp == MAX_HP
    for expected_hp in (2, 1, 0):
        engine.player.invuln_timer = 0.0
        engine.player.jump_z = 0.0
        engine.player.lane_f = 1.0
        engine.obstacles = [Obstacle(kind="spike", x=engine.player.x, lane=1)]
        engine.update(1.0 / 60.0)
        assert engine.player.hp == expected_hp
    assert engine.state == "GAME_OVER"


def test_procedural_audio_and_chinese_font():
    sfx = generate_sfx_wavs()
    required = {
        "jump",
        "double_jump",
        "lane_switch",
        "star_pickup",
        "boost",
        "hit",
        "hammer_slam",
        "milestone",
        "victory",
        "game_over",
    }
    assert required.issubset(sfx.keys())
    for name, payload in sfx.items():
        with wave.open(io.BytesIO(payload), "rb") as wf:
            assert wf.getnchannels() == 1
            assert wf.getnframes() > 0, f"empty wav for {name}"

    bgm = generate_bgm_wav()
    with wave.open(io.BytesIO(bgm), "rb") as wf:
        assert wf.getnframes() > 22050 * 4  # 至少 4 秒循环旋律

    # SoundManager 在无头 dummy 驱动下绝不崩溃
    sm = SoundManager(enabled=True)
    sm.play("jump")
    sm.toggle_mute()

    # Windows 中文字体解析成功且可渲染中文文本
    font_path = resolve_chinese_font_path(bold=False)
    assert font_path is not None and os.path.isfile(font_path)
    font = get_font_manager().get(24, bold=True)
    rendered = font.render("奶龙独轮车：百米爬升跑酷", True, (255, 255, 255))
    assert rendered.get_width() > 80 and rendered.get_height() > 16


def test_headless_render_and_smoke_test():
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    engine = GameEngine(sound_enabled=False, seed=2026)

    for state_action in (
        lambda: None,  # TITLE
        lambda: engine.handle_keydown(pygame.K_RETURN),  # CHAR_SELECT
        lambda: engine.handle_keydown(pygame.K_RETURN),  # PLAYING
        lambda: engine.handle_keydown(pygame.K_p),       # PAUSED
    ):
        state_action()
        engine.update(1.0 / 60.0)
        engine.render(surf)

    assert run_smoke_test() == 0
