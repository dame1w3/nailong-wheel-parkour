"""v2.0 复古像素风 UI 面板、HUD、标题菜单、5角色选人、排行榜与结算界面绘制。"""

from __future__ import annotations

import pygame

from .characters import CHARACTERS, draw_character_on_wheel
from .config import (
    COIN_GOLD,
    COINS_PER_POWERUP,
    CORAL_RED,
    CREAM_PANEL,
    CREAM_WHITE,
    GOLD_ACCENT,
    MAX_ALTITUDE,
    MAX_HP,
    MILESTONES,
    MINT_GREEN,
    OUTLINE_DARK,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SHIELD_CYAN,
    SHIELD_DURATION,
    SPEED_AMBER,
    SPEED_BOOST_DURATION,
    get_biome_palette,
)
from .fonts import get_font_manager
from .pixel_art import draw_pixel_panel, get_pixel_atlas


def _draw_outlined_text(
    surface: pygame.Surface,
    text: str,
    size: int,
    pos: tuple[int, int],
    color: tuple[int, int, int] = CREAM_WHITE,
    outline: tuple[int, int, int] = OUTLINE_DARK,
    *,
    bold: bool = True,
    center: bool = False,
    midtop: bool = False,
) -> pygame.Rect:
    font = get_font_manager().get(size, bold=bold)
    main_surf = font.render(text, False, color)
    out_surf = font.render(text, False, outline)
    rect = main_surf.get_rect()
    if center:
        rect.center = pos
    elif midtop:
        rect.midtop = pos
    else:
        rect.topleft = pos
    for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2), (2, 2)):
        surface.blit(out_surf, (rect.x + ox, rect.y + oy))
    surface.blit(main_surf, rect)
    return rect


class UIRenderer:
    """绘制所有复古像素边框 HUD 与游戏界面叠加层。"""

    def __init__(self) -> None:
        self.fonts = get_font_manager()
        self.atlas = get_pixel_atlas()

    def draw_hud(self, surface: pygame.Surface, engine) -> None:
        p = engine.player
        spec = CHARACTERS[p.char_index]
        biome = get_biome_palette(engine.altitude)

        # 1. 左上角：角色名 + 7 颗像素爱心 + 道具持续进度条
        hp_panel = pygame.Rect(16, 14, 294, 86)
        draw_pixel_panel(surface, hp_panel)
        f_sm = self.fonts.get(18, bold=True)
        surface.blit(f_sm.render(f"{spec.name}  HP {p.hp}/{MAX_HP}", False, OUTLINE_DARK), (30, 22))
        for i in range(MAX_HP):
            heart = self.atlas.heart_full if i < p.hp else self.atlas.heart_empty
            surface.blit(heart, (28 + i * 36, 52))

        # 生效中的道具图标与倒计时条
        bar_y = 108
        if p.has_speed_boost:
            self._draw_active_buff(
                surface, 16, bar_y, "speed", "加速", p.speed_boost_timer, SPEED_BOOST_DURATION, SPEED_AMBER
            )
            bar_y += 42
        if p.has_shield:
            self._draw_active_buff(
                surface, 16, bar_y, "shield", "护盾", p.shield_timer, SHIELD_DURATION, SHIELD_CYAN
            )

        # 2. 顶部居中：0m -> 100m 海拔里程碑进度条
        alt_panel = pygame.Rect(334, 14, 592, 86)
        draw_pixel_panel(surface, alt_panel)
        _draw_outlined_text(
            surface,
            f"海拔 {engine.altitude:5.1f} m / {int(MAX_ALTITUDE)} m   [{biome['name']}]",
            21,
            (alt_panel.centerx, 22),
            GOLD_ACCENT,
            midtop=True,
        )
        bar = pygame.Rect(356, 56, 548, 22)
        pygame.draw.rect(surface, OUTLINE_DARK, bar)
        pygame.draw.rect(surface, (76, 60, 48), bar.inflate(-6, -6))
        fill_w = int((bar.w - 6) * max(0.0, min(1.0, engine.altitude / MAX_ALTITUDE)))
        if fill_w > 0:
            pygame.draw.rect(surface, MINT_GREEN, (bar.x + 3, bar.y + 3, fill_w, bar.h - 6))
            pygame.draw.rect(surface, (168, 246, 186), (bar.x + 3, bar.y + 3, fill_w, 5))
        f_tiny = self.fonts.get(12, bold=True)
        for m in MILESTONES:
            mx = bar.x + 3 + int((bar.w - 6) * (m / MAX_ALTITUDE))
            pygame.draw.line(surface, CREAM_WHITE, (mx, bar.y), (mx, bar.bottom), 2)
            lbl = f_tiny.render(f"{m}m", False, OUTLINE_DARK)
            surface.blit(lbl, (mx - lbl.get_width() // 2, bar.bottom + 2))

        # 3. 右上角：积分、用时与 10 金币道具积累槽
        right_panel = pygame.Rect(946, 14, 318, 102)
        draw_pixel_panel(surface, right_panel)
        f_md = self.fonts.get(18, bold=True)
        surface.blit(
            f_md.render(f"积分 {engine.score:05d}   用时 {engine.run_time:4.1f}s", False, OUTLINE_DARK),
            (962, 24),
        )
        coin_icon = self.atlas.coin_frames[int(engine.time * 7) % len(self.atlas.coin_frames)]
        coin_sm = pygame.transform.scale(coin_icon, (24, 24))
        surface.blit(coin_sm, (960, 52))
        surface.blit(
            f_sm.render(
                f"金币 {engine.coin_gauge}/{COINS_PER_POWERUP} → 下一道具 (总{engine.coins})",
                False,
                OUTLINE_DARK,
            ),
            (990, 54),
        )
        cbar = pygame.Rect(962, 84, 286, 18)
        pygame.draw.rect(surface, OUTLINE_DARK, cbar)
        pygame.draw.rect(surface, (82, 64, 48), cbar.inflate(-4, -4))
        cw = int((cbar.w - 4) * (engine.coin_gauge / COINS_PER_POWERUP))
        if cw > 0:
            pygame.draw.rect(surface, COIN_GOLD, (cbar.x + 2, cbar.y + 2, cw, cbar.h - 4))

        # 4. 居中顶部事件横幅（检查点 / 满 10 金币刷道具）
        if engine.banner_timer > 0.0 and engine.banner_text:
            bp = pygame.Rect(SCREEN_WIDTH // 2 - 260, 114, 520, 48)
            draw_pixel_panel(surface, bp, fill=(255, 236, 152))
            _draw_outlined_text(surface, engine.banner_text, 22, bp.center, CREAM_WHITE, center=True)

        # 5. 左下角简洁按键提示
        mute_txt = "已静音" if engine.sound.muted else "音效开"
        hint = f"←/→ 移动   Space/↑ 跳跃(二段跳)   ↓ 快降/下穿   P 暂停   R 重开   M {mute_txt}"
        _draw_outlined_text(surface, hint, 15, (18, SCREEN_HEIGHT - 28), CREAM_WHITE)

    def _draw_active_buff(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        kind: str,
        label: str,
        remaining: float,
        duration: float,
        color: tuple[int, int, int],
    ) -> None:
        rect = pygame.Rect(x, y, 220, 36)
        draw_pixel_panel(surface, rect, fill=(246, 238, 214), px=2)
        surface.blit(self.atlas.powerups_small[kind], (x + 6, y + 4))
        f_sm = self.fonts.get(15, bold=True)
        surface.blit(f_sm.render(f"{label} {remaining:3.1f}s", False, OUTLINE_DARK), (x + 38, y + 7))
        bar = pygame.Rect(x + 116, y + 11, 94, 14)
        pygame.draw.rect(surface, OUTLINE_DARK, bar)
        w = int((bar.w - 4) * max(0.0, min(1.0, remaining / duration)))
        if w > 0:
            pygame.draw.rect(surface, color, (bar.x + 2, bar.y + 2, w, bar.h - 4))

    def draw_title(self, surface: pygame.Surface, engine) -> None:
        title_box = pygame.Rect(SCREEN_WIDTH // 2 - 420, 68, 840, 154)
        draw_pixel_panel(surface, title_box, fill=(255, 236, 154), px=4)
        _draw_outlined_text(
            surface,
            "奶龙独轮车：百米像素攀登",
            46,
            (SCREEN_WIDTH // 2, 118),
            GOLD_ACCENT,
            center=True,
        )
        _draw_outlined_text(
            surface,
            "v2.0 马里奥风像素横版平台攀登 · 5位像素萌宠 · 10金币掉道具 · 7心挑战",
            19,
            (SCREEN_WIDTH // 2, 182),
            CREAM_WHITE,
            center=True,
        )

        # 底部展示全部 5 位像素动物在草地砖上欢快摇摆
        for i, spec in enumerate(CHARACTERS):
            cx = SCREEN_WIDTH // 2 - 320 + i * 160
            draw_character_on_wheel(
                surface,
                spec,
                cx,
                596,
                engine.time * 4.5 + i,
                engine.time + i * 0.4,
                scale=3,
            )

        # 主菜单按钮
        menu_items = ("开始冒险", "排行榜", "退出游戏")
        for idx, label in enumerate(menu_items):
            selected = idx == engine.menu_index
            btn = pygame.Rect(SCREEN_WIDTH // 2 - 170, 268 + idx * 72, 340, 56)
            draw_pixel_panel(
                surface,
                btn,
                fill=GOLD_ACCENT if selected else CREAM_PANEL,
                px=3,
            )
            prefix = ">> " if selected else "   "
            suffix = " <<" if selected else "   "
            _draw_outlined_text(
                surface,
                f"{prefix}{label}{suffix}",
                26,
                btn.center,
                CREAM_WHITE if selected else OUTLINE_DARK,
                OUTLINE_DARK if selected else (255, 252, 240),
                center=True,
            )

        _draw_outlined_text(
            surface,
            "↑/↓ 选择菜单   Enter/Space 确认   L 快捷查看排行榜   M 静音",
            18,
            (SCREEN_WIDTH // 2, 666),
            CREAM_WHITE,
            center=True,
        )

    def draw_char_select(self, surface: pygame.Surface, engine) -> None:
        header = pygame.Rect(SCREEN_WIDTH // 2 - 360, 42, 720, 74)
        draw_pixel_panel(surface, header, fill=(255, 236, 154))
        _draw_outlined_text(surface, "选择你的像素独轮车伙伴", 34, header.center, GOLD_ACCENT, center=True)

        card_w, card_h = 216, 326
        gap = 24
        start_x = (SCREEN_WIDTH - (card_w * 5 + gap * 4)) // 2
        for idx, spec in enumerate(CHARACTERS):
            selected = idx == engine.selected_char_index
            rect = pygame.Rect(start_x + idx * (card_w + gap), 154, card_w, card_h)
            draw_pixel_panel(
                surface,
                rect,
                fill=(255, 244, 182) if selected else CREAM_PANEL,
                border=(220, 118, 22) if selected else OUTLINE_DARK,
                px=4 if selected else 3,
            )
            if selected:
                _draw_outlined_text(surface, "★ 当前选择 ★", 16, (rect.centerx, rect.y + 14), GOLD_ACCENT, midtop=True)
            draw_character_on_wheel(
                surface,
                spec,
                rect.centerx,
                rect.y + 214,
                engine.time * (7.0 if selected else 3.2),
                engine.time + idx * 0.5,
                scale=4 if selected else 3,
                mood="happy" if selected else "normal",
            )
            _draw_outlined_text(surface, spec.name, 26, (rect.centerx, rect.y + 244), GOLD_ACCENT if selected else CREAM_WHITE, center=True)
            f_sub = self.fonts.get(15, bold=False)
            # 按中文逗号自然断行，避免行首出现标点
            parts = spec.subtitle.split("，") if "，" in spec.subtitle else [spec.subtitle]
            for li, line in enumerate(parts[:2]):
                s = f_sub.render(line, False, OUTLINE_DARK)
                surface.blit(s, (rect.centerx - s.get_width() // 2, rect.y + 272 + li * 20))

        footer = pygame.Rect(SCREEN_WIDTH // 2 - 420, 524, 840, 122)
        draw_pixel_panel(surface, footer)
        chosen = CHARACTERS[engine.selected_char_index]
        _draw_outlined_text(
            surface,
            f"已选中：{chosen.name} — {chosen.subtitle}",
            22,
            (footer.centerx, footer.y + 26),
            GOLD_ACCENT,
            center=True,
        )
        _draw_outlined_text(
            surface,
            "←/→ 切换角色   Enter/Space 开始攀登 100m   Esc 返回主菜单",
            20,
            (footer.centerx, footer.y + 78),
            CREAM_WHITE,
            center=True,
        )

    def draw_leaderboard(self, surface: pygame.Surface, engine) -> None:
        panel = pygame.Rect(150, 52, SCREEN_WIDTH - 300, SCREEN_HEIGHT - 104)
        draw_pixel_panel(surface, panel, fill=CREAM_PANEL, px=4)
        _draw_outlined_text(
            surface,
            "百米像素攀登 · 荣誉排行榜 TOP 10",
            34,
            (SCREEN_WIDTH // 2, 92),
            GOLD_ACCENT,
            center=True,
        )

        f_hd = self.fonts.get(20, bold=True)
        headers = ("名次", "角色", "最高海拔", "积分", "金币", "用时", "成绩状态")
        cols_x = (190, 275, 395, 535, 650, 745, 860)
        for hx, title in zip(cols_x, headers):
            surface.blit(f_hd.render(title, False, OUTLINE_DARK), (hx, 138))
        pygame.draw.line(surface, OUTLINE_DARK, (180, 170), (SCREEN_WIDTH - 180, 170), 3)

        entries = engine.leaderboard.entries
        f_row = self.fonts.get(19, bold=True)
        if not entries:
            _draw_outlined_text(
                surface,
                "暂无攀登记录，快去挑战 100m 旗杆刷新榜首吧！",
                24,
                (SCREEN_WIDTH // 2, 340),
                GOLD_ACCENT,
                center=True,
            )
        else:
            for idx, entry in enumerate(entries[:10], start=1):
                ry = 182 + (idx - 1) * 41
                if idx == 1:
                    pygame.draw.rect(surface, (255, 232, 138), (180, ry - 4, SCREEN_WIDTH - 360, 36))
                elif idx % 2 == 0:
                    pygame.draw.rect(surface, (242, 228, 190), (180, ry - 4, SCREEN_WIDTH - 360, 36))
                status = "★ 100m 登顶" if entry.reached_summit else "攀登挑战"
                row_color = (182, 96, 14) if entry.reached_summit else OUTLINE_DARK
                vals = (
                    f"#{idx}",
                    entry.char_name,
                    f"{entry.altitude:5.1f} m",
                    f"{entry.score}",
                    f"{entry.coins}",
                    f"{entry.elapsed_time:5.1f}s",
                    status,
                )
                for cx, val in zip(cols_x, vals):
                    surface.blit(f_row.render(val, False, row_color), (cx, ry))

        _draw_outlined_text(
            surface,
            "按 Esc / Enter 返回主菜单",
            20,
            (SCREEN_WIDTH // 2, panel.bottom - 34),
            CREAM_WHITE,
            center=True,
        )

    def draw_overlay(self, surface: pygame.Surface, engine) -> None:
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill((20, 16, 28, 145))
        surface.blit(dim, (0, 0))

        box = pygame.Rect(SCREEN_WIDTH // 2 - 330, 136, 660, 444)
        if engine.state == "PAUSED":
            draw_pixel_panel(surface, box)
            _draw_outlined_text(surface, "游戏已暂停", 40, (box.centerx, box.y + 66), GOLD_ACCENT, center=True)
            _draw_outlined_text(surface, f"当前海拔：{engine.altitude:.1f} m   积分：{engine.score}", 22, (box.centerx, box.y + 150), CREAM_WHITE, center=True)
            _draw_outlined_text(surface, "P / Esc / Enter 继续攀登", 22, (box.centerx, box.y + 240), CREAM_WHITE, center=True)
            _draw_outlined_text(surface, "R 重新开始    C 切换角色    L 排行榜", 20, (box.centerx, box.y + 300), CREAM_WHITE, center=True)
            return

        is_win = engine.state == "VICTORY"
        draw_pixel_panel(surface, box, fill=(255, 240, 168) if is_win else CREAM_PANEL, px=4)
        title = "★ 100m 登顶胜利！★" if is_win else "挑战结束 · 再接再厉"
        title_col = GOLD_ACCENT if is_win else CORAL_RED
        _draw_outlined_text(surface, title, 40, (box.centerx, box.y + 56), title_col, center=True)

        spec = CHARACTERS[engine.player.char_index]
        draw_character_on_wheel(
            surface,
            spec,
            box.centerx,
            box.y + 196,
            engine.time * 6.0,
            engine.time,
            scale=3,
            mood="happy" if is_win else "hurt",
        )

        # 排行榜名次与新纪录高亮
        if engine.last_is_new_record:
            _draw_outlined_text(surface, "★ 恭喜刷新排行榜第 1 名新纪录！★", 22, (box.centerx, box.y + 224), GOLD_ACCENT, center=True)
        elif engine.last_rank is not None:
            _draw_outlined_text(surface, f"已载入本地排行榜：第 {engine.last_rank} 名！", 21, (box.centerx, box.y + 224), MINT_GREEN, center=True)

        f_stat = self.fonts.get(21, bold=True)
        stats = [
            f"角色：{spec.name}      最高海拔：{engine.altitude:.1f} m / 100 m",
            f"总积分：{engine.score}      金币收集：{engine.coins} 枚",
            f"本次用时：{engine.run_time:.1f} 秒      剩余爱心：{engine.player.hp}/{MAX_HP}",
        ]
        for idx, line in enumerate(stats):
            s = f_stat.render(line, False, OUTLINE_DARK)
            surface.blit(s, (box.centerx - s.get_width() // 2, box.y + 258 + idx * 34))

        _draw_outlined_text(
            surface,
            "Enter / R 再来一局    C 更换角色    L 查看排行榜    Esc 主菜单",
            18,
            (box.centerx, box.bottom - 38),
            CREAM_WHITE,
            center=True,
        )
