"""v3.0 复古像素世界渲染器：十关主题视差背景、主题砖块、新机关、主题哥布林与武器战斗特效。"""

from __future__ import annotations

import math

import pygame

from .characters import CHARACTERS, draw_character_on_wheel
from .combat import WEAPONS
from .combat_art import get_combat_atlas, get_goblin_sprite, get_themed_tiles
from .config import (
    CORAL_RED,
    CREAM_WHITE,
    FIRE_ORANGE,
    GOLD_ACCENT,
    OUTLINE_DARK,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SHIELD_CYAN,
    SPEED_AMBER,
    TILE_SIZE,
    lerp_color,
)
from .fonts import get_font_manager
from .level import LevelData
from .pixel_art import get_pixel_atlas
from .themes import get_level_theme
from .ui_renderer import UIRenderer


class GameRenderer:
    """将完整十关主题像素世界、战斗特效与复古像素 UI 渲染到画布。"""

    def __init__(self) -> None:
        self.atlas = get_pixel_atlas()
        self.combat_atlas = get_combat_atlas()
        self.ui = UIRenderer()
        self.fonts = get_font_manager()
        self._cloud_cache: dict[tuple, pygame.Surface] = {}
        self._stars = [
            ((i * 197 + 41) % SCREEN_WIDTH, (i * 89 + 23) % (SCREEN_HEIGHT - 160), (i % 3) + 1)
            for i in range(44)
        ]

    def _get_cloud(self, main: tuple[int, int, int], shade: tuple[int, int, int], scale: int) -> pygame.Surface:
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

        if engine.state in ("TITLE", "CHAR_SELECT", "LEADERBOARD"):
            preview_lvl = engine.selected_level if engine.state == "CHAR_SELECT" else 1
            self._draw_backdrop(surface, engine.time * 48.0, 0.0, preview_lvl, engine.time)
            grass_t, brick_t, _ = get_themed_tiles(preview_lvl)
            ground_y = 596
            for tx in range(0, SCREEN_WIDTH + TILE_SIZE, TILE_SIZE):
                ox = tx - int(engine.time * 60.0) % TILE_SIZE
                surface.blit(grass_t, (ox, ground_y))
                surface.blit(brick_t, (ox, ground_y + TILE_SIZE))
                surface.blit(brick_t, (ox, ground_y + TILE_SIZE * 2))
            if engine.state == "TITLE":
                self.ui.draw_title(surface, engine)
            elif engine.state == "CHAR_SELECT":
                self.ui.draw_char_select(surface, engine)
            else:
                self.ui.draw_leaderboard(surface, engine)
            return

        # 1. 当前关卡主题像素视差背景 + 氛围装饰
        self._draw_backdrop(surface, cam_x, cam_y, engine.current_level, engine.time)

        # 2. 关卡实体（主题砖块、碎裂砖、问号砖、弹簧、检查点、旗杆、金币、道具、武器、机关、哥布林）
        self._draw_level(surface, engine.level, cam_x, cam_y, engine.time)

        # 3. 玩家、手持武器、挥砍弧光、火球与敌方弹丸
        self._draw_player(surface, engine, cam_x, cam_y)
        self._draw_projectiles(surface, engine, cam_x, cam_y)

        # 4. 像素粒子与漂浮文字
        self._draw_effects(surface, engine, cam_x, cam_y)

        # 5. HUD 与叠加层
        self.ui.draw_hud(surface, engine)
        if engine.state in ("PAUSED", "STAGE_CLEAR", "VICTORY", "GAME_OVER"):
            self.ui.draw_overlay(surface, engine)

    def _draw_backdrop(
        self,
        surface: pygame.Surface,
        cam_x: float,
        cam_y: float,
        level_num: int,
        time_s: float,
    ) -> None:
        th = get_level_theme(level_num)
        band = 24
        for y in range(0, SCREEN_HEIGHT, band):
            t = y / SCREEN_HEIGHT
            col = lerp_color(th.sky_top, th.sky_mid, t * 2.0) if t < 0.5 else lerp_color(th.sky_mid, th.sky_bottom, (t - 0.5) * 2.0)
            pygame.draw.rect(surface, col, (0, y, SCREEN_WIDTH, band))

        if th.stars_alpha > 10:
            for idx, (stx, sty, sz) in enumerate(self._stars):
                if 0.55 + 0.45 * math.sin(time_s * 3.5 + idx * 1.3) < 0.42:
                    continue
                px = int((stx - cam_x * 0.04) % SCREEN_WIDTH)
                py = int((sty - cam_y * 0.03) % (SCREEN_HEIGHT - 160))
                col = GOLD_ACCENT if idx % 3 == 0 else CREAM_WHITE
                pygame.draw.rect(surface, col, (px, py, sz * 3, sz * 3))

        # 赛博霓虹城 & 天空遗迹 & 终极城垛专属远景轮廓
        if th.ambient == "cyber":
            self._draw_cyber_skyline(surface, cam_x * 0.14, time_s)
        elif th.ambient == "ruins":
            self._draw_ruin_pillars(surface, cam_x * 0.14)
        else:
            self._draw_pixel_hills(surface, cam_x * 0.12, 548, 220, 146, th.far_hill, th.hill_hi)
            self._draw_pixel_hills(surface, cam_x * 0.24, 618, 180, 114, th.near_hill, th.hill_hi)

        # 主题云朵
        cloud_lg = self._get_cloud(th.cloud_main, th.cloud_shade, 4)
        cloud_sm = self._get_cloud(th.cloud_main, th.cloud_shade, 3)
        for i in range(5):
            cx = int(((i * 290 + 70) - cam_x * 0.13) % (SCREEN_WIDTH + 220)) - 110
            cy = 76 + (i % 3) * 82
            surface.blit(cloud_lg if i % 2 == 0 else cloud_sm, (cx, cy))

        # 10 关专属动态像素氛围（樱花/海浪/枫叶/荧光蘑菇/雪花/熔岩）
        self._draw_ambient(surface, th.ambient, cam_x, time_s)

    def _draw_cyber_skyline(self, surface: pygame.Surface, scroll_x: float, time_s: float) -> None:
        period = 120
        off = int(scroll_x) % period
        for i, x in enumerate(range(-period, SCREEN_WIDTH + period, period)):
            bx = x - off
            bh = 170 + ((i * 73) % 160)
            by = SCREEN_HEIGHT - bh
            pygame.draw.rect(surface, (28, 12, 46), (bx, by, 96, bh))
            pygame.draw.rect(surface, (242, 46, 108), (bx, by, 96, 4))
            pygame.draw.rect(surface, (118, 38, 152), (bx, by, 96, bh), 3)
            for wy in range(by + 18, SCREEN_HEIGHT - 24, 24):
                for wx in (bx + 16, bx + 44, bx + 70):
                    glow = (255, 58, 112) if ((wx + wy + int(time_s * 2)) // 24) % 3 == 0 else (96, 226, 255)
                    pygame.draw.rect(surface, glow, (wx, wy, 10, 12))

    def _draw_ruin_pillars(self, surface: pygame.Surface, scroll_x: float) -> None:
        period = 240
        off = int(scroll_x) % period
        for x in range(-period, SCREEN_WIDTH + period, period):
            px = x - off + 60
            pygame.draw.rect(surface, (192, 186, 174), (px, 340, 44, 380))
            pygame.draw.rect(surface, (242, 234, 212), (px - 8, 332, 60, 18))
            pygame.draw.rect(surface, OUTLINE_DARK, (px, 340, 44, 380), 3)

    def _draw_ambient(self, surface: pygame.Surface, ambient: str, cam_x: float, time_s: float) -> None:
        if ambient in ("sakura", "maple", "snow"):
            col = (255, 178, 210) if ambient == "sakura" else ((238, 92, 42) if ambient == "maple" else (250, 254, 255))
            sz = 6 if ambient != "snow" else 5
            for i in range(22):
                px = int((i * 83 + time_s * (42 + (i % 4) * 14) - cam_x * 0.25) % SCREEN_WIDTH)
                py = int((i * 57 + time_s * (46 + (i % 3) * 18)) % SCREEN_HEIGHT)
                pygame.draw.rect(surface, col, (px, py, sz, sz))
        elif ambient == "waves":
            off = int(time_s * 54.0 + cam_x * 0.2) % 64
            for x in range(-64, SCREEN_WIDTH + 64, 64):
                pygame.draw.rect(surface, (52, 198, 214), (x - off, SCREEN_HEIGHT - 34, 52, 14))
                pygame.draw.rect(surface, (218, 252, 255), (x - off + 6, SCREEN_HEIGHT - 34, 32, 4))
        elif ambient == "mushrooms":
            off = int(cam_x * 0.22) % 210
            for i, x in enumerate(range(-210, SCREEN_WIDTH + 210, 210)):
                mx = x - off + 48
                my = 590 + (i % 2) * 18
                cap_col = (92, 234, 224) if i % 2 == 0 else (186, 114, 252)
                pygame.draw.rect(surface, (198, 216, 236), (mx + 14, my, 12, 26))
                pygame.draw.rect(surface, cap_col, (mx, my - 14, 40, 18))
                pygame.draw.rect(surface, CREAM_WHITE, (mx + 8, my - 10, 6, 6))
        elif ambient == "lava":
            pygame.draw.rect(surface, (238, 78, 32), (0, SCREEN_HEIGHT - 28, SCREEN_WIDTH, 28))
            for i in range(18):
                ex = int((i * 97 - cam_x * 0.2) % SCREEN_WIDTH)
                ey = int((SCREEN_HEIGHT - ((i * 53 + time_s * 68) % 220)))
                pygame.draw.rect(surface, GOLD_ACCENT if i % 2 == 0 else FIRE_ORANGE, (ex, ey, 5, 5))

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
        offset = int(scroll_x) % period
        for x in range(-period, SCREEN_WIDTH + period, period):
            cx = x - offset
            for t in range(6):
                w = int(period * (0.95 - t * 0.13))
                th = height // 6
                rx = cx + (period - w) // 2
                ry = base_y - (t + 1) * th
                pygame.draw.rect(surface, OUTLINE_DARK, (rx - 3, ry - 3, w + 6, th + 6))
                pygame.draw.rect(surface, fill, (rx, ry, w, th + 4))
                pygame.draw.rect(surface, hi, (rx, ry, w, min(6, th)))
        pygame.draw.rect(surface, fill, (0, base_y, SCREEN_WIDTH, SCREEN_HEIGHT - base_y))

    def _draw_level(self, surface: pygame.Surface, level: LevelData, cam_x: float, cam_y: float, time_s: float) -> None:
        view = pygame.Rect(int(cam_x) - 140, int(cam_y) - 140, SCREEN_WIDTH + 280, SCREEN_HEIGHT + 280)
        grass_t, brick_t, stone_t = get_themed_tiles(level.level_num)

        # 1. 平台瓦片（含碎裂砖块抖动与虚线重生预览）
        for plat in level.platforms:
            if not plat.rect.colliderect(view):
                continue
            sx, sy = int(plat.x - cam_x), int(plat.y - cam_y)
            cols = max(1, int(round(plat.w / TILE_SIZE)))
            rows = max(1, int(round(plat.h / TILE_SIZE)))
            if plat.kind == "crumble":
                if plat.crumble_state == "broken":
                    pygame.draw.rect(surface, (196, 176, 152), (sx + 2, sy + 2, int(plat.w) - 4, int(plat.h) - 4), 2)
                    continue
                jitter = int(math.sin(time_s * 55.0) * 3) if plat.crumble_state == "shaking" else 0
                tile = self.combat_atlas.crumble_shaking if plat.crumble_state == "shaking" else self.combat_atlas.crumble_solid
                for c in range(cols):
                    surface.blit(tile, (sx + c * TILE_SIZE + jitter, sy))
            elif plat.kind == "oneway":
                for c in range(cols):
                    surface.blit(self.atlas.oneway, (sx + c * TILE_SIZE, sy))
            elif plat.kind == "moving":
                for c in range(cols):
                    surface.blit(self.atlas.moving, (sx + c * TILE_SIZE, sy))
            else:
                for r in range(rows):
                    for c in range(cols):
                        tile = (grass_t if r == 0 else brick_t) if plat.kind == "ground" else (stone_t if plat.kind == "stone" else brick_t)
                        surface.blit(tile, (sx + c * TILE_SIZE, sy + r * TILE_SIZE))

        # 2. ? 问号砖块、弹簧、检查点、旗杆与城堡
        q_idx = int(time_s * 5.0) % len(self.atlas.question_frames)
        for qb in level.qblocks:
            if qb.rect.colliderect(view):
                tile = self.atlas.question_used if qb.used else self.atlas.question_frames[q_idx]
                surface.blit(tile, (int(qb.rect.x - cam_x), int(qb.rect.y - cam_y)))

        for sp in level.springs:
            if sp.rect.colliderect(view):
                img = self.atlas.spring_pressed if sp.compress_timer > 0.0 else self.atlas.spring_idle
                surface.blit(img, (int(sp.x - cam_x), int(sp.y - img.get_height() - cam_y)))

        f_cp = self.fonts.get(15, bold=True)
        for cp in level.checkpoints:
            if cp.rect.colliderect(view):
                img = self.atlas.checkpoint_on if cp.activated else self.atlas.checkpoint_off
                dx, dy = int(cp.x - cam_x - 20), int(cp.y - cam_y - img.get_height())
                surface.blit(img, (dx, dy))
                tag = f_cp.render(f"{cp.altitude_m}m", False, GOLD_ACCENT if cp.activated else CREAM_WHITE)
                surface.blit(tag, (int(cp.x - cam_x - tag.get_width() // 2), dy - 20))

        fp = level.flagpole
        if abs(fp.x - (cam_x + SCREEN_WIDTH * 0.5)) < SCREEN_WIDTH:
            px, by = int(fp.x - cam_x), int(fp.base_y - cam_y)
            top_y = int(fp.base_y - fp.pole_height - cam_y)
            castle = self.atlas.castle
            surface.blit(castle, (int(fp.castle_x - cam_x - castle.get_width() // 2), by - castle.get_height()))
            pygame.draw.rect(surface, OUTLINE_DARK, (px - 16, by - 20, 32, 20))
            pygame.draw.rect(surface, (196, 204, 216), (px - 13, by - 17, 26, 14))
            pygame.draw.rect(surface, OUTLINE_DARK, (px - 6, top_y, 12, int(fp.pole_height) - 18))
            pygame.draw.rect(surface, (234, 240, 248), (px - 3, top_y + 3, 6, int(fp.pole_height) - 24))
            pygame.draw.rect(surface, OUTLINE_DARK, (px - 12, top_y - 14, 24, 24))
            pygame.draw.rect(surface, GOLD_ACCENT, (px - 9, top_y - 11, 18, 18))
            fy = int(fp.flag_y - cam_y)
            pts = [(px + 6, fy), (px + 68, fy + 18), (px + 6, fy + 38)]
            pygame.draw.polygon(surface, CORAL_RED, pts)
            pygame.draw.polygon(surface, OUTLINE_DARK, pts, 3)
            pygame.draw.rect(surface, GOLD_ACCENT, (px + 18, fy + 13, 12, 12))

        # 3. 金币、强化道具、武器掉落道具
        for coin in level.coins:
            if not coin.collected and coin.rect.colliderect(view):
                cf = int((time_s * 7.5 + coin.bob_phase)) % len(self.atlas.coin_frames)
                bob = int(math.sin(time_s * 4.5 + coin.bob_phase) * 4.0)
                img = self.atlas.coin_frames[cf]
                surface.blit(img, img.get_rect(center=(int(coin.x - cam_x), int(coin.y - cam_y + bob))))

        for item in level.powerups:
            if not item.collected and item.rect.colliderect(view):
                bob = int(math.sin(time_s * 6.0 + item.bob_phase) * 5.0)
                ix, iy = int(item.x - cam_x), int(item.y - cam_y + bob)
                pulse = 26 + int(math.sin(time_s * 9.0) * 4)
                glow = SPEED_AMBER if item.kind == "speed" else (CORAL_RED if item.kind == "heal" else SHIELD_CYAN)
                pygame.draw.rect(surface, glow, (ix - pulse, iy - pulse, pulse * 2, pulse * 2), 3)
                img = self.atlas.powerups[item.kind]
                surface.blit(img, img.get_rect(center=(ix, iy)))

        for wp in level.weapon_pickups:
            if not wp.collected and wp.rect.colliderect(view):
                bob = int(math.sin(time_s * 6.5 + wp.bob_phase) * 5.0)
                wx, wy = int(wp.x - cam_x), int(wp.y - cam_y + bob)
                spec = WEAPONS[wp.weapon_id]
                pulse = 26 + int(math.sin(time_s * 10.0) * 4)
                pygame.draw.rect(surface, spec.color, (wx - pulse, wy - pulse, pulse * 2, pulse * 2), 3)
                img = self.combat_atlas.weapons_right[wp.weapon_id]
                surface.blit(img, img.get_rect(center=(wx, wy)))

        # 4. 全部 7 类机关
        self._draw_hazards(surface, level, cam_x, cam_y, time_s, view)

        # 5. 主题哥布林（含精英血条与冰霜减速着色）
        for gob in level.goblins:
            if not gob.alive or not gob.rect.colliderect(view):
                continue
            af = int(gob.anim_time * 6.5) % 2
            sprite = get_goblin_sprite(
                level.level_num,
                gob.tier,
                anim_frame=af,
                facing_left=(gob.facing < 0),
                hurt=(gob.hurt_timer > 0.0),
                chilled=(gob.chill_timer > 0.0),
            )
            gx, gy = int(gob.x - cam_x), int(gob.y - cam_y)
            surface.blit(sprite, sprite.get_rect(midbottom=(gx, gy)))
            if gob.max_hp > 1 and gob.hp < gob.max_hp:
                bar_w = 34
                bx, by = gx - bar_w // 2, gy - gob.height - 12
                pygame.draw.rect(surface, OUTLINE_DARK, (bx, by, bar_w, 8))
                fill = int((bar_w - 4) * (gob.hp / gob.max_hp))
                if fill > 0:
                    pygame.draw.rect(surface, CORAL_RED, (bx + 2, by + 2, fill, 4))

    def _draw_hazards(self, surface: pygame.Surface, level: LevelData, cam_x: float, cam_y: float, time_s: float, view: pygame.Rect) -> None:
        for hz in level.hazards:
            if hz.kind == "spike" and hz.hitbox().colliderect(view):
                surface.blit(self.atlas.spike, (int(hz.x - cam_x), int(hz.y - self.atlas.spike.get_height() - cam_y)))
            elif hz.kind == "pendulum_hammer":
                px, py = int(hz.x - cam_x), int(hz.y - cam_y)
                if -220 <= px <= SCREEN_WIDTH + 220 and -260 <= py <= SCREEN_HEIGHT + 260:
                    hx, hy = hz.pendulum_head_pos()
                    shx, shy = int(hx - cam_x), int(hy - cam_y)
                    for i in range(1, 7):
                        lx, ly = int(px + (shx - px) * (i / 7.0)), int(py + (shy - py) * (i / 7.0))
                        pygame.draw.rect(surface, OUTLINE_DARK, (lx - 5, ly - 5, 10, 10))
                        pygame.draw.rect(surface, (186, 194, 210), (lx - 2, ly - 2, 4, 4))
                    pygame.draw.rect(surface, OUTLINE_DARK, (px - 9, py - 9, 18, 18))
                    pygame.draw.rect(surface, GOLD_ACCENT, (px - 6, py - 6, 12, 12))
                    surface.blit(self.atlas.hammer_pendulum, self.atlas.hammer_pendulum.get_rect(center=(shx, shy)))
            elif hz.kind == "smash_hammer":
                sx, gy, cy = int(hz.x - cam_x), int(hz.y - cam_y), int(hz.ceiling_y - cam_y)
                if -140 <= sx <= SCREEN_WIDTH + 140 and -240 <= gy and cy <= SCREEN_HEIGHT + 240:
                    if hz.smash_state() in ("warn", "slam"):
                        wc = CORAL_RED if int(time_s * 16) % 2 == 0 else GOLD_ACCENT
                        pygame.draw.rect(surface, wc, (sx - 28, gy - 8, 56, 8))
                    hy = int(hz.smash_head_y() - cam_y)
                    pygame.draw.rect(surface, OUTLINE_DARK, (sx - 18, cy - 42, 36, 18))
                    pygame.draw.rect(surface, (142, 150, 168), (sx - 15, cy - 39, 30, 12))
                    rod_h = max(4, hy - 18 - (cy - 24))
                    pygame.draw.rect(surface, OUTLINE_DARK, (sx - 7, cy - 24, 14, rod_h))
                    pygame.draw.rect(surface, (196, 204, 218), (sx - 4, cy - 24, 8, rod_h))
                    surface.blit(self.atlas.hammer_smash, self.atlas.hammer_smash.get_rect(midbottom=(sx, hy)))
            elif hz.kind == "flame_jet":
                fx, fy = int(hz.x - cam_x), int(hz.y - cam_y)
                if -100 <= fx <= SCREEN_WIDTH + 100 and -160 <= fy <= SCREEN_HEIGHT + 160:
                    st = hz.flame_state()
                    vent = self.combat_atlas.flame_vent_warn if st in ("warn", "erupt") else self.combat_atlas.flame_vent_idle
                    surface.blit(vent, (fx, fy - vent.get_height()))
                    if st == "erupt":
                        pf = self.combat_atlas.flame_pillar_frames[int(time_s * 14) % 2]
                        for seg in range(3):
                            surface.blit(pf, (fx + 4, fy - vent.get_height() - 36 * (seg + 1) + 4))
            elif hz.kind == "fire_bar":
                px, py = int(hz.x - cam_x), int(hz.y - cam_y)
                if -160 <= px <= SCREEN_WIDTH + 160 and -160 <= py <= SCREEN_HEIGHT + 160:
                    pygame.draw.rect(surface, OUTLINE_DARK, (px - 10, py - 10, 20, 20))
                    pygame.draw.rect(surface, FIRE_ORANGE, (px - 7, py - 7, 14, 14))
                    orb = self.combat_atlas.fire_orb_frames[int(time_s * 12) % 2]
                    for ox, oy in hz.fire_bar_orbs():
                        surface.blit(orb, orb.get_rect(center=(int(ox - cam_x), int(oy - cam_y))))
            elif hz.kind == "sawblade":
                rx1, rx2 = int(hz.x - hz.rail_range - cam_x), int(hz.x + hz.rail_range - cam_x)
                ry = int(hz.y - 6 - cam_y)
                if rx2 >= -80 and rx1 <= SCREEN_WIDTH + 80 and -80 <= ry <= SCREEN_HEIGHT + 80:
                    pygame.draw.rect(surface, OUTLINE_DARK, (rx1, ry, max(8, rx2 - rx1), 8))
                    pygame.draw.rect(surface, (182, 190, 206), (rx1 + 2, ry + 2, max(4, rx2 - rx1 - 4), 4))
                    sx, sy = hz.saw_pos()
                    saw = self.combat_atlas.sawblade_frames[int(time_s * 18) % 2]
                    surface.blit(saw, saw.get_rect(center=(int(sx - cam_x), int(sy - cam_y))))
            elif hz.kind == "cannon":
                cx, cy = int(hz.x - cam_x), int(hz.y - cam_y)
                if -100 <= cx <= SCREEN_WIDTH + 100 and -100 <= cy <= SCREEN_HEIGHT + 100:
                    img = self.combat_atlas.cannon_left if hz.direction < 0 else self.combat_atlas.cannon_right
                    surface.blit(img, (cx, cy - img.get_height()))
                    if hz.fire_timer < 0.35 and int(time_s * 18) % 2 == 0:
                        pygame.draw.rect(surface, GOLD_ACCENT, (cx + (0 if hz.direction < 0 else 38), cy - 26, 8, 8))

    def _draw_player(self, surface: pygame.Surface, engine, cam_x: float, cam_y: float) -> None:
        p = engine.player
        spec = CHARACTERS[p.char_index]
        for ghost in engine.afterimages:
            alpha = int(165 * max(0.0, ghost.life / ghost.max_life))
            draw_character_on_wheel(
                surface, spec, ghost.x - cam_x, ghost.y - cam_y, ghost.wheel_angle, ghost.anim_time,
                facing_left=ghost.facing_left, alpha=alpha, tint_gold=True,
            )

        px, py = p.x - cam_x, p.y - cam_y
        # 空中二段跳翻转时微弹跃与轻快闪光环
        flip_lift = int(math.sin((p.flip_timer / 0.28) * math.pi) * 6.0) if p.flip_timer > 0.0 else 0
        draw_character_on_wheel(
            surface, spec, px, py - flip_lift, p.wheel_angle, p.anim_time,
            facing_left=(p.facing < 0), mood=p.mood, invuln_blink=(p.invuln_timer > 0.0),
        )

        # 绘制手持专属像素武器与各流派（斩击/长鞭/突刺/双镰/重锤）攻击特效！
        if p.weapon_drawn:
            wid = p.equipped_weapon_id
            wspec = WEAPONS[wid]
            w_img = self.combat_atlas.weapons_right[wid] if p.facing >= 0 else self.combat_atlas.weapons_left[wid]
            hand_x = int(px + p.facing * 24)
            hand_y = int(py - 38 - flip_lift)
            if p.active_slash is not None:
                prog = p.active_slash.progress
                if wspec.style == "thrust":
                    ext = int(math.sin(prog * math.pi) * 38)
                    hand_x += p.facing * ext
                elif wspec.style == "whip":
                    ext = int(math.sin(prog * math.pi) * 24)
                    hand_x += p.facing * ext
                    angle = (-18 + math.sin(prog * math.pi * 2.0) * 26) * (-p.facing)
                    w_img = pygame.transform.rotate(w_img, angle)
                elif wspec.style == "slam":
                    angle = (-88 + prog * 168) * (-p.facing)
                    w_img = pygame.transform.rotate(w_img, angle)
                    hand_x += p.facing * int(8 + prog * 14)
                    hand_y += int(-10 + prog * 18)
                elif wspec.style == "twin":
                    angle = (-65 + prog * 145) * (-p.facing)
                    w_img = pygame.transform.rotate(w_img, angle)
                    hand_x += p.facing * 14
                else:
                    angle = (-56 + prog * 124) * (-p.facing)
                    w_img = pygame.transform.rotate(w_img, angle)
                    hand_x += p.facing * 12
                self._draw_weapon_slash_fx(surface, p, wspec, prog, cam_x, cam_y)
            surface.blit(w_img, w_img.get_rect(center=(hand_x, hand_y)))

        if p.has_shield:
            pulse = 4 if int(engine.time * 8) % 2 == 0 else 0
            sr = pygame.Rect(int(px - 36 - pulse // 2), int(py - 84 - pulse // 2), 72 + pulse, 88 + pulse)
            shield_surf = pygame.Surface((sr.w, sr.h), pygame.SRCALPHA)
            pygame.draw.rect(shield_surf, (96, 224, 255, 58), (4, 4, sr.w - 8, sr.h - 8))
            pygame.draw.rect(shield_surf, SHIELD_CYAN, (0, 4, sr.w, sr.h - 8), 4)
            pygame.draw.rect(shield_surf, SHIELD_CYAN, (4, 0, sr.w - 8, sr.h), 4)
            pygame.draw.rect(shield_surf, CREAM_WHITE, (8, 8, 12, 6))
            surface.blit(shield_surf, sr.topleft)

    def _draw_weapon_slash_fx(self, surface: pygame.Surface, player, wspec, prog: float, cam_x: float, cam_y: float) -> None:
        """为 6 种武器流派绘制专属像素挥砍/鞭击/浪涌突刺/双月刃/重锤震波特效。"""
        hr = player.active_slash.hitbox(player.x, player.y)
        sr = pygame.Rect(int(hr.x - cam_x), int(hr.y - cam_y), max(8, hr.w), max(8, hr.h))
        fx = pygame.Surface((sr.w, sr.h), pygame.SRCALPHA)
        if wspec.style == "whip":
            mid_y = sr.h // 2
            segs = 6
            for i in range(segs):
                seg_w = max(4, sr.w // segs)
                wy = mid_y + int(math.sin(prog * 9.0 + i * 1.1) * 7)
                pygame.draw.rect(fx, (*wspec.color, 220), (i * seg_w, wy - 4, seg_w + 1, 8))
                pygame.draw.rect(fx, (*wspec.accent, 235), (i * seg_w, wy - 2, seg_w, 3))
        elif wspec.style == "thrust":
            pygame.draw.rect(fx, (*wspec.color, 110), (0, sr.h // 4, sr.w, sr.h // 2))
            pygame.draw.rect(fx, (*wspec.accent, 235), (0, sr.h // 2 - 4, sr.w, 8))
            tip_x = sr.w - 14 if player.facing >= 0 else 2
            pygame.draw.rect(fx, (*wspec.accent, 240), (tip_x, 2, 12, sr.h - 4))
        elif wspec.style == "twin":
            pygame.draw.rect(fx, (*wspec.color, 115), (2, 4, sr.w - 4, sr.h // 2 - 4))
            pygame.draw.rect(fx, (*wspec.accent, 225), (0, 2, sr.w, 6))
            pygame.draw.rect(fx, (*wspec.color, 130), (2, sr.h // 2 + 2, sr.w - 4, sr.h // 2 - 6))
            pygame.draw.rect(fx, (*wspec.accent, 225), (0, sr.h - 8, sr.w, 6))
        elif wspec.style == "slam":
            pygame.draw.rect(fx, (*wspec.color, 110), (4, 6, sr.w - 8, sr.h - 10))
            wave_h = max(6, int(10 + prog * 10))
            pygame.draw.rect(fx, (*wspec.accent, 235), (0, sr.h - wave_h, sr.w, wave_h))
            pygame.draw.rect(fx, (*wspec.color, 240), (0, sr.h - wave_h - 4, sr.w, 5))
        else:
            # slash / cleave (含双金圣剑与烈焰大剑多层弧光)
            pygame.draw.rect(fx, (*wspec.color, 105), (2, 4, sr.w - 4, sr.h - 8))
            pygame.draw.rect(fx, (*wspec.accent, 225), (0, 2, sr.w, 7))
            pygame.draw.rect(fx, (*wspec.color, 230), (0, sr.h - 9, sr.w, 7))
            if wspec.extra_effect in ("double_gold", "fire_burst"):
                pygame.draw.rect(fx, (*wspec.accent, 175), (4, sr.h // 2 - 3, sr.w - 8, 6))
        surface.blit(fx, sr.topleft)

    def _draw_projectiles(self, surface: pygame.Surface, engine, cam_x: float, cam_y: float) -> None:
        for fb in engine.fireballs:
            frames_map = self.combat_atlas.skill_frames_right if fb.facing >= 0 else self.combat_atlas.skill_frames_left
            frames = frames_map.get(fb.skill_id, self.combat_atlas.fireball_frames)
            img = frames[int(fb.anim_time * 16) % len(frames)]
            surface.blit(img, img.get_rect(center=(int(fb.x - cam_x), int(fb.y - cam_y))))
        for pr in engine.enemy_projectiles:
            surface.blit(self.combat_atlas.stone_ball, self.combat_atlas.stone_ball.get_rect(center=(int(pr.x - cam_x), int(pr.y - cam_y))))

    def _draw_effects(self, surface: pygame.Surface, engine, cam_x: float, cam_y: float) -> None:
        for pt in engine.particles:
            sx, sy = int(pt.x - cam_x), int(pt.y - cam_y)
            if pt.shape == "ring":
                r = int(pt.size * (2.2 - pt.life / max(0.01, pt.max_life)))
                pygame.draw.rect(surface, pt.color, (sx - r, sy - r, r * 2, r * 2), 3)
            else:
                sz = max(3, int(pt.size * (0.4 + 0.6 * (pt.life / max(0.01, pt.max_life)))))
                pygame.draw.rect(surface, OUTLINE_DARK, (sx - sz // 2 - 1, sy - sz // 2 - 1, sz + 2, sz + 2))
                pygame.draw.rect(surface, pt.color, (sx - sz // 2, sy - sz // 2, sz, sz))

        f_ft = self.fonts.get(18, bold=True)
        for ft in engine.floating_texts:
            sx, sy = int(ft.x - cam_x), int(ft.y - cam_y)
            out = f_ft.render(ft.text, False, OUTLINE_DARK)
            main = f_ft.render(ft.text, False, ft.color)
            r = main.get_rect(center=(sx, sy))
            for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                surface.blit(out, (r.x + ox, r.y + oy))
            surface.blit(main, r)
