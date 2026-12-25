"""v3.0 复古像素风 UI：技能武器栏、十关选择器、过关结算、排行榜与全状态叠加层。"""

from __future__ import annotations

import pygame

from .characters import CHARACTERS, draw_character_on_wheel
from .combat import SKILLS, WEAPONS
from .combat_art import get_combat_atlas
from .config import (
    COIN_GOLD,
    COINS_PER_POWERUP,
    CORAL_RED,
    CREAM_PANEL,
    CREAM_WHITE,
    FIRE_ORANGE,
    FIREBALL_COOLDOWN,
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
)
from .fonts import get_font_manager
from .pixel_art import draw_pixel_panel, get_pixel_atlas
from .themes import TOTAL_LEVELS, get_level_theme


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
    """绘制全部 v3.0 复古像素 HUD、技能武器栏与游戏界面。"""

    def __init__(self) -> None:
        self.fonts = get_font_manager()
        self.atlas = get_pixel_atlas()
        self.combat_atlas = get_combat_atlas()

    def draw_hud(self, surface: pygame.Surface, engine) -> None:
        p = engine.player
        spec = CHARACTERS[p.char_index]
        theme = get_level_theme(engine.current_level)

        # 1. 左上角：角色 + 7 颗像素爱心 + 强化倒计时
        hp_panel = pygame.Rect(16, 12, 294, 84)
        draw_pixel_panel(surface, hp_panel)
        f_sm = self.fonts.get(17, bold=True)
        surface.blit(f_sm.render(f"{spec.name}  HP {p.hp}/{MAX_HP}  击败:{engine.goblins_defeated}", False, OUTLINE_DARK), (28, 20))
        for i in range(MAX_HP):
            heart = self.atlas.heart_full if i < p.hp else self.atlas.heart_empty
            surface.blit(heart, (28 + i * 36, 50))

        bar_y = 104
        if p.has_speed_boost:
            self._draw_active_buff(surface, 16, bar_y, "speed", "加速", p.speed_boost_timer, SPEED_BOOST_DURATION, SPEED_AMBER)
            bar_y += 40
        if p.has_shield:
            self._draw_active_buff(surface, 16, bar_y, "shield", "护盾", p.shield_timer, SHIELD_DURATION, SHIELD_CYAN)

        # 2. 顶部居中：第 X/10 关 · 关卡名 + 0m->100m 海拔里程碑
        alt_panel = pygame.Rect(326, 12, 604, 84)
        draw_pixel_panel(surface, alt_panel)
        _draw_outlined_text(
            surface,
            f"第 {engine.current_level}/{TOTAL_LEVELS} 关 · {theme.name}   海拔 {engine.altitude:5.1f}m / 100m",
            19,
            (alt_panel.centerx, 20),
            GOLD_ACCENT,
            midtop=True,
        )
        bar = pygame.Rect(348, 52, 560, 22)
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
            surface.blit(lbl, (mx - lbl.get_width() // 2, bar.bottom + 1))

        # 3. 右上角：积分、用时、10金币槽与当前 BGM 曲名
        right_panel = pygame.Rect(946, 12, 318, 108)
        draw_pixel_panel(surface, right_panel)
        f_md = self.fonts.get(17, bold=True)
        surface.blit(f_md.render(f"积分 {engine.score:05d}  用时 {engine.run_time:4.1f}s", False, OUTLINE_DARK), (960, 20))
        coin_icon = self.atlas.coin_frames[int(engine.time * 7) % len(self.atlas.coin_frames)]
        surface.blit(pygame.transform.scale(coin_icon, (22, 22)), (958, 46))
        surface.blit(f_sm.render(f"金币 {engine.coin_gauge}/{COINS_PER_POWERUP} (总{engine.coins})", False, OUTLINE_DARK), (986, 48))
        cbar = pygame.Rect(960, 72, 286, 15)
        pygame.draw.rect(surface, OUTLINE_DARK, cbar)
        pygame.draw.rect(surface, (82, 64, 48), cbar.inflate(-4, -4))
        cw = int((cbar.w - 4) * (engine.coin_gauge / COINS_PER_POWERUP))
        if cw > 0:
            pygame.draw.rect(surface, COIN_GOLD, (cbar.x + 2, cbar.y + 2, cw, cbar.h - 4))
        bgm_txt = "♪ 静音 (M开)" if engine.sound.muted else f"♪ {engine.sound.current_bgm_name} [N切歌]"
        surface.blit(self.fonts.get(14, bold=True).render(bgm_txt, False, (124, 56, 36)), (960, 92))

        # 4. 顶部事件横幅
        if engine.banner_timer > 0.0 and engine.banner_text:
            bp = pygame.Rect(SCREEN_WIDTH // 2 - 280, 108, 560, 44)
            draw_pixel_panel(surface, bp, fill=(255, 236, 152))
            _draw_outlined_text(surface, engine.banner_text, 20, bp.center, CREAM_WHITE, center=True)

        # 5. 底部紧凑技能/武器 HUD 栏 ([J]火球 | [K]当前武器+状态 | [L]攻击)
        self._draw_combat_bar(surface, engine)

        # 6. 最底行清晰中文操控提示
        hint = "WASD/方向键 移动 | Space/W/↑ 跳跃(二段跳回跳) | S/↓ 下穿 | J 专属技能 | K 拿出/切换武器 | L 武器攻击 | P 暂停 | N 切歌"
        _draw_outlined_text(surface, hint, 14, (18, SCREEN_HEIGHT - 24), CREAM_WHITE)

    def _draw_combat_bar(self, surface: pygame.Surface, engine) -> None:
        p = engine.player
        skill = p.skill_spec
        wspec = WEAPONS[p.equipped_weapon_id]
        bar_rect = pygame.Rect(16, SCREEN_HEIGHT - 84, 668, 52)
        draw_pixel_panel(surface, bar_rect, fill=(248, 238, 208), px=3)
        f_k = self.fonts.get(15, bold=True)

        # [J] 角色专属技能名称、图标与冷却条
        j_ready = p.fireball_cooldown <= 0.0
        j_box = pygame.Rect(26, bar_rect.y + 8, 204, 36)
        pygame.draw.rect(surface, OUTLINE_DARK, j_box, 2)
        pygame.draw.rect(surface, (255, 234, 182) if j_ready else (196, 186, 168), j_box.inflate(-4, -4))
        sk_icon = self.combat_atlas.skill_icons.get(skill.id, pygame.transform.scale(self.combat_atlas.fireball_frames[0], (22, 22)))
        surface.blit(sk_icon, (j_box.x + 6, j_box.y + 7))
        surface.blit(f_k.render(f"[J] {skill.name}", False, OUTLINE_DARK), (j_box.x + 32, j_box.y + 3))
        cd_ratio = 1.0 - min(1.0, p.fireball_cooldown / max(0.05, skill.cooldown))
        pygame.draw.rect(surface, OUTLINE_DARK, (j_box.x + 32, j_box.y + 24, 162, 7))
        pygame.draw.rect(surface, skill.color if j_ready else (142, 134, 124), (j_box.x + 34, j_box.y + 25, int(158 * cd_ratio), 5))

        # [K] 当前角色专属武器 + 已拔出/未拔出状态
        k_box = pygame.Rect(240, bar_rect.y + 8, 294, 36)
        pygame.draw.rect(surface, OUTLINE_DARK, k_box, 2)
        pygame.draw.rect(surface, (255, 242, 174) if p.weapon_drawn else (228, 220, 198), k_box.inflate(-4, -4))
        surface.blit(self.combat_atlas.weapon_icons[wspec.id], (k_box.x + 6, k_box.y + 6))
        status_str = "已拔出" if p.weapon_drawn else "未拔出"
        bag_str = f" ({p.equipped_weapon_idx + 1}/{len(p.weapons)})" if len(p.weapons) > 1 else ""
        surface.blit(f_k.render(f"[K] {wspec.name}{bag_str}", False, OUTLINE_DARK), (k_box.x + 44, k_box.y + 2))
        st_col = (34, 136, 62) if p.weapon_drawn else (156, 78, 42)
        surface.blit(self.fonts.get(13, bold=True).render(f"状态：{status_str} · {wspec.damage}伤害", False, st_col), (k_box.x + 44, k_box.y + 19))

        # [L] 攻击按钮指示
        l_box = pygame.Rect(544, bar_rect.y + 8, 130, 36)
        pygame.draw.rect(surface, OUTLINE_DARK, l_box, 2)
        pygame.draw.rect(surface, wspec.color if p.weapon_drawn else (196, 188, 174), l_box.inflate(-4, -4))
        l_lbl = "[L] 攻击" if p.weapon_drawn else "[L] 先按K"
        surface.blit(f_k.render(l_lbl, False, OUTLINE_DARK), (l_box.x + 18, l_box.y + 9))

    def _draw_active_buff(
        self, surface: pygame.Surface, x: int, y: int, kind: str, label: str, remaining: float, duration: float, color: tuple[int, int, int]
    ) -> None:
        rect = pygame.Rect(x, y, 220, 34)
        draw_pixel_panel(surface, rect, fill=(246, 238, 214), px=2)
        surface.blit(self.atlas.powerups_small[kind], (x + 6, y + 3))
        surface.blit(self.fonts.get(15, bold=True).render(f"{label} {remaining:3.1f}s", False, OUTLINE_DARK), (x + 38, y + 6))
        bar = pygame.Rect(x + 116, y + 10, 94, 14)
        pygame.draw.rect(surface, OUTLINE_DARK, bar)
        w = int((bar.w - 4) * max(0.0, min(1.0, remaining / duration)))
        if w > 0:
            pygame.draw.rect(surface, color, (bar.x + 2, bar.y + 2, w, bar.h - 4))

    def draw_title(self, surface: pygame.Surface, engine) -> None:
        title_box = pygame.Rect(SCREEN_WIDTH // 2 - 440, 58, 880, 152)
        draw_pixel_panel(surface, title_box, fill=(255, 236, 154), px=4)
        _draw_outlined_text(surface, "奶龙独轮车：百米像素攀登", 46, (SCREEN_WIDTH // 2, 106), GOLD_ACCENT, center=True)
        _draw_outlined_text(
            surface,
            "v3.1 专属技能武器与顺畅操控版 · 5角色专属技能/神兵 · 10大主题关卡 · 原创Rage-Synth音轨",
            18,
            (SCREEN_WIDTH // 2, 170),
            CREAM_WHITE,
            center=True,
        )

        for i, spec in enumerate(CHARACTERS):
            cx = SCREEN_WIDTH // 2 - 320 + i * 160
            draw_character_on_wheel(surface, spec, cx, 596, engine.time * 4.5 + i, engine.time + i * 0.4, scale=3)

        menu_items = ("开始冒险 (10关可选)", "荣誉排行榜", "退出游戏")
        for idx, label in enumerate(menu_items):
            selected = idx == engine.menu_index
            btn = pygame.Rect(SCREEN_WIDTH // 2 - 185, 252 + idx * 70, 370, 54)
            draw_pixel_panel(surface, btn, fill=GOLD_ACCENT if selected else CREAM_PANEL, px=3)
            prefix, suffix = (">> ", " <<") if selected else ("   ", "   ")
            _draw_outlined_text(
                surface, f"{prefix}{label}{suffix}", 24, btn.center,
                CREAM_WHITE if selected else OUTLINE_DARK,
                OUTLINE_DARK if selected else (255, 252, 240), center=True,
            )

        _draw_outlined_text(
            surface,
            "WASD/方向键 移动 | Space/W/↑ 跳跃 | J 专属技能 | K 拿出/切换武器 | L 武器攻击 | N 切歌 | M 静音",
            17,
            (SCREEN_WIDTH // 2, 666),
            CREAM_WHITE,
            center=True,
        )

    def draw_char_select(self, surface: pygame.Surface, engine) -> None:
        header = pygame.Rect(SCREEN_WIDTH // 2 - 400, 18, 800, 56)
        draw_pixel_panel(surface, header, fill=(255, 236, 154))
        _draw_outlined_text(surface, "选择你的像素伙伴（含专属技能与武器）与 起始关卡", 27, header.center, GOLD_ACCENT, center=True)

        card_w, card_h, gap = 228, 312, 16
        start_x = (SCREEN_WIDTH - (card_w * 5 + gap * 4)) // 2
        f_kit = self.fonts.get(13, bold=True)
        f_sub = self.fonts.get(12, bold=False)
        for idx, spec in enumerate(CHARACTERS):
            selected = idx == engine.selected_char_index
            skill = SKILLS[spec.skill_id]
            starter = WEAPONS[spec.starter_weapon_id]
            upgraded = WEAPONS[spec.upgraded_weapon_id]
            rect = pygame.Rect(start_x + idx * (card_w + gap), 86, card_w, card_h)
            draw_pixel_panel(
                surface, rect,
                fill=(255, 244, 182) if selected else CREAM_PANEL,
                border=(220, 118, 22) if selected else OUTLINE_DARK,
                px=4 if selected else 3,
            )
            if selected:
                _draw_outlined_text(surface, "★ 当前选择 ★", 14, (rect.centerx, rect.y + 8), GOLD_ACCENT, midtop=True)
            draw_character_on_wheel(
                surface, spec, rect.centerx, rect.y + 174,
                engine.time * (7.0 if selected else 3.2), engine.time + idx * 0.5,
                scale=4 if selected else 3, mood="happy" if selected else "normal",
            )
            _draw_outlined_text(surface, spec.name, 22, (rect.centerx, rect.y + 200), GOLD_ACCENT if selected else CREAM_WHITE, center=True)

            s_j = f_kit.render(f"[J] {skill.name}", False, (166, 62, 22))
            surface.blit(s_j, (rect.centerx - s_j.get_width() // 2, rect.y + 224))
            s_w1 = f_sub.render(f"[K] 初始：{starter.name}", False, OUTLINE_DARK)
            surface.blit(s_w1, (rect.centerx - s_w1.get_width() // 2, rect.y + 247))
            s_w2 = f_kit.render(f"?砖升级：{upgraded.name}", False, (36, 108, 152))
            surface.blit(s_w2, (rect.centerx - s_w2.get_width() // 2, rect.y + 267))
            short_sub = spec.subtitle.split("，")[0]
            s_desc = f_sub.render(short_sub, False, (108, 78, 56))
            surface.blit(s_desc, (rect.centerx - s_desc.get_width() // 2, rect.y + 289))

        # 当前选中角色的专属技能与武器详情条
        cur_char = CHARACTERS[engine.selected_char_index % len(CHARACTERS)]
        cur_skill = SKILLS[cur_char.skill_id]
        cur_w1 = WEAPONS[cur_char.starter_weapon_id]
        cur_w2 = WEAPONS[cur_char.upgraded_weapon_id]
        kit_panel = pygame.Rect(SCREEN_WIDTH // 2 - 560, 408, 1120, 64)
        draw_pixel_panel(surface, kit_panel, fill=(255, 248, 220), px=3)
        f_det = self.fonts.get(16, bold=True)
        line1 = f_det.render(
            f"【{cur_char.name} 专属技能 [J] {cur_skill.name}】 {cur_skill.short_desc}（伤害 {cur_skill.damage} · 冷却 {cur_skill.cooldown:.2f}s）",
            False,
            (168, 54, 24),
        )
        line2 = f_det.render(
            f"【专属武器 [K/L]】 初始：{cur_w1.name}（{cur_w1.damage}伤）  →  ?砖掉落升级：{cur_w2.name}（{cur_w2.damage}伤）",
            False,
            OUTLINE_DARK,
        )
        surface.blit(line1, (kit_panel.centerx - line1.get_width() // 2, kit_panel.y + 10))
        surface.blit(line2, (kit_panel.centerx - line2.get_width() // 2, kit_panel.y + 35))

        # 底部：1~10 关选择栏 + 操控说明
        lvl_panel = pygame.Rect(SCREEN_WIDTH // 2 - 470, 482, 940, 136)
        draw_pixel_panel(surface, lvl_panel, fill=(255, 244, 204), px=3)
        th = get_level_theme(engine.selected_level)
        _draw_outlined_text(
            surface,
            f"◄  起始关卡：第 {th.level_num}/{TOTAL_LEVELS} 关 · {th.name}  ►",
            24,
            (lvl_panel.centerx, lvl_panel.y + 26),
            GOLD_ACCENT,
            center=True,
        )
        f_desc = self.fonts.get(16, bold=True)
        desc_s = f_desc.render(f"{th.subtitle}  |  守关小怪：{th.goblin_name}", False, OUTLINE_DARK)
        surface.blit(desc_s, (lvl_panel.centerx - desc_s.get_width() // 2, lvl_panel.y + 52))

        for n in range(1, TOTAL_LEVELS + 1):
            bx = lvl_panel.centerx - 250 + (n - 1) * 50
            by = lvl_panel.y + 82
            cur = n == engine.selected_level
            r = pygame.Rect(bx, by, 42, 28)
            pygame.draw.rect(surface, OUTLINE_DARK, r)
            pygame.draw.rect(surface, GOLD_ACCENT if cur else CREAM_PANEL, r.inflate(-4, -4))
            ns = self.fonts.get(15, bold=True).render(str(n), False, OUTLINE_DARK)
            surface.blit(ns, ns.get_rect(center=r.center))

        _draw_outlined_text(
            surface,
            "←/→ 或 A/D 选角色   ↑/↓/Q/E 或 1~0 选第1~10关   Enter/Space 出发   Esc 返回",
            18,
            (SCREEN_WIDTH // 2, 646),
            CREAM_WHITE,
            center=True,
        )

    def draw_leaderboard(self, surface: pygame.Surface, engine) -> None:
        panel = pygame.Rect(120, 48, SCREEN_WIDTH - 240, SCREEN_HEIGHT - 96)
        draw_pixel_panel(surface, panel, fill=CREAM_PANEL, px=4)
        _draw_outlined_text(surface, "百米像素攀登 · 荣誉排行榜 TOP 10", 34, (SCREEN_WIDTH // 2, 86), GOLD_ACCENT, center=True)

        f_hd = self.fonts.get(19, bold=True)
        headers = ("名次", "角色", "关卡", "最高海拔", "积分", "金币", "用时", "成绩状态")
        cols_x = (152, 224, 314, 404, 528, 636, 720, 824)
        for hx, title in zip(cols_x, headers):
            surface.blit(f_hd.render(title, False, OUTLINE_DARK), (hx, 134))
        pygame.draw.line(surface, OUTLINE_DARK, (148, 166), (SCREEN_WIDTH - 148, 166), 3)

        entries = engine.leaderboard.entries
        f_row = self.fonts.get(18, bold=True)
        if not entries:
            _draw_outlined_text(surface, "暂无攀登记录，快去挑战 10 大主题关卡吧！", 24, (SCREEN_WIDTH // 2, 340), GOLD_ACCENT, center=True)
        else:
            for idx, entry in enumerate(entries[:10], start=1):
                ry = 178 + (idx - 1) * 41
                if idx == 1:
                    pygame.draw.rect(surface, (255, 232, 138), (148, ry - 4, SCREEN_WIDTH - 296, 36))
                elif idx % 2 == 0:
                    pygame.draw.rect(surface, (242, 228, 190), (148, ry - 4, SCREEN_WIDTH - 296, 36))
                if entry.all_cleared:
                    status = "★ 全10关通关"
                elif entry.reached_summit:
                    status = "★ 100m登顶"
                else:
                    status = "攀登挑战"
                row_color = (182, 96, 14) if (entry.all_cleared or entry.reached_summit) else OUTLINE_DARK
                vals = (
                    f"#{idx}", entry.char_name, f"第{entry.level_num}关", f"{entry.altitude:5.1f}m",
                    f"{entry.score}", f"{entry.coins}", f"{entry.elapsed_time:5.1f}s", status,
                )
                for cx, val in zip(cols_x, vals):
                    surface.blit(f_row.render(val, False, row_color), (cx, ry))

        _draw_outlined_text(surface, "按 Esc / Enter 返回", 20, (SCREEN_WIDTH // 2, panel.bottom - 34), CREAM_WHITE, center=True)

    def draw_overlay(self, surface: pygame.Surface, engine) -> None:
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill((20, 16, 28, 148))
        surface.blit(dim, (0, 0))

        box = pygame.Rect(SCREEN_WIDTH // 2 - 350, 126, 700, 464)
        theme = get_level_theme(engine.current_level)
        if engine.state == "PAUSED":
            draw_pixel_panel(surface, box)
            _draw_outlined_text(surface, "游戏已暂停", 40, (box.centerx, box.y + 66), GOLD_ACCENT, center=True)
            _draw_outlined_text(
                surface,
                f"第 {engine.current_level}/{TOTAL_LEVELS} 关 · {theme.name}   海拔 {engine.altitude:.1f}m",
                21,
                (box.centerx, box.y + 146),
                CREAM_WHITE,
                center=True,
            )
            _draw_outlined_text(surface, "P / Esc / Enter 继续攀登", 22, (box.centerx, box.y + 236), CREAM_WHITE, center=True)
            _draw_outlined_text(surface, "R 重开本关    C 换角色/选关    L 排行榜    N 切歌", 19, (box.centerx, box.y + 298), CREAM_WHITE, center=True)
            return

        spec = CHARACTERS[engine.player.char_index]
        if engine.state == "STAGE_CLEAR":
            nxt = get_level_theme(engine.current_level + 1)
            draw_pixel_panel(surface, box, fill=(255, 242, 174), px=4)
            _draw_outlined_text(
                surface,
                f"★ 第 {engine.current_level} 关 过关：{theme.name}！★",
                34,
                (box.centerx, box.y + 54),
                GOLD_ACCENT,
                center=True,
            )
            draw_character_on_wheel(surface, spec, box.centerx, box.y + 188, engine.time * 7.0, engine.time, scale=3, mood="happy")
            f_st = self.fonts.get(20, bold=True)
            lines = [
                f"当前积分：{engine.score} (+500 过关奖励)   金币：{engine.coins} 枚",
                f"累计击败哥布林：{engine.goblins_defeated} 只   累计用时：{engine.run_time:.1f} 秒",
                f"下一关奖励：保留武器与积分，并回复 +2 颗爱心（上限 {MAX_HP}）",
            ]
            for idx, ln in enumerate(lines):
                s = f_st.render(ln, False, OUTLINE_DARK)
                surface.blit(s, (box.centerx - s.get_width() // 2, box.y + 224 + idx * 34))
            _draw_outlined_text(
                surface,
                f"按 Enter / Space 立即进入第 {nxt.level_num} 关：{nxt.name}！",
                22,
                (box.centerx, box.bottom - 76),
                MINT_GREEN,
                center=True,
            )
            _draw_outlined_text(surface, "R 重玩本关    Esc 返回主菜单", 17, (box.centerx, box.bottom - 34), CREAM_WHITE, center=True)
            return

        is_win = engine.state == "VICTORY"
        draw_pixel_panel(surface, box, fill=(255, 240, 168) if is_win else CREAM_PANEL, px=4)
        title = "★ 全 10 关终极通关胜利！★" if is_win else "挑战结束 · 再接再厉"
        _draw_outlined_text(surface, title, 38, (box.centerx, box.y + 52), GOLD_ACCENT if is_win else CORAL_RED, center=True)
        draw_character_on_wheel(surface, spec, box.centerx, box.y + 188, engine.time * 6.0, engine.time, scale=3, mood="happy" if is_win else "hurt")

        if engine.last_is_new_record:
            _draw_outlined_text(surface, "★ 恭喜刷新排行榜第 1 名新纪录！★", 22, (box.centerx, box.y + 216), GOLD_ACCENT, center=True)
        elif engine.last_rank is not None:
            _draw_outlined_text(surface, f"已载入本地排行榜：第 {engine.last_rank} 名！", 21, (box.centerx, box.y + 216), MINT_GREEN, center=True)

        f_stat = self.fonts.get(20, bold=True)
        stats = [
            f"角色：{spec.name}   到达关卡：第 {engine.current_level}/{TOTAL_LEVELS} 关 ({theme.name})",
            f"最高海拔：{engine.altitude:.1f}m / 100m   击败哥布林：{engine.goblins_defeated} 只",
            f"总积分：{engine.score}   金币：{engine.coins} 枚   用时：{engine.run_time:.1f}s   剩余HP：{engine.player.hp}/{MAX_HP}",
        ]
        for idx, line in enumerate(stats):
            s = f_stat.render(line, False, OUTLINE_DARK)
            surface.blit(s, (box.centerx - s.get_width() // 2, box.y + 252 + idx * 34))

        _draw_outlined_text(
            surface,
            "Enter / R 再来一局    C 更换角色/选关    L 查看排行榜    Esc 主菜单",
            18,
            (box.centerx, box.bottom - 38),
            CREAM_WHITE,
            center=True,
        )
