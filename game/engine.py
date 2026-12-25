"""核心游戏引擎状态机、输入控制、碰撞判定、里程碑与无头冒烟测试。"""

from __future__ import annotations

import os
import random

import pygame

from .audio import SoundManager
from .characters import CHARACTERS
from .config import (
    BASE_SCROLL_SPEED,
    BOOST_ALTITUDE_BONUS,
    CORAL_RED,
    FPS,
    GOLD_ACCENT,
    MAX_ALTITUDE,
    MAX_SCROLL_SPEED,
    METERS_PER_PIXEL,
    MILESTONES,
    MINT_GREEN,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    WINDOW_TITLE,
    track_surface_y,
)
from .entities import FloatingText, Particle, Player, spawn_burst_particles
from .obstacles import Obstacle, ObstacleSpawner
from .renderer import GameRenderer


class GameEngine:
    """完整的跑酷爬升游戏状态机，同时支持实时 GUI 运行与确定性无头步进测试。"""

    def __init__(self, *, sound_enabled: bool = True, seed: int | None = None) -> None:
        self.rng = random.Random(seed)
        self.sound = SoundManager(enabled=sound_enabled)
        self.renderer = GameRenderer()
        self.spawner = ObstacleSpawner(seed=seed)

        self.state = "TITLE"  # TITLE | CHAR_SELECT | PLAYING | PAUSED | VICTORY | GAME_OVER
        self.selected_char_index = 0
        self.player = Player(char_index=0)

        self.time = 0.0
        self.run_time = 0.0
        self.world_px = 0.0
        self.altitude = 0.0
        self.best_altitude = 0.0
        self.score = 0
        self.stars = 0
        self.milestones_reached: set[int] = set()
        self.milestone_banner_text = ""
        self.milestone_banner_timer = 0.0

        self.obstacles: list[Obstacle] = []
        self.particles: list[Particle] = []
        self.floating_texts: list[FloatingText] = []
        self.shake_timer = 0.0
        self.shake_intensity = 0.0
        self.dust_accum = 0.0

        self.held_left = False
        self.held_right = False
        self.running = True

    def current_base_speed(self) -> float:
        progress = max(0.0, min(1.0, self.altitude / MAX_ALTITUDE))
        return BASE_SCROLL_SPEED + (MAX_SCROLL_SPEED - BASE_SCROLL_SPEED) * progress

    def start_run(self, char_index: int | None = None, seed: int | None = None) -> None:
        if char_index is not None:
            self.selected_char_index = char_index % len(CHARACTERS)
        self.player = Player(char_index=self.selected_char_index)
        self.spawner.reset(seed=seed)
        self.obstacles.clear()
        self.particles.clear()
        self.floating_texts.clear()

        self.run_time = 0.0
        self.world_px = 0.0
        self.altitude = 0.0
        self.score = 0
        self.stars = 0
        self.milestones_reached.clear()
        self.milestone_banner_text = ""
        self.milestone_banner_timer = 0.0
        self.shake_timer = 0.0
        self.held_left = False
        self.held_right = False
        self.state = "PLAYING"
        self.sound.start_bgm()

    def trigger_shake(self, duration: float, intensity: float) -> None:
        self.shake_timer = max(self.shake_timer, duration)
        self.shake_intensity = max(self.shake_intensity, intensity)

    def shake_offset(self) -> tuple[int, int]:
        if self.shake_timer <= 0.0:
            return (0, 0)
        mag = int(self.shake_intensity * min(1.0, self.shake_timer * 4.0))
        if mag <= 0:
            return (0, 0)
        return (self.rng.randint(-mag, mag), self.rng.randint(-mag, mag))

    def handle_keydown(self, key: int) -> None:
        if key == pygame.K_m:
            self.sound.toggle_mute()
            return

        if self.state == "TITLE":
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self.state = "CHAR_SELECT"
                self.sound.play("ui_confirm")
            elif key == pygame.K_ESCAPE:
                self.running = False
            return

        if self.state == "CHAR_SELECT":
            if key in (pygame.K_LEFT, pygame.K_a):
                self.selected_char_index = (self.selected_char_index - 1) % len(CHARACTERS)
                self.sound.play("ui_select")
            elif key in (pygame.K_RIGHT, pygame.K_d):
                self.selected_char_index = (self.selected_char_index + 1) % len(CHARACTERS)
                self.sound.play("ui_select")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self.sound.play("ui_confirm")
                self.start_run(self.selected_char_index)
            elif key == pygame.K_ESCAPE:
                self.state = "TITLE"
                self.sound.play("ui_select")
            return

        if self.state == "PLAYING":
            if key in (pygame.K_UP, pygame.K_w):
                if self.player.switch_lane(-1):
                    self.sound.play("lane_switch")
                    spawn_burst_particles(
                        self.particles,
                        self.player.x,
                        self.player.ground_y,
                        CHARACTERS[self.player.char_index].trail_color,
                        count=7,
                        speed=120.0,
                        rng=self.rng,
                    )
            elif key in (pygame.K_DOWN, pygame.K_s):
                if self.player.switch_lane(1):
                    self.sound.play("lane_switch")
                    spawn_burst_particles(
                        self.particles,
                        self.player.x,
                        self.player.ground_y,
                        CHARACTERS[self.player.char_index].trail_color,
                        count=7,
                        speed=120.0,
                        rng=self.rng,
                    )
            elif key == pygame.K_SPACE:
                self.player.request_jump()
            elif key in (pygame.K_LEFT, pygame.K_a):
                self.held_left = True
            elif key in (pygame.K_RIGHT, pygame.K_d):
                self.held_right = True
            elif key in (pygame.K_p, pygame.K_ESCAPE):
                self.state = "PAUSED"
                self.sound.play("ui_select")
            elif key == pygame.K_r:
                self.start_run(self.selected_char_index)
            return

        if self.state == "PAUSED":
            if key in (pygame.K_p, pygame.K_ESCAPE, pygame.K_RETURN):
                self.state = "PLAYING"
                self.sound.play("ui_select")
            elif key == pygame.K_r:
                self.start_run(self.selected_char_index)
            elif key == pygame.K_c:
                self.state = "CHAR_SELECT"
                self.sound.play("ui_select")
            return

        if self.state in ("VICTORY", "GAME_OVER"):
            if key in (pygame.K_RETURN, pygame.K_r, pygame.K_SPACE):
                self.sound.play("ui_confirm")
                self.start_run(self.selected_char_index)
            elif key == pygame.K_c:
                self.state = "CHAR_SELECT"
                self.sound.play("ui_select")
            elif key == pygame.K_ESCAPE:
                self.state = "TITLE"
                self.sound.play("ui_select")

    def handle_keyup(self, key: int) -> None:
        if key in (pygame.K_LEFT, pygame.K_a):
            self.held_left = False
        elif key in (pygame.K_RIGHT, pygame.K_d):
            self.held_right = False

    def update(self, dt: float) -> None:
        dt = min(dt, 0.05)
        self.time += dt
        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
        if self.milestone_banner_timer > 0.0:
            self.milestone_banner_timer = max(0.0, self.milestone_banner_timer - dt)

        # 标题或选人界面让背景缓慢滚动营造动感
        if self.state in ("TITLE", "CHAR_SELECT"):
            self.world_px += 110.0 * dt
            return

        # 粒子与漂浮字在胜利/失败状态依然继续飘动
        self.particles = [pt for pt in self.particles if pt.update(dt)]
        self.floating_texts = [ft for ft in self.floating_texts if ft.update(dt)]

        if self.state != "PLAYING":
            return

        self.run_time += dt
        base_speed = self.current_base_speed()
        jump_event = self.player.update(dt, self.held_left, self.held_right, base_speed)
        spec = CHARACTERS[self.player.char_index]

        if jump_event == "jump":
            self.sound.play("jump")
            spawn_burst_particles(
                self.particles, self.player.x, self.player.ground_y, spec.trail_color, count=9, speed=140.0, rng=self.rng
            )
        elif jump_event == "double_jump":
            self.sound.play("double_jump")
            self.particles.append(
                Particle(
                    x=self.player.x,
                    y=self.player.screen_y,
                    vx=0.0,
                    vy=0.0,
                    radius=18.0,
                    color=GOLD_ACCENT,
                    life=0.28,
                    max_life=0.28,
                    gravity=0.0,
                    shape="ring",
                )
            )
            spawn_burst_particles(
                self.particles, self.player.x, self.player.screen_y, GOLD_ACCENT, count=10, speed=175.0, rng=self.rng
            )
        elif jump_event == "land":
            spawn_burst_particles(
                self.particles, self.player.x, self.player.ground_y, (238, 224, 198), count=6, speed=95.0, rng=self.rng
            )

        scroll_speed = base_speed * self.player.speed_mult
        dx = scroll_speed * dt
        self.world_px += dx
        self._advance_altitude(dx * METERS_PER_PIXEL)

        # 轮胎行驶尾尘特效
        if self.player.is_grounded:
            self.dust_accum += dt
            if self.dust_accum >= 0.08:
                self.dust_accum = 0.0
                self.particles.append(
                    Particle(
                        x=self.player.x - 14.0,
                        y=self.player.ground_y - 2.0,
                        vx=-scroll_speed * 0.35,
                        vy=self.rng.uniform(-45.0, -15.0),
                        radius=self.rng.uniform(3.0, 5.5),
                        color=spec.trail_color,
                        life=0.32,
                        max_life=0.32,
                        gravity=60.0,
                    )
                )

        # 生成并推进障碍物
        self.obstacles.extend(self.spawner.update(dx, self.altitude))
        for ob in self.obstacles:
            slammed = ob.update(dt, scroll_speed)
            if slammed and 0.0 <= ob.x <= SCREEN_WIDTH:
                self.sound.play("hammer_slam")
                self.trigger_shake(0.16, 6.0)
                gy = track_surface_y(ob.x, float(ob.lane))
                spawn_burst_particles(
                    self.particles, ob.x, gy, (218, 206, 188), count=10, speed=180.0, rng=self.rng
                )

        self._resolve_collisions()
        self.obstacles = [ob for ob in self.obstacles if ob.x > -140.0 and not ob.collected]

        # 爬升基础积分
        self.score = max(self.score, int(self.altitude * 25) + self.stars * 100)

    def _advance_altitude(self, delta_m: float) -> None:
        self.altitude = min(MAX_ALTITUDE, self.altitude + delta_m)
        self.best_altitude = max(self.best_altitude, self.altitude)

        for m in MILESTONES:
            if self.altitude >= m and m not in self.milestones_reached:
                self.milestones_reached.add(m)
                if m < int(MAX_ALTITUDE):
                    self.sound.play("milestone")
                    self.milestone_banner_text = f"达成 {m}m 里程碑！继续冲顶！"
                    self.milestone_banner_timer = 2.2
                    spawn_burst_particles(
                        self.particles, self.player.x, self.player.screen_y - 40, GOLD_ACCENT, count=18, speed=230.0, shape="confetti", rng=self.rng
                    )

        if self.altitude >= MAX_ALTITUDE and self.state == "PLAYING":
            self.state = "VICTORY"
            self.sound.play("victory")
            self.score += 1000
            for col in (GOLD_ACCENT, CORAL_RED, MINT_GREEN, (128, 198, 255)):
                spawn_burst_particles(
                    self.particles,
                    self.player.x + self.rng.uniform(-80, 80),
                    self.player.screen_y - 60,
                    col,
                    count=22,
                    speed=280.0,
                    shape="confetti",
                    rng=self.rng,
                )

    def _resolve_collisions(self) -> None:
        p = self.player
        for ob in self.obstacles:
            if not ob.collides_with_player(p.x, p.lane_f, p.jump_z):
                continue

            if ob.kind == "milk_star":
                ob.collected = True
                self.stars += 1
                self.score += 100
                p.happy_timer = 0.45
                self.sound.play("star_pickup")
                sy = track_surface_y(ob.x, float(ob.lane)) - ob.height
                spawn_burst_particles(self.particles, ob.x, sy, GOLD_ACCENT, count=10, speed=165.0, rng=self.rng)
                self.floating_texts.append(FloatingText("+100", ob.x, sy - 16, GOLD_ACCENT))

            elif ob.kind == "boost_ramp":
                ob.triggered = True
                p.trigger_boost()
                self.sound.play("boost")
                self._advance_altitude(BOOST_ALTITUDE_BONUS)
                spawn_burst_particles(self.particles, ob.x, p.ground_y, MINT_GREEN, count=16, speed=220.0, rng=self.rng)
                self.floating_texts.append(FloatingText(f"冲刺 +{BOOST_ALTITUDE_BONUS:.1f}m!", p.x, p.screen_y - 72, MINT_GREEN))

            elif ob.kind in ("spike", "pendulum_hammer", "smash_hammer"):
                if p.take_damage():
                    ob.hit_player = True
                    self.sound.play("hit")
                    self.trigger_shake(0.28, 11.0)
                    spawn_burst_particles(self.particles, p.x, p.screen_y - 25, CORAL_RED, count=16, speed=220.0, rng=self.rng)
                    self.floating_texts.append(FloatingText("-1 爱心!", p.x, p.screen_y - 75, CORAL_RED))
                    if p.hp <= 0:
                        self.state = "GAME_OVER"
                        self.sound.stop_bgm()
                        self.sound.play("game_over")
                        return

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
    """
    快速无头多状态冒烟测试（用于打包后 exe 验证）：
    标题 -> 选人切换 -> 开始跑酷渲染 -> 障碍碰撞扣血 -> 100m 登顶胜利 -> 正常退出 0。
    """
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

    pygame.init()
    surface = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    engine = GameEngine(sound_enabled=True, seed=42)

    # 1. 标题界面渲染
    assert engine.state == "TITLE"
    engine.update(0.016)
    engine.render(surface)

    # 2. 进入选人界面并遍历全部 5 位角色
    engine.handle_keydown(pygame.K_RETURN)
    assert engine.state == "CHAR_SELECT"
    for _ in range(len(CHARACTERS)):
        engine.update(0.016)
        engine.render(surface)
        engine.handle_keydown(pygame.K_RIGHT)

    # 3. 开始游戏，测试切轨、跳跃、加速与多帧渲染
    engine.handle_keydown(pygame.K_RETURN)
    assert engine.state == "PLAYING"
    engine.handle_keydown(pygame.K_UP)
    engine.handle_keydown(pygame.K_SPACE)
    engine.handle_keydown(pygame.K_RIGHT)
    for _ in range(25):
        engine.update(1.0 / 60.0)
        engine.render(surface)

    # 4. 构造地刺碰撞验证扣血与无敌帧
    hp_before = engine.player.hp
    engine.player.jump_z = 0.0
    engine.player.vz = 0.0
    engine.player.lane_f = float(engine.player.target_lane)
    engine.obstacles.append(Obstacle(kind="spike", x=engine.player.x, lane=engine.player.target_lane))
    engine.update(1.0 / 60.0)
    assert engine.player.hp == hp_before - 1
    engine.render(surface)

    # 5. 验证到达 100m 触发登顶胜利
    engine._advance_altitude(MAX_ALTITUDE)
    assert engine.state == "VICTORY"
    engine.update(1.0 / 60.0)
    engine.render(surface)

    pygame.quit()
    return 0
