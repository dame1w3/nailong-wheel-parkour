"""程序化渲染器：海拔演变生态、斜坡三轨跑道、障碍警示、HUD 与全菜单界面。"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

from .characters import CHARACTERS, draw_character_on_wheel
from .config import (
    CORAL_RED,
    CREAM_PANEL,
    CREAM_WHITE,
    GOLD_ACCENT,
    LANE_NAMES,
    MAX_ALTITUDE,
    MAX_HP,
    METERS_PER_PIXEL,
    MILESTONES,
    MINT_GREEN,
    NUM_LANES,
    OUTLINE_DARK,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SKY_BLUE,
    get_biome_palette,
    lerp_color,
    track_surface_y,
)
from .fonts import get_font_manager

if TYPE_CHECKING:
    from .engine import GameEngine
    from .obstacles import Obstacle


class GameRenderer:
    def __init__(self) -> None:
        self.fonts = get_font_manager()

    def draw_text(
        self,
        surf: pygame.Surface,
        text: str,
        size: int,
        color: tuple[int, int, int],
        pos: tuple[int, int],
        *,
        bold: bool = False,
        anchor: str = "topleft",
        shadow: bool = True,
    ) -> pygame.Rect:
        font = self.fonts.get(size, bold=bold)
        img = font.render(text, True, color)
        rect = img.get_rect(**{anchor: pos})
        if shadow:
            sh = font.render(text, True, (58, 42, 34))
            surf.blit(sh, (rect.x + 2, rect.y + 2))
        surf.blit(img, rect)
        return rect

    def render(self, surf: pygame.Surface, engine: GameEngine) -> None:
        pal = get_biome_palette(engine.altitude)
        ox, oy = engine.shake_offset()
        world_surf = surf if (ox == 0 and oy == 0) else pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))

        self._draw_sky_and_parallax(world_surf, pal, engine.world_px, engine.altitude, engine.time)
        self._draw_tracks(world_surf, pal, engine.world_px, engine.altitude)
        self._draw_finish_arch(world_surf, engine.altitude, engine.player.x)

        if engine.state in ("PLAYING", "PAUSED", "VICTORY", "GAME_OVER"):
            self._draw_world_entities(world_surf, engine)
            self._draw_particles(world_surf, engine)
            self._draw_floating_texts(world_surf, engine)
            self._draw_hud(world_surf, engine, pal["name"])

        if world_surf is not surf:
            surf.fill((40, 32, 30))
            surf.blit(world_surf, (ox, oy))

        if engine.state == "TITLE":
            self._draw_title_screen(surf, engine)
        elif engine.state == "CHAR_SELECT":
            self._draw_char_select(surf, engine)
        elif engine.state == "PAUSED":
            self._draw_pause_overlay(surf)
        elif engine.state == "VICTORY":
            self._draw_result_overlay(surf, engine, victory=True)
        elif engine.state == "GAME_OVER":
            self._draw_result_overlay(surf, engine, victory=False)

    def _draw_sky_and_parallax(
        self, surf: pygame.Surface, pal: dict, world_px: float, altitude: float, t: float
    ) -> None:
        # 渐变天空（分带填充，渲染快）
        bands = 24
        bh = SCREEN_HEIGHT // bands + 1
        for i in range(bands):
            c = lerp_color(pal["sky_top"], pal["sky_bottom"], i / (bands - 1))
            pygame.draw.rect(surf, c, (0, i * bh, SCREEN_WIDTH, bh))

        # 太阳与天巅光晕
        sun_x, sun_y = int(SCREEN_WIDTH - 190), int(125 - altitude * 0.35)
        for r, alpha in ((86, 48), (60, 80)):
            glow = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(glow, (*pal["sun_color"], alpha), (r, r), r)
            surf.blit(glow, (sun_x - r, sun_y - r))
        pygame.draw.circle(surf, pal["sun_color"], (sun_x, sun_y), 38)

        # 远中近视差山脉 / 古迹轮廓
        for speed, base_y, amp, freq, col in (
            (0.08, 430, 56, 0.0042, pal["far_hill"]),
            (0.18, 488, 42, 0.0065, pal["mid_hill"]),
            (0.32, 545, 28, 0.0092, pal["near_hill"]),
        ):
            pts = [(0, SCREEN_HEIGHT)]
            scroll = world_px * speed
            for sx in range(0, SCREEN_WIDTH + 64, 48):
                wx = sx + scroll
                sy = base_y - math.sin(wx * freq) * amp - math.cos(wx * freq * 0.45) * (amp * 0.45)
                pts.append((sx, int(sy)))
            pts.append((SCREEN_WIDTH, SCREEN_HEIGHT))
            pygame.draw.polygon(surf, col, pts)

        # 35m+ 云海古阶漂浮石柱装饰
        if altitude > 26.0:
            scroll = (world_px * 0.24) % 420.0
            for i in range(5):
                px = int(i * 420 - scroll)
                py = 250 + (i % 2) * 34
                pygame.draw.rect(surf, pal["mid_hill"], (px, py, 30, 74), border_radius=4)
                pygame.draw.rect(surf, pal["cloud_color"], (px - 8, py - 8, 46, 12), border_radius=4)

        # 蓬松云朵层
        cloud_scroll = (world_px * 0.14 + t * 14.0) % (SCREEN_WIDTH + 260)
        for i in range(6):
            cx = int((i * 255 - cloud_scroll) % (SCREEN_WIDTH + 260) - 120)
            cy = 82 + (i % 3) * 58 + (30 if altitude > 35 else 0)
            for dx, dy, r in ((-26, 4, 22), (0, -6, 30), (28, 4, 22)):
                pygame.draw.circle(surf, pal["cloud_color"], (cx + dx, cy + dy), r)

    def _draw_tracks(self, surf: pygame.Surface, pal: dict, world_px: float, altitude: float) -> None:
        # 从上轨(0)到下轨(2)依次绘制三层斜坡跑道
        for lane in range(NUM_LANES):
            y_l = track_surface_y(0, float(lane))
            y_r = track_surface_y(SCREEN_WIDTH, float(lane))
            top_h, side_h = 34, 22
            # 侧壁立体厚度
            side_poly = [
                (0, y_l + 6),
                (SCREEN_WIDTH, y_r + 6),
                (SCREEN_WIDTH, y_r + side_h + 14),
                (0, y_l + side_h + 14),
            ]
            pygame.draw.polygon(surf, pal["track_side"], side_poly)
            # 跑道顶面
            top_poly = [
                (0, y_l - top_h + 8),
                (SCREEN_WIDTH, y_r - top_h + 8),
                (SCREEN_WIDTH, y_r + 10),
                (0, y_l + 10),
            ]
            shade = 0.08 * lane
            lane_col = lerp_color(pal["track_top"], (255, 255, 255), shade)
            pygame.draw.polygon(surf, lane_col, top_poly)
            pygame.draw.line(surf, pal["track_edge"], (0, y_l - top_h + 8), (SCREEN_WIDTH, y_r - top_h + 8), 3)
            pygame.draw.line(surf, OUTLINE_DARK, (0, y_l + 10), (SCREEN_WIDTH, y_r + 10), 2)

            # 滚动砖缝与中线提示
            step = 110.0
            off = world_px % step
            for x in range(-int(off), SCREEN_WIDTH + int(step), int(step)):
                yt = track_surface_y(x, float(lane))
                pygame.draw.line(surf, pal["track_side"], (x, yt - top_h + 10), (x - 10, yt + 8), 2)

            # 左侧轨名小标签
            self.draw_text(
                surf, LANE_NAMES[lane], 14, (92, 68, 52), (16, int(y_l - 12)), bold=True, shadow=False
            )

        # 每 10m 绘制路面海拔标线
        px_per_m = 1.0 / METERS_PER_PIXEL
        for m in range(10, int(MAX_ALTITUDE) + 1, 10):
            dx = (m - altitude) * px_per_m
            mx = 320.0 + dx
            if -40 < mx < SCREEN_WIDTH + 40:
                y0 = track_surface_y(mx, 0.0) - 26
                y2 = track_surface_y(mx, 2.0) + 10
                col = GOLD_ACCENT if m in MILESTONES else (255, 255, 255)
                pygame.draw.line(surf, col, (int(mx), int(y0)), (int(mx), int(y2)), 4 if m in MILESTONES else 2)
                self.draw_text(surf, f"{m}m", 16, col, (int(mx), int(y0 - 14)), bold=True, anchor="center")

    def _draw_finish_arch(self, surf: pygame.Surface, altitude: float, player_x: float) -> None:
        px_per_m = 1.0 / METERS_PER_PIXEL
        fx = player_x + (MAX_ALTITUDE - altitude) * px_per_m
        if fx < -120 or fx > SCREEN_WIDTH + 160:
            return
        y_top = int(track_surface_y(fx, 0.0) - 165)
        y_bot = int(track_surface_y(fx, 2.0) + 18)
        ix = int(fx)
        pygame.draw.rect(surf, GOLD_ACCENT, (ix - 10, y_top, 20, y_bot - y_top), border_radius=6)
        pygame.draw.rect(surf, OUTLINE_DARK, (ix - 10, y_top, 20, y_bot - y_top), 3, border_radius=6)
        banner = pygame.Rect(ix - 82, y_top - 34, 164, 42)
        pygame.draw.rect(surf, (238, 86, 86), banner, border_radius=12)
        pygame.draw.rect(surf, GOLD_ACCENT, banner, 3, border_radius=12)
        self.draw_text(surf, "100m 登顶终点", 19, CREAM_WHITE, banner.center, bold=True, anchor="center")

    def _draw_world_entities(self, surf: pygame.Surface, engine: GameEngine) -> None:
        draw_list: list[tuple[float, int, str, object]] = []
        for ob in engine.obstacles:
            if not ob.collected:
                draw_list.append((float(ob.lane), 0, "ob", ob))
        draw_list.append((engine.player.lane_f, 1, "player", engine.player))
        draw_list.sort(key=lambda item: (item[0], item[1]))

        for _, _, kind, obj in draw_list:
            if kind == "ob":
                self._draw_obstacle(surf, obj, engine.time)
            else:
                self._draw_player(surf, engine)

    def _draw_player(self, surf: pygame.Surface, engine: GameEngine) -> None:
        p = engine.player
        spec = CHARACTERS[p.char_index]
        # 地面投影（随跳跃高度缩放）
        sh_scale = max(0.35, 1.0 - p.jump_z / 240.0)
        sw, sh = int(52 * sh_scale), int(14 * sh_scale)
        shadow = pygame.Surface((sw, sh), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (45, 35, 30, 95), (0, 0, sw, sh))
        surf.blit(shadow, (int(p.x - sw // 2), int(p.ground_y - sh // 2 + 2)))

        # 冲刺速度线
        if p.speed_mult > 1.2 or p.boost_timer > 0:
            for i in range(3):
                ly = int(p.screen_y - 26 - i * 20)
                pygame.draw.line(surf, (255, 250, 220), (int(p.x - 42), ly), (int(p.x - 78 - i * 8), ly), 2)

        draw_character_on_wheel(
            surf,
            spec,
            p.x,
            p.screen_y,
            p.wheel_angle,
            p.anim_time,
            tilt_deg=p.tilt_deg,
            squash_x=p.squash_x,
            squash_y=p.squash_y,
            mood="happy" if engine.state == "VICTORY" else p.mood,
            invuln_blink=p.invuln_timer > 0.0,
        )

    def _draw_obstacle(self, surf: pygame.Surface, ob: Obstacle, t: float) -> None:
        gy = track_surface_y(ob.x, float(ob.lane))
        ix, iy = int(ob.x), int(gy)

        if ob.kind == "spike":
            # 金属底座 + 3 枚闪亮红尖地刺
            pygame.draw.rect(surf, (92, 98, 112), (ix - 28, iy - 6, 56, 10), border_radius=3)
            pygame.draw.rect(surf, OUTLINE_DARK, (ix - 28, iy - 6, 56, 10), 2, border_radius=3)
            for dx in (-18, 0, 18):
                pts = [(ix + dx - 10, iy - 5), (ix + dx, iy - 41), (ix + dx + 10, iy - 5)]
                pygame.draw.polygon(surf, (198, 206, 220), pts)
                pygame.draw.polygon(surf, (238, 86, 86), [(ix + dx - 3, iy - 27), (ix + dx, iy - 41), (ix + dx + 3, iy - 27)])
                pygame.draw.polygon(surf, OUTLINE_DARK, pts, 2)

        elif ob.kind == "pendulum_hammer":
            pivot_y = int(gy - ob.rod_length - 26)
            hx, hy, _ = ob.pendulum_head_pos()
            # 地面警示扫掠投影
            warn_s = pygame.Surface((86, 18), pygame.SRCALPHA)
            pygame.draw.ellipse(warn_s, (242, 86, 86, 75), (0, 0, 86, 18))
            surf.blit(warn_s, (ix - 43, iy - 9))
            # 顶部支架与摆杆
            pygame.draw.rect(surf, (124, 108, 98), (ix - 22, pivot_y - 10, 44, 14), border_radius=4)
            pygame.draw.rect(surf, OUTLINE_DARK, (ix - 22, pivot_y - 10, 44, 14), 2, border_radius=4)
            pygame.draw.line(surf, (92, 86, 98), (ix, pivot_y), (int(hx), int(hy)), 5)
            # 锤头
            hrect = pygame.Rect(int(hx - 24), int(hy - 16), 48, 32)
            pygame.draw.rect(surf, (118, 126, 142), hrect, border_radius=6)
            pygame.draw.rect(surf, GOLD_ACCENT, (hrect.x + 8, hrect.y + 4, 32, 8), border_radius=2)
            pygame.draw.rect(surf, OUTLINE_DARK, hrect, 3, border_radius=6)

        elif ob.kind == "smash_hammer":
            state = ob.smash_state()
            head_h = ob.smash_head_height()
            top_y = int(gy - 196)
            head_bot_y = int(gy - head_h)
            # 地面警示圈（warning / slamming 闪烁高亮）
            pulse = 1.0 if state in ("warning", "slamming") and int(t * 14) % 2 == 0 else 0.45
            rad = int(34 * (0.55 + 0.45 * (1.0 - head_h / 160.0)))
            warn = pygame.Surface((rad * 2 + 4, 22), pygame.SRCALPHA)
            wcol = (255, 76, 76, int(190 * pulse)) if state in ("warning", "slamming", "impact") else (60, 50, 50, 75)
            pygame.draw.ellipse(warn, wcol, (2, 2, rad * 2, 18))
            surf.blit(warn, (ix - rad - 2, iy - 10))
            if state == "warning":
                self.draw_text(surf, "!", 22, CORAL_RED, (ix, iy - 28), bold=True, anchor="center")
            # 导轨支架 + 锤柄 + 重锤
            pygame.draw.rect(surf, (124, 114, 108), (ix - 8, top_y, 16, max(10, head_bot_y - top_y - 36)))
            pygame.draw.rect(surf, (112, 118, 134), (ix - 30, head_bot_y - 46, 60, 46), border_radius=7)
            pygame.draw.rect(surf, CORAL_RED, (ix - 26, head_bot_y - 14, 52, 10), border_radius=3)
            pygame.draw.rect(surf, OUTLINE_DARK, (ix - 30, head_bot_y - 46, 60, 46), 3, border_radius=7)

        elif ob.kind == "boost_ramp":
            pts = [(ix - 34, iy + 2), (ix + 34, iy + 2), (ix + 26, iy - 22), (ix - 10, iy - 8)]
            pygame.draw.polygon(surf, MINT_GREEN, pts)
            pygame.draw.polygon(surf, OUTLINE_DARK, pts, 2)
            # 发光箭头
            glow_y = int(math.sin(t * 9.0) * 3)
            self.draw_text(surf, ">>>", 16, GOLD_ACCENT, (ix + 4, iy - 22 + glow_y), bold=True, anchor="center")

        elif ob.kind == "milk_star":
            bob = math.sin(t * 6.0 + ob.x * 0.03) * 5.0
            sy = int(gy - ob.height + bob)
            r_out, r_in = 15, 7
            pts = []
            for k in range(10):
                ang = -math.pi / 2 + k * math.pi / 5 + t * 2.2
                r = r_out if k % 2 == 0 else r_in
                pts.append((ix + int(math.cos(ang) * r), sy + int(math.sin(ang) * r)))
            pygame.draw.polygon(surf, (255, 224, 96), pts)
            pygame.draw.polygon(surf, OUTLINE_DARK, pts, 2)
            pygame.draw.circle(surf, CREAM_WHITE, (ix - 3, sy - 3), 3)

    def _draw_particles(self, surf: pygame.Surface, engine: GameEngine) -> None:
        for pt in engine.particles:
            ratio = max(0.0, pt.life / pt.max_life)
            r = max(1, int(pt.radius * ratio))
            if pt.shape == "ring":
                pygame.draw.circle(surf, pt.color, (int(pt.x), int(pt.y)), int(pt.radius * (2.2 - ratio)), 2)
            elif pt.shape == "confetti":
                pygame.draw.rect(surf, pt.color, (int(pt.x), int(pt.y), r * 2, max(2, r)))
            else:
                pygame.draw.circle(surf, pt.color, (int(pt.x), int(pt.y)), r)

    def _draw_floating_texts(self, surf: pygame.Surface, engine: GameEngine) -> None:
        for ft in engine.floating_texts:
            self.draw_text(surf, ft.text, 20, ft.color, (int(ft.x), int(ft.y)), bold=True, anchor="center")

    def _draw_hud(self, surf: pygame.Surface, engine: GameEngine, zone_name: str) -> None:
        p = engine.player
        spec = CHARACTERS[p.char_index]

        # 左上角状态卡片：角色、爱心、分数、区域
        panel = pygame.Rect(18, 16, 336, 94)
        pygame.draw.rect(surf, CREAM_PANEL, panel, border_radius=16)
        pygame.draw.rect(surf, OUTLINE_DARK, panel, 3, border_radius=16)
        self.draw_text(surf, f"{spec.name} · {zone_name}", 20, OUTLINE_DARK, (34, 24), bold=True, shadow=False)
        self.draw_text(surf, f"积分 {engine.score}   奶星 {engine.stars}", 17, (112, 82, 58), (34, 54), bold=True, shadow=False)

        # 3 颗生命爱心
        for i in range(MAX_HP):
            hx = 42 + i * 32
            hy = 92
            col = CORAL_RED if i < p.hp else (210, 198, 186)
            pygame.draw.circle(surf, col, (hx - 5, hy - 3), 6)
            pygame.draw.circle(surf, col, (hx + 5, hy - 3), 6)
            pygame.draw.polygon(surf, col, [(hx - 11, hy - 1), (hx + 11, hy - 1), (hx, hy + 10)])

        # 顶部居中：实时海拔计数器（XX.X m / 100 m）
        alt_box = pygame.Rect(SCREEN_WIDTH // 2 - 155, 16, 310, 62)
        pygame.draw.rect(surf, CREAM_PANEL, alt_box, border_radius=18)
        pygame.draw.rect(surf, GOLD_ACCENT, alt_box, 3, border_radius=18)
        self.draw_text(
            surf,
            f"海拔  {engine.altitude:5.1f} m / {int(MAX_ALTITUDE)} m",
            26,
            OUTLINE_DARK,
            alt_box.center,
            bold=True,
            anchor="center",
            shadow=False,
        )

        # 右侧垂直海拔进度条（含 25m / 50m / 75m / 100m 里程碑刻度）
        bar_x, bar_y, bar_w, bar_h = SCREEN_WIDTH - 64, 118, 22, 460
        pygame.draw.rect(surf, (240, 232, 218), (bar_x, bar_y, bar_w, bar_h), border_radius=11)
        fill_h = int(bar_h * (engine.altitude / MAX_ALTITUDE))
        if fill_h > 0:
            pygame.draw.rect(
                surf,
                GOLD_ACCENT if engine.altitude >= 70 else MINT_GREEN,
                (bar_x + 2, bar_y + bar_h - fill_h, bar_w - 4, fill_h),
                border_radius=9,
            )
        pygame.draw.rect(surf, OUTLINE_DARK, (bar_x, bar_y, bar_w, bar_h), 3, border_radius=11)
        for m in MILESTONES:
            my = int(bar_y + bar_h * (1.0 - m / MAX_ALTITUDE))
            reached = engine.altitude >= m
            pygame.draw.line(surf, OUTLINE_DARK, (bar_x - 8, my), (bar_x + bar_w + 4, my), 2)
            self.draw_text(
                surf,
                f"{m}m",
                14,
                GOLD_ACCENT if reached else CREAM_WHITE,
                (bar_x - 12, my),
                bold=True,
                anchor="midright",
            )
        # 进度游标圆点
        cur_y = int(bar_y + bar_h * (1.0 - engine.altitude / MAX_ALTITUDE))
        pygame.draw.circle(surf, spec.body_color, (bar_x + bar_w // 2, cur_y), 11)
        pygame.draw.circle(surf, OUTLINE_DARK, (bar_x + bar_w // 2, cur_y), 11, 2)

        # 底部操作提示与静音状态
        mute_txt = "音效:静音(M)" if engine.sound.muted else "音效:开(M)"
        hint = f"↑↓切轨  Space跳跃(二段跳)  ←→减速/加速  P暂停  R重来  {mute_txt}"
        self.draw_text(surf, hint, 15, CREAM_WHITE, (SCREEN_WIDTH // 2, SCREEN_HEIGHT - 18), bold=True, anchor="center")

        # 里程碑横幅提示
        if engine.milestone_banner_timer > 0.0 and engine.milestone_banner_text:
            box = pygame.Rect(SCREEN_WIDTH // 2 - 210, 96, 420, 48)
            pygame.draw.rect(surf, (255, 224, 102), box, border_radius=14)
            pygame.draw.rect(surf, OUTLINE_DARK, box, 3, border_radius=14)
            self.draw_text(surf, engine.milestone_banner_text, 22, OUTLINE_DARK, box.center, bold=True, anchor="center", shadow=False)

    def _draw_title_screen(self, surf: pygame.Surface, engine: GameEngine) -> None:
        # 居中展示奶龙在斜坡上欢快骑独轮车
        draw_character_on_wheel(
            surf, CHARACTERS[0], SCREEN_WIDTH // 2, 470, engine.time * 9.0, engine.time, scale=1.45, mood="happy"
        )
        self.draw_text(surf, "奶龙独轮车：百米爬升跑酷", 54, GOLD_ACCENT, (SCREEN_WIDTH // 2, 130), bold=True, anchor="center")
        self.draw_text(
            surf,
            "骑上独轮车穿越地刺与重锤陷阱，一路爬升登顶 100m 金色天巅！",
            22,
            CREAM_WHITE,
            (SCREEN_WIDTH // 2, 198),
            bold=True,
            anchor="center",
        )
        btn = pygame.Rect(SCREEN_WIDTH // 2 - 180, 540, 360, 62)
        pulse = int(math.sin(engine.time * 5.0) * 4)
        btn.inflate_ip(pulse, pulse // 2)
        pygame.draw.rect(surf, GOLD_ACCENT, btn, border_radius=20)
        pygame.draw.rect(surf, OUTLINE_DARK, btn, 4, border_radius=20)
        self.draw_text(surf, "按 Enter / Space 选择萌宠角色", 24, OUTLINE_DARK, btn.center, bold=True, anchor="center", shadow=False)

    def _draw_char_select(self, surf: pygame.Surface, engine: GameEngine) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((28, 34, 48, 125))
        surf.blit(overlay, (0, 0))

        self.draw_text(surf, "选择你的奶系独轮车伙伴", 42, GOLD_ACCENT, (SCREEN_WIDTH // 2, 68), bold=True, anchor="center")
        self.draw_text(
            surf, "使用 ← / → 切换角色，按 Enter / Space 立即出发！", 20, CREAM_WHITE, (SCREEN_WIDTH // 2, 118), anchor="center"
        )

        card_w, card_h, gap = 216, 336, 22
        total_w = len(CHARACTERS) * card_w + (len(CHARACTERS) - 1) * gap
        start_x = (SCREEN_WIDTH - total_w) // 2

        for idx, spec in enumerate(CHARACTERS):
            selected = idx == engine.selected_char_index
            cx = start_x + idx * (card_w + gap)
            cy = 182 - (16 if selected else 0)
            card = pygame.Rect(cx, cy, card_w, card_h)
            pygame.draw.rect(surf, CREAM_PANEL if selected else (238, 232, 222), card, border_radius=20)
            pygame.draw.rect(surf, GOLD_ACCENT if selected else OUTLINE_DARK, card, 5 if selected else 3, border_radius=20)

            # 实时动画预览角色骑独轮车
            pygame.draw.ellipse(surf, (236, 224, 202), (cx + 42, cy + 194, card_w - 84, 20))
            draw_character_on_wheel(
                surf,
                spec,
                cx + card_w // 2,
                cy + 202,
                engine.time * (11.0 if selected else 5.5) + idx,
                engine.time + idx * 0.6,
                scale=1.08 if selected else 0.94,
                mood="happy" if selected else "normal",
            )
            self.draw_text(surf, spec.name, 28, OUTLINE_DARK, (cx + card_w // 2, cy + 244), bold=True, anchor="center", shadow=False)
            self.draw_text(surf, spec.subtitle[:8], 15, (112, 84, 62), (cx + card_w // 2, cy + 282), anchor="center", shadow=False)
            self.draw_text(surf, spec.subtitle[8:], 15, (112, 84, 62), (cx + card_w // 2, cy + 306), anchor="center", shadow=False)

        sel = CHARACTERS[engine.selected_char_index]
        self.draw_text(
            surf,
            f"当前已选：{sel.name} — {sel.subtitle}   |   Esc 返回标题",
            20,
            CREAM_WHITE,
            (SCREEN_WIDTH // 2, 608),
            bold=True,
            anchor="center",
        )

    def _draw_pause_overlay(self, surf: pygame.Surface) -> None:
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill((24, 26, 36, 150))
        surf.blit(dim, (0, 0))
        box = pygame.Rect(SCREEN_WIDTH // 2 - 220, SCREEN_HEIGHT // 2 - 110, 440, 220)
        pygame.draw.rect(surf, CREAM_PANEL, box, border_radius=22)
        pygame.draw.rect(surf, OUTLINE_DARK, box, 4, border_radius=22)
        self.draw_text(surf, "游戏已暂停", 36, OUTLINE_DARK, (box.centerx, box.y + 58), bold=True, anchor="center", shadow=False)
        self.draw_text(surf, "P / Esc 继续   ·   R 重新开始   ·   C 更换角色", 19, (110, 82, 60), (box.centerx, box.y + 132), bold=True, anchor="center", shadow=False)

    def _draw_result_overlay(self, surf: pygame.Surface, engine: GameEngine, victory: bool) -> None:
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill((28, 22, 18, 145))
        surf.blit(dim, (0, 0))
        box = pygame.Rect(SCREEN_WIDTH // 2 - 280, SCREEN_HEIGHT // 2 - 165, 560, 330)
        pygame.draw.rect(surf, CREAM_PANEL, box, border_radius=24)
        pygame.draw.rect(surf, GOLD_ACCENT if victory else CORAL_RED, box, 5, border_radius=24)

        title = "登顶 100m 胜利！" if victory else "独轮车翻车啦！"
        tcol = (224, 142, 22) if victory else CORAL_RED
        self.draw_text(surf, title, 40, tcol, (box.centerx, box.y + 62), bold=True, anchor="center", shadow=False)

        spec = CHARACTERS[engine.player.char_index]
        stats = [
            f"出战伙伴：{spec.name}",
            f"最终海拔：{engine.altitude:.1f} m / 100 m",
            f"最终积分：{engine.score}   |   收集奶星：{engine.stars}",
            f"用时：{engine.run_time:.1f} 秒   |   历史最高：{engine.best_altitude:.1f} m",
        ]
        for idx, line in enumerate(stats):
            self.draw_text(surf, line, 21, OUTLINE_DARK, (box.centerx, box.y + 124 + idx * 34), bold=True, anchor="center", shadow=False)

        self.draw_text(
            surf,
            "Enter / R 再来一局   ·   C 切换角色   ·   Esc 返回标题",
            19,
            SKY_BLUE,
            (box.centerx, box.bottom - 34),
            bold=True,
            anchor="center",
            shadow=False,
        )
