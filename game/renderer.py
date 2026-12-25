"""v2.0 复古像素风世界渲染器：视差像素天空/群山/云星、马里奥砖块关卡、机关道具与主角特效。"""

from __future__ import annotations

import math

import pygame

from .characters import CHARACTERS, draw_character_on_wheel
from .config import (
    CORAL_RED,
    CREAM_WHITE,
    GOLD_ACCENT,
    OUTLINE_DARK,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SHIELD_CYAN,
    SPEED_AMBER,
    TILE_SIZE,
    get_biome_palette,
    lerp_color,
)
from .fonts import get_font_manager
from .level import LevelData
from .pixel_art import get_pixel_atlas
from .ui_renderer import UIRenderer


class GameRenderer:
    """将完整像素世界与复古像素 UI 渲染到主窗口画布。"""

    def __init__(self) -> None:
        self.atlas = get_pixel_atlas()
        self.ui = UIRenderer()
        self.fonts = get_font_manager()
        self._cloud_cache: dict[tuple, pygame.Surface] = {}
        # 固定像素星空位置（确定性分布）
        self._stars = [
            ((i * 197 + 41) % SCREEN_WIDTH, (i * 89 + 23) % (SCREEN_HEIGHT - 160), (i % 3) + 1)
            for i in range(44)
        ]

    def _get_cloud(self, main: tuple[int, int, int], shade: tuple[int, int, int], scale: int) -> pygame.Surface:
        # 量化颜色以限制缓存体积
        key = (main[0] // 8, main[1] // 8, main[2] // 8, scale)
        surf = self._cloud_cache.get(key)
        if surf is None:
            if len(self._cloud_cache) > 48:
                self._cloud_cache.clear()
            surf = self.atlas.make_cloud(main, shade, scale)
            self._cloud_cache[key] = surf
        return surf

    def render(self, surface: pygame.Surface, engine) -> None:
        sx, sy = engine.shake_offset()
        cam_x = engine.cam_x - sx
        cam_y = engine.cam_y - sy

        # 标题、选人、排行榜显示动态滚动像素风景背景
        if engine.state in ("TITLE", "CHAR_SELECT", "LEADERBOARD"):
            self._draw_backdrop(surface, engine.time * 48.0, 0.0, 12.0, engine.time)
            # 底部铺一条马里奥草地像素地面作为展示舞台
            ground_y = 596
            for tx in range(0, SCREEN_WIDTH + TILE_SIZE, TILE_SIZE):
                ox = tx - int(engine.time * 60.0) % TILE_SIZE
                surface.blit(self.atlas.grass_brick, (ox, ground_y))
                surface.blit(self.atlas.brick, (ox, ground_y + TILE_SIZE))
                surface.blit(self.atlas.brick, (ox, ground_y + TILE_SIZE * 2))
            if engine.state == "TITLE":
                self.ui.draw_title(surface, engine)
            elif engine.state == "CHAR_SELECT":
                self.ui.draw_char_select(surface, engine)
            else:
                self.ui.draw_leaderboard(surface, engine)
            return

        # 1. 像素视差天空、星星、远山与云朵
        self._draw_backdrop(surface, cam_x, cam_y, engine.altitude, engine.time)

        # 2. 关卡实体（平台、问号砖、弹簧、检查点、旗杆城堡、金币、道具、陷阱）
        self._draw_level(surface, engine.level, cam_x, cam_y, engine.time)

        # 3. 加速金色残影 + 主角 + 护盾像素气泡
        self._draw_player(surface, engine, cam_x, cam_y)

        # 4. 像素粒子与漂浮文字
        self._draw_effects(surface, engine, cam_x, cam_y)

        # 5. HUD 与状态叠加层
        self.ui.draw_hud(surface, engine)
        if engine.state in ("PAUSED", "VICTORY", "GAME_OVER"):
            self.ui.draw_overlay(surface, engine)

    def _draw_backdrop(
        self,
        surface: pygame.Surface,
        cam_x: float,
        cam_y: float,
        altitude: float,
        time_s: float,
    ) -> None:
        pal = get_biome_palette(altitude)
        # 复古像素分带天空（每 24px 一档色带）
        band = 24
        for y in range(0, SCREEN_HEIGHT, band):
            t = y / SCREEN_HEIGHT
            if t < 0.5:
                col = lerp_color(pal["sky_top"], pal["sky_mid"], t * 2.0)
            else:
                col = lerp_color(pal["sky_mid"], pal["sky_bottom"], (t - 0.5) * 2.0)
            pygame.draw.rect(surface, col, (0, y, SCREEN_WIDTH, band))

        # 高海拔像素闪烁星辰
        stars_alpha = pal["stars_alpha"]
        if stars_alpha > 10:
            for idx, (stx, sty, sz) in enumerate(self._stars):
                twinkle = 0.55 + 0.45 * math.sin(time_s * 3.5 + idx * 1.3)
                if twinkle < 0.4:
                    continue
                px = int((stx - cam_x * 0.04) % SCREEN_WIDTH)
                py = int((sty - cam_y * 0.03) % (SCREEN_HEIGHT - 160))
                col = GOLD_ACCENT if idx % 3 == 0 else CREAM_WHITE
                s = sz * 3
                pygame.draw.rect(surface, col, (px, py, s, s))

        # 视差像素云朵
        cloud_lg = self._get_cloud(pal["cloud_main"], pal["cloud_shade"], 4)
        cloud_sm = self._get_cloud(pal["cloud_main"], pal["cloud_shade"], 3)
        for i in range(6):
            cx = int(((i * 270 + 80) - cam_x * 0.14) % (SCREEN_WIDTH + 220)) - 110
            cy = 76 + (i % 3) * 86 + int((altitude * 1.4) % 40)
            surface.blit(cloud_lg if i % 2 == 0 else cloud_sm, (cx, cy))

        # 两层阶梯状复古像素远山（视差滚动）
        self._draw_pixel_hills(surface, cam_x * 0.12, 540, 220, 150, pal["far_hill"], pal["hill_hi"])
        self._draw_pixel_hills(surface, cam_x * 0.24, 610, 180, 120, pal["near_hill"], pal["hill_hi"])

    def _draw_pixel_hills(
        self,
        surface: pygame.Surface,
        scroll_x: float,
        base_y: int,
        period: int,
        height: int,
        fill: tuple[int, int, int],
        hi: tuple[int, int, int],
    ) -> None:
        step = 18
        offset = int(scroll_x) % period
        for x in range(-period, SCREEN_WIDTH + period, period):
            cx = x - offset
            # 用多层像素矩形堆叠经典马里奥像素山丘
            tiers = 6
            for t in range(tiers):
                w = int(period * (0.95 - t * 0.13))
                th = height // tiers
                rx = cx + (period - w) // 2
                ry = base_y - (t + 1) * th
                pygame.draw.rect(surface, OUTLINE_DARK, (rx - 3, ry - 3, w + 6, th + 6))
                pygame.draw.rect(surface, fill, (rx, ry, w, th + 4))
                pygame.draw.rect(surface, hi, (rx, ry, w, min(6, th)))
        pygame.draw.rect(surface, fill, (0, base_y, SCREEN_WIDTH, SCREEN_HEIGHT - base_y))
        _ = step

    def _draw_level(
        self,
        surface: pygame.Surface,
        level: LevelData,
        cam_x: float,
        cam_y: float,
        time_s: float,
    ) -> None:
        view = pygame.Rect(int(cam_x) - 140, int(cam_y) - 140, SCREEN_WIDTH + 280, SCREEN_HEIGHT + 280)

        # 1. 平台瓦片
        for plat in level.platforms:
            pr = plat.rect
            if not pr.colliderect(view):
                continue
            sx = int(plat.x - cam_x)
            sy = int(plat.y - cam_y)
            cols = max(1, int(round(plat.w / TILE_SIZE)))
            rows = max(1, int(round(plat.h / TILE_SIZE)))
            if plat.kind == "oneway":
                for c in range(cols):
                    surface.blit(self.atlas.oneway, (sx + c * TILE_SIZE, sy))
            elif plat.kind == "moving":
                for c in range(cols):
                    surface.blit(self.atlas.moving, (sx + c * TILE_SIZE, sy))
            else:
                for r in range(rows):
                    for c in range(cols):
                        if plat.kind == "ground":
                            tile = self.atlas.grass_brick if r == 0 else self.atlas.brick
                        elif plat.kind == "stone":
                            tile = self.atlas.stone
                        else:
                            tile = self.atlas.brick
                        surface.blit(tile, (sx + c * TILE_SIZE, sy + r * TILE_SIZE))

        # 2. ? 问号砖块（发光动画）
        q_idx = int(time_s * 5.0) % len(self.atlas.question_frames)
        for qb in level.qblocks:
            qr = qb.rect
            if not qr.colliderect(view):
                continue
            tile = self.atlas.question_used if qb.used else self.atlas.question_frames[q_idx]
            surface.blit(tile, (int(qr.x - cam_x), int(qr.y - cam_y)))

        # 3. 弹跳弹簧
        for sp in level.springs:
            sr = sp.rect
            if not sr.colliderect(view):
                continue
            img = self.atlas.spring_pressed if sp.compress_timer > 0.0 else self.atlas.spring_idle
            surface.blit(img, (int(sp.x - cam_x), int(sp.y - img.get_height() - cam_y)))

        # 4. 检查点旗帜 (25m / 50m / 75m)
        f_cp = self.fonts.get(15, bold=True)
        for cp in level.checkpoints:
            if not cp.rect.colliderect(view):
                continue
            img = self.atlas.checkpoint_on if cp.activated else self.atlas.checkpoint_off
            dx = int(cp.x - cam_x - 20)
            dy = int(cp.y - cam_y - img.get_height())
            surface.blit(img, (dx, dy))
            tag = f_cp.render(f"{cp.altitude_m}m", False, GOLD_ACCENT if cp.activated else CREAM_WHITE)
            surface.blit(tag, (int(cp.x - cam_x - tag.get_width() // 2), dy - 20))

        # 5. 100m 马里奥旗杆与像素城堡
        fp = level.flagpole
        if abs(fp.x - (cam_x + SCREEN_WIDTH * 0.5)) < SCREEN_WIDTH:
            px = int(fp.x - cam_x)
            by = int(fp.base_y - cam_y)
            top_y = int(fp.base_y - fp.pole_height - cam_y)
            # 城堡
            castle = self.atlas.castle
            surface.blit(castle, (int(fp.castle_x - cam_x - castle.get_width() // 2), by - castle.get_height()))
            # 旗杆底座 + 杆身 + 顶球
            pygame.draw.rect(surface, OUTLINE_DARK, (px - 16, by - 20, 32, 20))
            pygame.draw.rect(surface, (196, 204, 216), (px - 13, by - 17, 26, 14))
            pygame.draw.rect(surface, OUTLINE_DARK, (px - 6, top_y, 12, int(fp.pole_height) - 18))
            pygame.draw.rect(surface, (234, 240, 248), (px - 3, top_y + 3, 6, int(fp.pole_height) - 24))
            pygame.draw.rect(surface, OUTLINE_DARK, (px - 12, top_y - 14, 24, 24))
            pygame.draw.rect(surface, GOLD_ACCENT, (px - 9, top_y - 11, 18, 18))
            # 旗帜三角像素旗
            fy = int(fp.flag_y - cam_y)
            pts = [(px + 6, fy), (px + 68, fy + 18), (px + 6, fy + 38)]
            pygame.draw.polygon(surface, CORAL_RED, pts)
            pygame.draw.polygon(surface, OUTLINE_DARK, pts, 3)
            pygame.draw.rect(surface, GOLD_ACCENT, (px + 18, fy + 13, 12, 12))

        # 6. 旋转像素金币
        for coin in level.coins:
            if coin.collected or not coin.rect.colliderect(view):
                continue
            cf = int((time_s * 7.5 + coin.bob_phase)) % len(self.atlas.coin_frames)
            bob = int(math.sin(time_s * 4.5 + coin.bob_phase) * 4.0)
            img = self.atlas.coin_frames[cf]
            surface.blit(img, img.get_rect(center=(int(coin.x - cam_x), int(coin.y - cam_y + bob))))

        # 7. 发光漂浮强化道具
        for item in level.powerups:
            if item.collected or not item.rect.colliderect(view):
                continue
            bob = int(math.sin(time_s * 6.0 + item.bob_phase) * 5.0)
            ix = int(item.x - cam_x)
            iy = int(item.y - cam_y + bob)
            # 像素脉冲光框
            pulse = 26 + int(math.sin(time_s * 9.0) * 4)
            glow_col = SPEED_AMBER if item.kind == "speed" else (CORAL_RED if item.kind == "heal" else SHIELD_CYAN)
            pygame.draw.rect(surface, glow_col, (ix - pulse, iy - pulse, pulse * 2, pulse * 2), 3)
            img = self.atlas.powerups[item.kind]
            surface.blit(img, img.get_rect(center=(ix, iy)))

        # 8. 像素地刺与陷阱锤（摆荡锤 / 重击锤）
        for hz in level.hazards:
            if hz.kind == "spike":
                if not hz.hitbox().colliderect(view):
                    continue
                surface.blit(self.atlas.spike, (int(hz.x - cam_x), int(hz.y - self.atlas.spike.get_height() - cam_y)))
            elif hz.kind == "pendulum_hammer":
                hx, hy = hz.pendulum_head_pos()
                px, py = int(hz.x - cam_x), int(hz.y - cam_y)
                if px < -220 or px > SCREEN_WIDTH + 220 or py < -260 or py > SCREEN_HEIGHT + 260:
                    continue
                shx, shy = int(hx - cam_x), int(hy - cam_y)
                # 像素铁链节点
                for i in range(1, 7):
                    t = i / 7.0
                    lx = int(px + (shx - px) * t)
                    ly = int(py + (shy - py) * t)
                    pygame.draw.rect(surface, OUTLINE_DARK, (lx - 5, ly - 5, 10, 10))
                    pygame.draw.rect(surface, (186, 194, 210), (lx - 2, ly - 2, 4, 4))
                # 枢轴方钉
                pygame.draw.rect(surface, OUTLINE_DARK, (px - 9, py - 9, 18, 18))
                pygame.draw.rect(surface, GOLD_ACCENT, (px - 6, py - 6, 12, 12))
                img = self.atlas.hammer_pendulum
                surface.blit(img, img.get_rect(center=(shx, shy)))
            elif hz.kind == "smash_hammer":
                sx = int(hz.x - cam_x)
                gy = int(hz.y - cam_y)
                cy = int(hz.ceiling_y - cam_y)
                if sx < -140 or sx > SCREEN_WIDTH + 140 or gy < -240 or cy > SCREEN_HEIGHT + 240:
                    continue
                st = hz.smash_state()
                # 预警地面警示条（清晰红黄闪烁）
                if st in ("warn", "slam"):
                    warn_col = CORAL_RED if int(time_s * 16) % 2 == 0 else GOLD_ACCENT
                    pygame.draw.rect(surface, warn_col, (sx - 28, gy - 8, 56, 8))
                    pygame.draw.rect(surface, OUTLINE_DARK, (sx - 28, gy - 8, 56, 8), 2)
                hy = int(hz.smash_head_y() - cam_y)
                # 上方液压杆与底座
                pygame.draw.rect(surface, OUTLINE_DARK, (sx - 18, cy - 42, 36, 18))
                pygame.draw.rect(surface, (142, 150, 168), (sx - 15, cy - 39, 30, 12))
                rod_h = max(4, hy - 18 - (cy - 24))
                pygame.draw.rect(surface, OUTLINE_DARK, (sx - 7, cy - 24, 14, rod_h))
                pygame.draw.rect(surface, (196, 204, 218), (sx - 4, cy - 24, 8, rod_h))
                img = self.atlas.hammer_smash
                surface.blit(img, img.get_rect(midbottom=(sx, hy)))

    def _draw_player(self, surface: pygame.Surface, engine, cam_x: float, cam_y: float) -> None:
        p = engine.player
        spec = CHARACTERS[p.char_index]

        # 加速道具金色像素残影
        for ghost in engine.afterimages:
            alpha = int(165 * max(0.0, ghost.life / ghost.max_life))
            draw_character_on_wheel(
                surface,
                spec,
                ghost.x - cam_x,
                ghost.y - cam_y,
                ghost.wheel_angle,
                ghost.anim_time,
                facing_left=ghost.facing_left,
                alpha=alpha,
                tint_gold=True,
            )

        px = p.x - cam_x
        py = p.y - cam_y
        draw_character_on_wheel(
            surface,
            spec,
            px,
            py,
            p.wheel_angle,
            p.anim_time,
            facing_left=(p.facing < 0),
            mood=p.mood,
            invuln_blink=(p.invuln_timer > 0.0),
        )

        # 护盾道具发光像素护盾框
        if p.has_shield:
            pulse = 4 if int(engine.time * 8) % 2 == 0 else 0
            sr = pygame.Rect(int(px - 36 - pulse // 2), int(py - 84 - pulse // 2), 72 + pulse, 88 + pulse)
            shield_surf = pygame.Surface((sr.w, sr.h), pygame.SRCALPHA)
            pygame.draw.rect(shield_surf, (96, 224, 255, 58), (4, 4, sr.w - 8, sr.h - 8))
            pygame.draw.rect(shield_surf, SHIELD_CYAN, (0, 4, sr.w, sr.h - 8), 4)
            pygame.draw.rect(shield_surf, SHIELD_CYAN, (4, 0, sr.w - 8, sr.h), 4)
            pygame.draw.rect(shield_surf, CREAM_WHITE, (8, 8, 12, 6))
            surface.blit(shield_surf, sr.topleft)

    def _draw_effects(self, surface: pygame.Surface, engine, cam_x: float, cam_y: float) -> None:
        for pt in engine.particles:
            sx = int(pt.x - cam_x)
            sy = int(pt.y - cam_y)
            if pt.shape == "ring":
                r = int(pt.size * (2.2 - pt.life / max(0.01, pt.max_life)))
                pygame.draw.rect(surface, pt.color, (sx - r, sy - r, r * 2, r * 2), 3)
            else:
                sz = max(3, int(pt.size * (0.4 + 0.6 * (pt.life / max(0.01, pt.max_life)))))
                pygame.draw.rect(surface, OUTLINE_DARK, (sx - sz // 2 - 1, sy - sz // 2 - 1, sz + 2, sz + 2))
                pygame.draw.rect(surface, pt.color, (sx - sz // 2, sy - sz // 2, sz, sz))

        f_ft = self.fonts.get(18, bold=True)
        for ft in engine.floating_texts:
            sx = int(ft.x - cam_x)
            sy = int(ft.y - cam_y)
            out = f_ft.render(ft.text, False, OUTLINE_DARK)
            main = f_ft.render(ft.text, False, ft.color)
            r = main.get_rect(center=(sx, sy))
            for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                surface.blit(out, (r.x + ox, r.y + oy))
            surface.blit(main, r)
