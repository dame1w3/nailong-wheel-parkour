"""五位原创「奶系」圆滚滚可爱小动物角色定义与独轮车程序化卡通绘制。"""

from __future__ import annotations

import math
from dataclasses import dataclass

import pygame

from .config import OUTLINE_DARK, WHEEL_RADIUS


@dataclass(frozen=True)
class CharacterSpec:
    id: str
    name: str
    subtitle: str
    body_color: tuple[int, int, int]
    belly_color: tuple[int, int, int]
    accent_color: tuple[int, int, int]
    cheek_color: tuple[int, int, int]
    wheel_hub_color: tuple[int, int, int]
    trail_color: tuple[int, int, int]


CHARACTERS: tuple[CharacterSpec, ...] = (
    CharacterSpec(
        id="nailong",
        name="奶龙",
        subtitle="金灿灿圆滚滚，冲顶元气小恐龙",
        body_color=(255, 224, 122),
        belly_color=(255, 248, 214),
        accent_color=(244, 174, 72),
        cheek_color=(255, 152, 146),
        wheel_hub_color=(255, 186, 56),
        trail_color=(255, 232, 132),
    ),
    CharacterSpec(
        id="naiwa",
        name="奶蛙",
        subtitle="奶绿大眼萌蛙，弹跳节奏满格",
        body_color=(168, 232, 186),
        belly_color=(242, 255, 244),
        accent_color=(112, 198, 140),
        cheek_color=(255, 158, 178),
        wheel_hub_color=(116, 212, 148),
        trail_color=(178, 242, 196),
    ),
    CharacterSpec(
        id="naimao",
        name="奶猫",
        subtitle="蜜桃奶油小奶猫，灵巧轻盈切轨",
        body_color=(255, 238, 222),
        belly_color=(255, 250, 244),
        accent_color=(248, 188, 138),
        cheek_color=(255, 162, 162),
        wheel_hub_color=(255, 176, 128),
        trail_color=(255, 224, 196),
    ),
    CharacterSpec(
        id="naitu",
        name="奶兔",
        subtitle="雪粉长耳小奶兔，随风轻功跃迁",
        body_color=(255, 232, 242),
        belly_color=(255, 248, 252),
        accent_color=(246, 172, 202),
        cheek_color=(255, 148, 180),
        wheel_hub_color=(244, 152, 194),
        trail_color=(255, 212, 232),
    ),
    CharacterSpec(
        id="naixiong",
        name="奶熊",
        subtitle="焦糖奶茶小胖熊，围巾迎风冲刺",
        body_color=(232, 192, 152),
        belly_color=(255, 242, 224),
        accent_color=(228, 108, 108),  # 草莓奶油围巾色
        cheek_color=(248, 152, 142),
        wheel_hub_color=(214, 152, 98),
        trail_color=(246, 216, 178),
    ),
)


def get_character_by_id(char_id: str) -> CharacterSpec:
    for c in CHARACTERS:
        if c.id == char_id:
            return c
    return CHARACTERS[0]


def _draw_wheel(
    surface: pygame.Surface,
    cx: float,
    cy: float,
    radius: float,
    wheel_angle: float,
    hub_color: tuple[int, int, int],
) -> None:
    """绘制带有旋转辐条、轮胎花纹与车叉踏板的独轮车轮。"""
    ix, iy = int(cx), int(cy)
    r = int(radius)

    # 外胎底色与深色轮廓
    pygame.draw.circle(surface, (66, 62, 72), (ix, iy), r)
    pygame.draw.circle(surface, OUTLINE_DARK, (ix, iy), r, 3)

    # 旋转轮胎花纹刻度
    tread_count = 10
    for i in range(tread_count):
        ang = wheel_angle + (2.0 * math.pi * i / tread_count)
        tx = cx + math.cos(ang) * (r - 2)
        ty = cy + math.sin(ang) * (r - 2)
        pygame.draw.circle(surface, (112, 108, 120), (int(tx), int(ty)), 2)

    # 内轮圈
    inner_r = max(6, int(r * 0.68))
    pygame.draw.circle(surface, (248, 244, 234), (ix, iy), inner_r)
    pygame.draw.circle(surface, OUTLINE_DARK, (ix, iy), inner_r, 2)

    # 6 根旋转辐条
    for i in range(6):
        ang = wheel_angle + (math.pi * i / 3.0)
        ex = cx + math.cos(ang) * (inner_r - 2)
        ey = cy + math.sin(ang) * (inner_r - 2)
        pygame.draw.line(surface, (152, 146, 138), (ix, iy), (int(ex), int(ey)), 2)

    # 彩色轮毂中心
    hub_r = max(5, int(r * 0.30))
    pygame.draw.circle(surface, hub_color, (ix, iy), hub_r)
    pygame.draw.circle(surface, OUTLINE_DARK, (ix, iy), hub_r, 2)
    pygame.draw.circle(surface, (255, 255, 255), (ix - 2, iy - 2), max(1, hub_r // 3))

    # 独轮车立叉与旋转小踏板
    fork_top_y = iy - r - 6
    pygame.draw.line(surface, (110, 102, 108), (ix, iy), (ix, fork_top_y), 4)
    pygame.draw.line(surface, (230, 224, 214), (ix, iy), (ix, fork_top_y), 2)
    pedal_x = cx + math.cos(wheel_angle) * (r * 0.42)
    pedal_y = cy + math.sin(wheel_angle) * (r * 0.42)
    pygame.draw.line(surface, OUTLINE_DARK, (ix, iy), (int(pedal_x), int(pedal_y)), 3)
    pygame.draw.rect(
        surface,
        hub_color,
        (int(pedal_x) - 5, int(pedal_y) - 3, 10, 6),
        border_radius=2,
    )
    pygame.draw.rect(
        surface,
        OUTLINE_DARK,
        (int(pedal_x) - 5, int(pedal_y) - 3, 10, 6),
        1,
        border_radius=2,
    )


def _draw_cute_face(
    surf: pygame.Surface,
    fx: float,
    fy: float,
    spec: CharacterSpec,
    anim_time: float,
    mood: str = "normal",
    cat_mouth: bool = False,
) -> None:
    """绘制奶系小动物的表情（眨眼、红扑扑脸颊、元气微笑/惊喜/受伤）。"""
    blink = (anim_time % 3.6) > 3.46 and mood == "normal"

    # 脸颊红晕
    pygame.draw.ellipse(surf, spec.cheek_color, (int(fx - 13), int(fy + 3), 10, 6))
    pygame.draw.ellipse(surf, spec.cheek_color, (int(fx + 10), int(fy + 3), 10, 6))

    # 眼睛（朝向右侧跑酷方向，右眼略靠前）
    left_eye = (int(fx - 4), int(fy - 2))
    right_eye = (int(fx + 10), int(fy - 2))

    if mood == "hurt":
        for ex, ey in (left_eye, right_eye):
            pygame.draw.line(surf, OUTLINE_DARK, (ex - 4, ey - 3), (ex + 4, ey + 3), 2)
            pygame.draw.line(surf, OUTLINE_DARK, (ex - 4, ey + 3), (ex + 4, ey - 3), 2)
    elif mood == "happy":
        for ex, ey in (left_eye, right_eye):
            pygame.draw.arc(surf, OUTLINE_DARK, (ex - 5, ey - 4, 10, 8), 0.1, math.pi - 0.1, 2)
    elif blink:
        for ex, ey in (left_eye, right_eye):
            pygame.draw.line(surf, OUTLINE_DARK, (ex - 4, ey), (ex + 4, ey), 2)
    else:
        for ex, ey in (left_eye, right_eye):
            pygame.draw.circle(surf, OUTLINE_DARK, (ex, ey), 4)
            pygame.draw.circle(surf, (255, 255, 255), (ex + 1, ey - 1), 2)

    # 嘴巴
    mx, my = int(fx + 4), int(fy + 5)
    if mood == "hurt":
        pygame.draw.circle(surf, (226, 98, 108), (mx, my + 1), 4)
        pygame.draw.circle(surf, OUTLINE_DARK, (mx, my + 1), 4, 1)
    elif cat_mouth:
        pygame.draw.arc(surf, OUTLINE_DARK, (mx - 6, my - 3, 6, 6), math.pi, 2 * math.pi, 2)
        pygame.draw.arc(surf, OUTLINE_DARK, (mx, my - 3, 6, 6), math.pi, 2 * math.pi, 2)
    else:
        pygame.draw.arc(surf, OUTLINE_DARK, (mx - 5, my - 3, 10, 7), math.pi + 0.2, 2 * math.pi - 0.2, 2)


def draw_character_on_wheel(
    surface: pygame.Surface,
    spec: CharacterSpec,
    x: float,
    ground_y: float,
    wheel_angle: float,
    anim_time: float,
    *,
    scale: float = 1.0,
    tilt_deg: float = 0.0,
    squash_x: float = 1.0,
    squash_y: float = 1.0,
    mood: str = "normal",
    invuln_blink: bool = False,
) -> None:
    """在指定路面接地点 (x, ground_y) 绘制骑乘独轮车的奶系角色。"""
    if invuln_blink and int(anim_time * 18) % 2 == 0:
        # 无敌闪烁半透明提示
        pass

    # 创建局部离屏画布，便于整体做前倾/后仰旋转与挤压拉伸形变
    canvas_w = int(148 * scale)
    canvas_h = int(156 * scale)
    local = pygame.Surface((canvas_w, canvas_h), pygame.SRCALPHA)

    # 基准坐标系（逻辑尺寸 148x156，按 scale 缩放绘制）
    s = scale
    cx = 74.0 * s
    wheel_r = WHEEL_RADIUS * s
    wheel_cy = canvas_h - wheel_r - 6.0 * s

    # 先画独轮车轮子
    _draw_wheel(local, cx, wheel_cy, wheel_r, wheel_angle, spec.wheel_hub_color)

    # 骑行轻微上下律动
    bob = math.sin(wheel_angle * 2.0) * 2.2 * s
    # 角色躯干中心（稳稳站在车座上方）
    body_cx = cx + 1.0 * s
    body_cy = wheel_cy - wheel_r - 22.0 * s + bob

    # 辅助缩放函数
    def pt(dx: float, dy: float) -> tuple[int, int]:
        return (int(body_cx + dx * s), int(body_cy + dy * s))

    def rect(dx: float, dy: float, w: float, h: float) -> pygame.Rect:
        return pygame.Rect(int(body_cx + dx * s), int(body_cy + dy * s), int(w * s), int(h * s))

    wag = math.sin(anim_time * 9.0) * 6.0

    # --- 1. 尾巴 / 围巾后摆（画在身体后方） ---
    if spec.id == "nailong":
        # 奶龙圆润摇摆小尾巴 + 橘黄背鳍小尖刺
        tail_pts = [
            pt(-18, 6),
            pt(-36, 12 + wag * 0.7),
            pt(-44, 2 + wag),
            pt(-32, -4 + wag * 0.4),
            pt(-16, -4),
        ]
        pygame.draw.polygon(local, spec.body_color, tail_pts)
        pygame.draw.polygon(local, OUTLINE_DARK, tail_pts, max(1, int(2.5 * s)))
        # 背部可爱小背刺
        for sx, sy in ((-22, -8), (-28, 1)):
            spike = [pt(sx, sy), pt(sx - 6, sy - 6), pt(sx + 2, sy - 5)]
            pygame.draw.polygon(local, spec.accent_color, spike)
            pygame.draw.polygon(local, OUTLINE_DARK, spike, max(1, int(1.8 * s)))
    elif spec.id == "naimao":
        # 奶猫卷翘小尾巴
        tail_pts = [
            pt(-17, 10),
            pt(-30, 6 + wag * 0.5),
            pt(-37, -8 + wag),
            pt(-32, -16 + wag),
        ]
        pygame.draw.lines(local, OUTLINE_DARK, False, tail_pts, max(3, int(9 * s)))
        pygame.draw.lines(local, spec.accent_color, False, tail_pts, max(2, int(5 * s)))
    elif spec.id == "naitu":
        # 奶兔毛茸茸棉花球尾巴
        pygame.draw.circle(local, (255, 255, 255), pt(-22, 10 + wag * 0.25), int(9 * s))
        pygame.draw.circle(local, OUTLINE_DARK, pt(-22, 10 + wag * 0.25), int(9 * s), max(1, int(2 * s)))
    elif spec.id == "naixiong":
        # 奶熊飘动草莓围巾尾
        scarf_tail = [
            pt(-14, -6),
            pt(-36, -4 + wag * 0.8),
            pt(-40, 6 + wag * 0.8),
            pt(-16, 2),
        ]
        pygame.draw.polygon(local, spec.accent_color, scarf_tail)
        pygame.draw.polygon(local, OUTLINE_DARK, scarf_tail, max(1, int(2 * s)))

    # --- 2. 圆滚滚胖嘟嘟主体身体 ---
    body_rect = rect(-23, -18, 46, 44)
    pygame.draw.ellipse(local, spec.body_color, body_rect)
    pygame.draw.ellipse(local, OUTLINE_DARK, body_rect, max(2, int(2.5 * s)))

    # 软糯奶油小肚皮
    belly_rect = rect(-11, -3, 28, 25)
    pygame.draw.ellipse(local, spec.belly_color, belly_rect)

    # 奶猫额头/背部的杏色奶斑
    if spec.id == "naimao":
        pygame.draw.ellipse(local, spec.accent_color, rect(-20, -10, 14, 14))

    # --- 3. 脚丫（踩向车叉）与小短手 ---
    foot_l = rect(-10, 21, 11, 8)
    foot_r = rect(2, 22, 11, 8)
    for fr in (foot_l, foot_r):
        pygame.draw.ellipse(local, spec.body_color, fr)
        pygame.draw.ellipse(local, OUTLINE_DARK, fr, max(1, int(2 * s)))

    # 向前伸出的平衡小手
    arm_wave = math.sin(anim_time * 8.0) * 3.0
    arm_rect = rect(14, -2 + arm_wave * 0.4, 13, 9)
    pygame.draw.ellipse(local, spec.body_color, arm_rect)
    pygame.draw.ellipse(local, OUTLINE_DARK, arm_rect, max(1, int(2 * s)))

    # --- 4. 头部与角色特征耳/角/眼 ---
    head_cy_off = -26.0
    head_rect = rect(-22, head_cy_off - 18, 46, 38)

    if spec.id == "nailong":
        # 奶龙头顶两只迷你圆钝奶油小角
        for hx in (-8, 6):
            horn = [pt(hx, head_cy_off - 15), pt(hx + 3, head_cy_off - 26), pt(hx + 9, head_cy_off - 15)]
            pygame.draw.polygon(local, spec.accent_color, horn)
            pygame.draw.polygon(local, OUTLINE_DARK, horn, max(1, int(2 * s)))
        pygame.draw.ellipse(local, spec.body_color, head_rect)
        pygame.draw.ellipse(local, OUTLINE_DARK, head_rect, max(2, int(2.5 * s)))
        # 圆润小鼻孔点缀
        pygame.draw.circle(local, OUTLINE_DARK, pt(13, head_cy_off - 1), max(1, int(1.5 * s)))
        _draw_cute_face(local, body_cx + 3 * s, body_cy + head_cy_off * s, spec, anim_time, mood)

    elif spec.id == "naiwa":
        # 奶蛙圆润宽头 + 头顶一对标志性大圆眼包
        pygame.draw.ellipse(local, spec.body_color, rect(-24, head_cy_off - 14, 48, 34))
        pygame.draw.ellipse(local, OUTLINE_DARK, rect(-24, head_cy_off - 14, 48, 34), max(2, int(2.5 * s)))
        for ex in (-7, 11):
            eye_bump = pt(ex, head_cy_off - 15)
            pygame.draw.circle(local, spec.body_color, eye_bump, int(10 * s))
            pygame.draw.circle(local, OUTLINE_DARK, eye_bump, int(10 * s), max(1, int(2.5 * s)))
            pygame.draw.circle(local, (255, 255, 255), eye_bump, int(7 * s))
            if mood == "hurt":
                pygame.draw.line(local, OUTLINE_DARK, (eye_bump[0] - 4, eye_bump[1] - 3), (eye_bump[0] + 4, eye_bump[1] + 3), 2)
                pygame.draw.line(local, OUTLINE_DARK, (eye_bump[0] - 4, eye_bump[1] + 3), (eye_bump[0] + 4, eye_bump[1] - 3), 2)
            elif mood == "happy":
                pygame.draw.arc(local, OUTLINE_DARK, (eye_bump[0] - 5, eye_bump[1] - 3, 10, 8), 0.1, math.pi - 0.1, 2)
            else:
                pygame.draw.circle(local, OUTLINE_DARK, (eye_bump[0] + 1, eye_bump[1]), max(2, int(4 * s)))
                pygame.draw.circle(local, (255, 255, 255), (eye_bump[0] + 2, eye_bump[1] - 2), max(1, int(1.8 * s)))
        # 脸颊与宽微笑
        pygame.draw.ellipse(local, spec.cheek_color, rect(-15, head_cy_off + 2, 10, 6))
        pygame.draw.ellipse(local, spec.cheek_color, rect(11, head_cy_off + 2, 10, 6))
        pygame.draw.arc(
            local,
            OUTLINE_DARK,
            rect(-4, head_cy_off - 1, 16, 10),
            math.pi + 0.15,
            2 * math.pi - 0.15,
            max(1, int(2.2 * s)),
        )

    elif spec.id == "naimao":
        # 奶猫尖尖猫耳（带粉色内耳）
        for ex, lean in ((-14, -4), (8, 5)):
            ear = [pt(ex, head_cy_off - 12), pt(ex + lean, head_cy_off - 29), pt(ex + 12, head_cy_off - 14)]
            inner = [pt(ex + 3, head_cy_off - 14), pt(ex + lean + 1, head_cy_off - 23), pt(ex + 9, head_cy_off - 15)]
            pygame.draw.polygon(local, spec.body_color, ear)
            pygame.draw.polygon(local, spec.cheek_color, inner)
            pygame.draw.polygon(local, OUTLINE_DARK, ear, max(1, int(2.2 * s)))
        pygame.draw.ellipse(local, spec.body_color, head_rect)
        pygame.draw.ellipse(local, OUTLINE_DARK, head_rect, max(2, int(2.5 * s)))
        # 额头三道可爱小奶斑
        for ox in (-3, 2, 7):
            pygame.draw.line(local, spec.accent_color, pt(ox, head_cy_off - 16), pt(ox, head_cy_off - 10), max(1, int(2.5 * s)))
        # 左右小胡须
        for wy in (-1, 4):
            pygame.draw.line(local, OUTLINE_DARK, pt(-14, head_cy_off + wy), pt(-25, head_cy_off + wy - 1), 1)
            pygame.draw.line(local, OUTLINE_DARK, pt(18, head_cy_off + wy), pt(28, head_cy_off + wy - 1), 1)
        _draw_cute_face(local, body_cx + 3 * s, body_cy + head_cy_off * s, spec, anim_time, mood, cat_mouth=True)

    elif spec.id == "naitu":
        # 奶兔高高弹性长耳朵（随动作轻摆）
        ear_sway = math.sin(anim_time * 7.5) * 3.5
        for ex, sway in ((-10, -ear_sway), (4, ear_sway * 0.8)):
            ear_rect = rect(ex - 5, head_cy_off - 42 + sway * 0.4, 12, 30)
            inner_rect = rect(ex - 2, head_cy_off - 37 + sway * 0.4, 6, 21)
            pygame.draw.ellipse(local, spec.body_color, ear_rect)
            pygame.draw.ellipse(local, spec.accent_color, inner_rect)
            pygame.draw.ellipse(local, OUTLINE_DARK, ear_rect, max(1, int(2.2 * s)))
        pygame.draw.ellipse(local, spec.body_color, head_rect)
        pygame.draw.ellipse(local, OUTLINE_DARK, head_rect, max(2, int(2.5 * s)))
        # 粉色小兔鼻
        pygame.draw.circle(local, spec.accent_color, pt(7, head_cy_off + 2), max(2, int(2.5 * s)))
        _draw_cute_face(local, body_cx + 3 * s, body_cy + head_cy_off * s, spec, anim_time, mood, cat_mouth=True)

    elif spec.id == "naixiong":
        # 奶熊圆润熊耳朵
        for ex in (-15, 13):
            ep = pt(ex, head_cy_off - 14)
            pygame.draw.circle(local, spec.body_color, ep, int(9 * s))
            pygame.draw.circle(local, spec.belly_color, ep, int(5 * s))
            pygame.draw.circle(local, OUTLINE_DARK, ep, int(9 * s), max(1, int(2.2 * s)))
        pygame.draw.ellipse(local, spec.body_color, head_rect)
        pygame.draw.ellipse(local, OUTLINE_DARK, head_rect, max(2, int(2.5 * s)))
        # 奶白色小熊口鼻区
        pygame.draw.ellipse(local, spec.belly_color, rect(-2, head_cy_off - 2, 18, 13))
        pygame.draw.circle(local, OUTLINE_DARK, pt(7, head_cy_off + 1), max(2, int(2.6 * s)))
        # 脖子上的草莓奶油围巾领
        scarf_rect = rect(-17, -13, 36, 10)
        pygame.draw.rect(local, spec.accent_color, scarf_rect, border_radius=max(2, int(5 * s)))
        pygame.draw.rect(local, OUTLINE_DARK, scarf_rect, max(1, int(2 * s)), border_radius=max(2, int(5 * s)))
        _draw_cute_face(local, body_cx + 3 * s, body_cy + head_cy_off * s, spec, anim_time, mood)

    # 无敌闪烁时降低不透明度
    if invuln_blink and int(anim_time * 18) % 2 == 0:
        local.set_alpha(125)

    # 挤压与拉伸形变（以车轮底部为锚点）
    if abs(squash_x - 1.0) > 0.01 or abs(squash_y - 1.0) > 0.01:
        nw = max(16, int(canvas_w * squash_x))
        nh = max(16, int(canvas_h * squash_y))
        local = pygame.transform.smoothscale(local, (nw, nh))

    # 加速前倾 / 刹车后仰旋转
    if abs(tilt_deg) > 0.3:
        local = pygame.transform.rotate(local, -tilt_deg)

    # 将底部中心精准对齐到路面接地点 (x, ground_y)
    dst = local.get_rect(midbottom=(int(x), int(ground_y + 4 * scale)))
    surface.blit(local, dst)
