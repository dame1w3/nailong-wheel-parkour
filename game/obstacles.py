"""障碍物（地刺、摆荡锤、重击锤）、跳板、奶星币与公平性保障的程序化生成器。"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .config import MAX_ALTITUDE, NUM_LANES, SCREEN_WIDTH, track_surface_y


@dataclass
class Obstacle:
    kind: str  # "spike" | "pendulum_hammer" | "smash_hammer" | "boost_ramp" | "milk_star"
    x: float
    lane: int
    width: float = 54.0
    height: float = 42.0
    phase: float = 0.0
    timer: float = 0.0
    cycle_period: float = 2.2
    swing_speed: float = 2.6
    swing_amp: float = 0.92
    rod_length: float = 116.0
    collected: bool = False
    triggered: bool = False
    hit_player: bool = False
    slam_notified: bool = False
    _prev_state: str = field(default="idle", repr=False)

    def update(self, dt: float, scroll_speed: float) -> bool:
        """更新障碍物位置与动画，若重击锤刚砸下则返回 True（用于触发音效与震屏）。"""
        self.x -= scroll_speed * dt
        self.timer += dt
        just_slammed = False

        if self.kind == "smash_hammer":
            state = self.smash_state()
            if state == "impact" and self._prev_state != "impact":
                just_slammed = True
            self._prev_state = state

        return just_slammed

    # --- 重击锤状态机 ---
    def smash_phase_t(self) -> float:
        return ((self.timer + self.phase) % self.cycle_period) / self.cycle_period

    def smash_state(self) -> str:
        """
        重击锤周期状态：
        0.00~0.42: idle（高举待机）
        0.42~0.68: warning（红黄警示闪烁 + 阴影收缩）
        0.68~0.76: slamming（急速砸落）
        0.76~0.88: impact（重击地面危险判定窗口）
        0.88~1.00: retracting（抬起复位）
        """
        p = self.smash_phase_t()
        if p < 0.42:
            return "idle"
        if p < 0.68:
            return "warning"
        if p < 0.76:
            return "slamming"
        if p < 0.88:
            return "impact"
        return "retracting"

    def smash_head_height(self) -> float:
        """返回重击锤底面距离跑道地面的高度（像素，0 表示砸在路面）。"""
        p = self.smash_phase_t()
        top_h = 152.0
        if p < 0.42:
            return top_h
        if p < 0.68:
            # 蓄力微微震颤
            wobble = math.sin(p * 90.0) * 4.0
            return top_h + 6.0 + wobble
        if p < 0.76:
            t = (p - 0.68) / 0.08
            return top_h * (1.0 - t * t)
        if p < 0.88:
            return 0.0
        t = (p - 0.88) / 0.12
        return top_h * t

    # --- 摆荡锤几何 ---
    def pendulum_angle(self) -> float:
        return math.sin(self.timer * self.swing_speed + self.phase) * self.swing_amp

    def pendulum_head_pos(self) -> tuple[float, float, float]:
        """返回摆荡锤锤头 (screen_x, screen_y, height_above_ground)。"""
        ground_y = track_surface_y(self.x, float(self.lane))
        pivot_y = ground_y - self.rod_length - 26.0
        ang = self.pendulum_angle()
        hx = self.x + math.sin(ang) * self.rod_length
        hy = pivot_y + math.cos(ang) * self.rod_length
        # 锤头所在位置对应的地面 Y
        local_ground_y = track_surface_y(hx, float(self.lane))
        height_above = max(0.0, local_ground_y - (hy + 18.0))
        return hx, hy, height_above

    # --- 精确公平的碰撞判定 ---
    def collides_with_player(self, player_x: float, player_lane_f: float, player_jump_z: float) -> bool:
        """
        基于轨道差、水平距离与跳跃高度进行 2.5D 跑道碰撞判定。
        只有玩家与障碍在同一轨道附近（|lane_f - lane| < 0.42）才会产生接触。
        """
        if abs(player_lane_f - self.lane) > 0.42:
            return False

        if self.kind == "spike":
            # 地刺：跳起高度 >= 38px 即可轻松越过
            if abs(player_x - self.x) < 28.0 and player_jump_z < 38.0:
                return True
            return False

        if self.kind == "pendulum_hammer":
            hx, _, head_h = self.pendulum_head_pos()
            # 玩家身体垂直范围 [jump_z, jump_z + 72]，锤头范围 [head_h, head_h + 36]
            if abs(player_x - hx) < 30.0:
                p_low, p_high = player_jump_z, player_jump_z + 68.0
                h_low, h_high = head_h, head_h + 36.0
                if p_low < h_high and p_high > h_low:
                    return True
            return False

        if self.kind == "smash_hammer":
            state = self.smash_state()
            head_h = self.smash_head_height()
            if state in ("slamming", "impact") and abs(player_x - self.x) < 34.0:
                p_low, p_high = player_jump_z, player_jump_z + 68.0
                h_low, h_high = head_h, head_h + 52.0
                if p_low < h_high and p_high > h_low:
                    return True
            return False

        if self.kind == "boost_ramp":
            if not self.triggered and abs(player_x - self.x) < 38.0 and player_jump_z < 30.0:
                return True
            return False

        if self.kind == "milk_star":
            # 奶星可位于路面（height=26）或空中跳跃弧线上（height=115）
            if not self.collected and abs(player_x - self.x) < 36.0:
                p_low, p_high = player_jump_z - 6.0, player_jump_z + 78.0
                s_low, s_high = self.height - 16.0, self.height + 24.0
                if p_low < s_high and p_high > s_low:
                    return True
            return False

        return False


class ObstacleSpawner:
    """
    公平性保障的程序化障碍波次生成器：
    - 随海拔 0m -> 100m 平滑提升密度与机关多样性
    - 每一波次最多在 2 条轨道生成致命障碍，永远保证至少 1 条完全可通行安全轨道
    - 96m 之后停止生成障碍，留出 100m 登顶凯旋门冲刺跑道
    """

    def __init__(self, seed: int | None = None) -> None:
        self.rng = random.Random(seed)
        self.distance_until_next = 320.0
        self.last_safe_lane = 1
        self.wave_count = 0

    def reset(self, seed: int | None = None) -> None:
        if seed is not None:
            self.rng = random.Random(seed)
        self.distance_until_next = 320.0
        self.last_safe_lane = 1
        self.wave_count = 0

    def update(self, dx: float, altitude: float) -> list[Obstacle]:
        """前进 dx 像素后返回本帧新生成的障碍/道具列表。"""
        if altitude >= MAX_ALTITUDE - 4.0:
            return []

        self.distance_until_next -= dx
        if self.distance_until_next > 0.0:
            return []

        wave = self.generate_wave(altitude, spawn_x=SCREEN_WIDTH + 110.0)
        # 根据海拔平滑缩短波次间隔，但始终保持充裕反应距离（>= 275px）
        progress = max(0.0, min(1.0, altitude / MAX_ALTITUDE))
        min_gap = 430.0 - 155.0 * progress
        max_gap = 560.0 - 170.0 * progress
        self.distance_until_next = self.rng.uniform(min_gap, max_gap)
        return wave

    def generate_wave(self, altitude: float, spawn_x: float) -> list[Obstacle]:
        """生成一波结构化障碍与奖励，硬性保证至少 1 条轨道无致命障碍。"""
        self.wave_count += 1
        progress = max(0.0, min(1.0, altitude / MAX_ALTITUDE))

        # 选出至少 1 条安全轨道（优先与上一次安全轨道相邻，避免跨双轨措手不及）
        adjacent_candidates = [
            ln for ln in range(NUM_LANES) if abs(ln - self.last_safe_lane) <= 1
        ]
        safe_lane = self.rng.choice(adjacent_candidates)
        self.last_safe_lane = safe_lane

        hazard_candidates = [ln for ln in range(NUM_LANES) if ln != safe_lane]
        # 初期以单轨障碍为主，中后期逐步增加双轨组合（最多 2 轨，绝不堵死 3 轨）
        two_lane_prob = 0.18 + 0.52 * progress
        num_hazards = 2 if self.rng.random() < two_lane_prob else 1
        chosen_hazard_lanes = self.rng.sample(hazard_candidates, k=num_hazards)

        spawned: list[Obstacle] = []
        for idx, lane in enumerate(chosen_hazard_lanes):
            kind = self._choose_hazard_kind(altitude)
            offset_x = spawn_x + (idx * self.rng.uniform(-18.0, 26.0))
            if kind == "spike":
                spawned.append(Obstacle(kind="spike", x=offset_x, lane=lane, width=56.0, height=40.0))
                # 偶尔在地刺正上方放置高空奶星，鼓励玩家用 Space 跳越吃星
                if self.rng.random() < 0.45:
                    spawned.append(
                        Obstacle(kind="milk_star", x=offset_x, lane=lane, width=30.0, height=112.0)
                    )
            elif kind == "smash_hammer":
                period = self.rng.uniform(2.05, 2.55) - 0.25 * progress
                spawned.append(
                    Obstacle(
                        kind="smash_hammer",
                        x=offset_x,
                        lane=lane,
                        width=66.0,
                        height=64.0,
                        phase=self.rng.uniform(0.0, period),
                        cycle_period=max(1.65, period),
                    )
                )
            else:
                spawned.append(
                    Obstacle(
                        kind="pendulum_hammer",
                        x=offset_x,
                        lane=lane,
                        width=54.0,
                        height=44.0,
                        phase=self.rng.uniform(0.0, math.tau),
                        swing_speed=self.rng.uniform(2.2, 2.8) + 0.45 * progress,
                    )
                )

        # 在安全轨道上放置奖励（冲刺跳板或奶星币串）
        reward_roll = self.rng.random()
        if reward_roll < 0.22 and altitude < MAX_ALTITUDE - 8.0:
            spawned.append(
                Obstacle(kind="boost_ramp", x=spawn_x + 12.0, lane=safe_lane, width=68.0, height=26.0)
            )
            # 跳板后空中奶星弧线
            for k in range(3):
                spawned.append(
                    Obstacle(
                        kind="milk_star",
                        x=spawn_x + 95.0 + k * 52.0,
                        lane=safe_lane,
                        width=30.0,
                        height=95.0 + (22.0 if k == 1 else 0.0),
                    )
                )
        elif reward_roll < 0.78:
            star_count = self.rng.randint(2, 4)
            for k in range(star_count):
                spawned.append(
                    Obstacle(
                        kind="milk_star",
                        x=spawn_x - 30.0 + k * 54.0,
                        lane=safe_lane,
                        width=30.0,
                        height=30.0,
                    )
                )

        return spawned

    def _choose_hazard_kind(self, altitude: float) -> str:
        """按海拔分阶段解锁机关：地刺 -> 重击锤 -> 摆荡锤。"""
        r = self.rng.random()
        if altitude < 14.0:
            return "spike" if r < 0.78 else "smash_hammer"
        if altitude < 36.0:
            if r < 0.48:
                return "spike"
            if r < 0.80:
                return "smash_hammer"
            return "pendulum_hammer"
        # 36m 以上全机关均衡混合
        if r < 0.36:
            return "spike"
        if r < 0.68:
            return "smash_hammer"
        return "pendulum_hammer"
