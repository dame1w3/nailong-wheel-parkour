"""五位复古像素风「奶系」萌宠角色（复刻参考黄鼠头像像素美学）与像素独轮车动画。"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import pygame

from .config import OUTLINE_DARK, PIXEL_SCALE
from .pixel_art import render_grid


@dataclass(frozen=True)
class CharacterSpec:
    id: str
    name: str
    subtitle: str
    body_color: tuple[int, int, int]
    shade_color: tuple[int, int, int]
    belly_color: tuple[int, int, int]
    accent_color: tuple[int, int, int]
    ear_inner_color: tuple[int, int, int]
    eye_ring_color: tuple[int, int, int]
    nose_color: tuple[int, int, int]
    wheel_hub_color: tuple[int, int, int]
    trail_color: tuple[int, int, int]
    skill_id: str
    starter_weapon_id: str
    upgraded_weapon_id: str


CHARACTERS: tuple[CharacterSpec, ...] = (
    CharacterSpec(
        id="naishu",
        name="奶鼠",
        subtitle="圆耳黄油像素鼠，招牌招手冲顶",
        body_color=(255, 216, 74),       # #FFD84A 参考头像暖黄
        shade_color=(229, 169, 36),      # #E5A924 金黄暗部
        belly_color=(255, 241, 184),     # #FFF1B8 奶白圆肚皮
        accent_color=(217, 158, 106),    # #D99E6A 耳廓暖边
        ear_inner_color=(234, 191, 160), # #EABFA0 柔桃内耳
        eye_ring_color=(115, 153, 100),  # #739964 鼠尾草绿眼环
        nose_color=(242, 181, 167),      # #F2B5A7 粉嫩小鼻头
        wheel_hub_color=(255, 186, 56),
        trail_color=(255, 228, 104),
        skill_id="cheese_ball",
        starter_weapon_id="cheese_dagger",
        upgraded_weapon_id="golden_cheese_blade",
    ),
    CharacterSpec(
        id="naiwa",
        name="奶蛙",
        subtitle="薄荷大眼像素蛙，高弹二段跳高手",
        body_color=(110, 224, 150),
        shade_color=(68, 178, 112),
        belly_color=(234, 255, 218),
        accent_color=(255, 146, 168),    # 粉扑扑像素腮红
        ear_inner_color=(162, 242, 184),
        eye_ring_color=(244, 198, 72),
        nose_color=(255, 158, 176),
        wheel_hub_color=(86, 212, 134),
        trail_color=(152, 244, 182),
        skill_id="tidal_bubbles",
        starter_weapon_id="lotus_whip",
        upgraded_weapon_id="jade_trident",
    ),
    CharacterSpec(
        id="nailong",
        name="奶龙",
        subtitle="奶油小角像素龙，背刺摇尾勇闯关",
        body_color=(255, 224, 96),
        shade_color=(228, 172, 42),
        belly_color=(255, 245, 200),
        accent_color=(242, 140, 44),     # 小橘角与背刺
        ear_inner_color=(255, 192, 92),
        eye_ring_color=(102, 166, 122),
        nose_color=(242, 158, 128),
        wheel_hub_color=(246, 158, 52),
        trail_color=(255, 216, 106),
        skill_id="dragon_fireball",
        starter_weapon_id="dragonbone_broadsword",
        upgraded_weapon_id="flame_dragon_greatsword",
    ),
    CharacterSpec(
        id="naimao",
        name="奶猫",
        subtitle="蜜桃奶油像素猫，尖耳翘尾灵巧跃",
        body_color=(255, 196, 150),
        shade_color=(228, 152, 102),
        belly_color=(255, 243, 228),
        accent_color=(218, 128, 78),     # 额头虎斑与卷尾
        ear_inner_color=(246, 164, 178),
        eye_ring_color=(98, 178, 196),
        nose_color=(242, 138, 152),
        wheel_hub_color=(248, 152, 108),
        trail_color=(255, 214, 178),
        skill_id="star_shuriken",
        starter_weapon_id="cat_claw_daggers",
        upgraded_weapon_id="moonlight_twin_scythes",
    ),
    CharacterSpec(
        id="naitu",
        name="奶兔",
        subtitle="雪粉长耳像素兔，棉花圆尾轻盈攀",
        body_color=(255, 226, 238),
        shade_color=(232, 180, 202),
        belly_color=(255, 249, 252),
        accent_color=(255, 255, 255),    # 蓬松雪白圆尾
        ear_inner_color=(244, 143, 177),
        eye_ring_color=(214, 118, 164),
        nose_color=(242, 126, 162),
        wheel_hub_color=(244, 138, 184),
        trail_color=(255, 206, 226),
        skill_id="frost_carrot",
        starter_weapon_id="carrot_mallet",
        upgraded_weapon_id="starfrost_carrot_hammer",
    ),
)


def get_character_by_id(char_id: str) -> CharacterSpec:
    for c in CHARACTERS:
        if c.id == char_id:
            return c
    return CHARACTERS[0]


# 像素色码图例：
# O = #2B1B0E 深棕轮廓  y = 主体色  s = 暗部阴影  b = 奶白肚皮  a = 点缀色
# i = 内耳粉/桃         g = 眼环色  k = 瞳孔黑    w = 高光白    p = 鼻头/腮红
# --- 1. 奶鼠（忠实还原参考黄鼠像素头像：大圆耳+招手+绿环眼+圆肚皮+卷尾） ---
_GRID_NAISHU_0 = (
    "..OOOOO......OOOOO....",
    ".OyyyyyO....OyyyyyO...",
    "OyyiiiyyOOOOyyiiiyyO..",
    "OyiiiiiyyyyyyyiiiiiyO.",
    "OyiiiaiOyyyyyOiaiiiyO.",
    ".OyyaiOyyyyyyyOiaiyO..",
    "..OOOOyggyyyggyOOOO...",
    ".OO..OygwOyygwOyO.....",
    "OyyO.OykkOyykkOyO.....",
    "OyyO.OygOypOyggOyO....",
    ".OyOOyyyyOOOyyyyyO....",
    "..OyyyysyyyyysyyyO....",
    "...OyybbbbbbbyyyyO..OO",
    "...OybbbbbbbbbyyyO.OyO",
    "...OybbbbbbbbbyOsO.OyO",
    "...OysbbbbbbbsyyO.OysO",
    "....OysbbbbbsyyyOOysO.",
    "....OyysssssyyyyyysO..",
    ".....OyyyO.OyyyOOO....",
    ".....OysyO.OysyO......",
    ".....OOOOO.OOOOO......",
)

_GRID_NAISHU_1 = (
    "..OOOOO......OOOOO....",
    ".OyyyyyO....OyyyyyO...",
    "OyyiiiyyOOOOyyiiiyyO..",
    "OyiiiiiyyyyyyyiiiiiyO.",
    "OyiiiaiOyyyyyOiaiiiyO.",
    ".OyyaiOyyyyyyyOiaiyO..",
    "..OOOOyggyyyggyOOOO...",
    "OO...OygwOyygwOyO.....",
    "OyyO.OykkOyykkOyO.....",
    ".OyyOOygOypOyggOyO....",
    "..OyyyyyyOOOyyyyyO....",
    "...OyyysyyyyysyyyO.OO.",
    "...OyybbbbbbbyyyyOOyO.",
    "...OybbbbbbbbbyyyOysO.",
    "...OybbbbbbbbbyOsOysO.",
    "...OysbbbbbbbsyyyyOO..",
    "....OysbbbbbsyyyyyO...",
    "....OyysssssyyyyyO....",
    ".....OyyyO.OyyyO......",
    "....OysyO...OysyO.....",
    "....OOOO.....OOOO.....",
)

# --- 2. 奶蛙（头顶大圆眼包+薄荷绿胖身+奶油肚+粉腮红） ---
_GRID_NAIWA_0 = (
    "......................",
    "......................",
    "....OOOO....OOOO......",
    "...OyyyyO..OyyyyO.....",
    "..OygwOyyOOyygwOyO....",
    "..OykkOyyyyyykkOyO....",
    "..OygOyyyyyyyyggOyO...",
    ".OOyyyyyyyyyyyyyyO....",
    "OyyOyaayyyyyyyyaayO...",
    "OyyOyyyOOOOOOOyyyyO...",
    ".OyOOyyyyyyyyyyyyO....",
    "..OyyybbbbbbbyyyyO....",
    "...OybbbbbbbbbyyyO....",
    "...OybbbbbbbbbyyyO....",
    "...OybbbbbbbbbyyyO....",
    "...OysbbbbbbbsyyO.....",
    "....OysbbbbbsyyyO.....",
    "....OyysssssyyyyO.....",
    ".....OyyyO.OyyyO......",
    ".....OysyO.OysyO......",
    ".....OOOOO.OOOOO......",
)

_GRID_NAIWA_1 = (
    "......................",
    "....OOOO....OOOO......",
    "...OyyyyO..OyyyyO.....",
    "..OygwOyyOOyygwOyO....",
    "..OykkOyyyyyykkOyO....",
    "..OygOyyyyyyyyggOyO...",
    "OO.OyyyyyyyyyyyyyO....",
    "OyyOyaayyyyyyyyaayO...",
    ".OyyOyyOOOOOOOyyyyO...",
    "..OyyyyyyyyyyyyyyO....",
    "...OyybbbbbbbyyyyO....",
    "...OybbbbbbbbbyyyO....",
    "...OybbbbbbbbbyyyO....",
    "...OybbbbbbbbbyyyO....",
    "...OysbbbbbbbsyyO.....",
    "....OysbbbbbsyyyO.....",
    "....OyysssssyyyyO.....",
    ".....OyyyO.OyyyO......",
    "....OysyO...OysyO.....",
    "....OOOO.....OOOO.....",
    "......................",
)

# --- 3. 奶龙（双橘色小角+可爱背刺+粗尾巴+奶油圆肚） ---
_GRID_NAILONG_0 = (
    "......................",
    ".....OO......OO.......",
    "....OaaO....OaaO......",
    "....OaaOOOOOOaaO......",
    "...OyyyyyyyyyyyyO.....",
    "..OyyyyyyyyyyyyyyO....",
    "..OyyggyyyyyyggyyO....",
    ".OOygwOyyyyyygwOyO....",
    "OyyOykkOyyyyykkOyO....",
    "OyyOygOyypOyyggOyO....",
    ".OyOOyyyyOOOyyyyyOO...",
    "..OyyyyyyyyyyyyyyOaO..",
    "...OyybbbbbbbyyyyOO...",
    "...OybbbbbbbbbyyyOaO..",
    "...OybbbbbbbbbyyyOO...",
    "...OysbbbbbbbsyyyyOO..",
    "....OysbbbbbsyyyyyyO..",
    "....OyysssssyyyyyysO..",
    ".....OyyyO.OyyyOOOO...",
    ".....OysyO.OysyO......",
    ".....OOOOO.OOOOO......",
)

_GRID_NAILONG_1 = (
    "......................",
    ".....OO......OO.......",
    "....OaaO....OaaO......",
    "....OaaOOOOOOaaO......",
    "...OyyyyyyyyyyyyO.....",
    "..OyyyyyyyyyyyyyyO....",
    "OO.OyggyyyyyyggyyO....",
    "OyyOygwOyyyyygwOyO....",
    ".OyyOkkOyyyyykkOyO....",
    "..OyygOyypOyyggOyO....",
    "...OyyyyyOOOyyyyyOO...",
    "...OyyyyyyyyyyyyyOaO..",
    "...OyybbbbbbbyyyyOO...",
    "...OybbbbbbbbbyyyOaO..",
    "...OybbbbbbbbbyyyyOO..",
    "...OysbbbbbbbsyyyyyO..",
    "....OysbbbbbsyyyyysO..",
    "....OyysssssyyyOOOO...",
    "....OysyO...OysyO.....",
    "....OOOO.....OOOO.....",
    "......................",
)

# --- 4. 奶猫（粉内耳尖猫耳+额头三道纹+胡须+翘卷猫尾） ---
_GRID_NAIMAO_0 = (
    "......................",
    "...OO..........OO.....",
    "..OyyO........OyyO....",
    "..OyiyO..OO..OyiyO....",
    "..OyiayOOaaOOyaiyO....",
    "..OyyyyyyaayyyyyyO....",
    "..OyyggyyyyyyggyyO....",
    ".OOygwOyyyyyygwOyO....",
    "OyyOykkOyyyyykkOyO....",
    "OyyOygOyyppOyggOyOO...",
    ".OyOyyyyOyyOyyyyyO..OO",
    "..OyyyyyOyyOyyyyyO.OaO",
    "...OyybbbbbbbyyyyO.OaO",
    "...OybbbbbbbbbyyyO.OaO",
    "...OybbbbbbbbbyyyO.OaO",
    "...OysbbbbbbbsyyO.OaO.",
    "....OysbbbbbsyyyOOaO..",
    "....OyysssssyyyyysO...",
    ".....OyyyO.OyyyOOO....",
    ".....OysyO.OysyO......",
    ".....OOOOO.OOOOO......",
)

_GRID_NAIMAO_1 = (
    "......................",
    "...OO..........OO.....",
    "..OyyO........OyyO....",
    "..OyiyO..OO..OyiyO....",
    "..OyiayOOaaOOyaiyO....",
    "..OyyyyyyaayyyyyyO....",
    "OO.OyggyyyyyyggyyO....",
    "OyyOygwOyyyyygwOyO....",
    ".OyyOkkOyyyyykkOyO....",
    "..OyygOyyppOyggOyOO...",
    "...OyyyyOyyOyyyyyO.OO.",
    "...OyyyyOyyOyyyyyOOaO.",
    "...OyybbbbbbbyyyyOaO..",
    "...OybbbbbbbbbyyyOaO..",
    "...OybbbbbbbbbyyyOaO..",
    "...OysbbbbbbbsyyOOaO..",
    "....OysbbbbbsyyyysO...",
    "....OyysssssyyyOOO....",
    "....OysyO...OysyO.....",
    "....OOOO.....OOOO.....",
    "......................",
)

# --- 5. 奶兔（雪粉高耸双长耳+粉鼻+棉花圆圆白尾） ---
_GRID_NAITU_0 = (
    "....OOO......OOO......",
    "...OyyyO....OyyyO.....",
    "...OyiyO....OyiyO.....",
    "...OyiyO....OyiyO.....",
    "...OyiyO....OyiyO.....",
    "...OyiyOOOOOOyiyO.....",
    "..OyyyyyyyyyyyyyyO....",
    ".OOyggyyyyyyyyggyO....",
    "OyyOygwOyyyyygwOyO....",
    "OyyOykkOyyyyykkOyO....",
    ".OyOygOyyppOyggOyO....",
    "..OyyyyyyOOyyyyyyO....",
    "...OyybbbbbbbyyyyO....",
    "...OybbbbbbbbbyyyOO...",
    "...OybbbbbbbbbyyyOaaO.",
    "...OysbbbbbbbsyyOaaaO.",
    "....OysbbbbbsyyyOaaO..",
    "....OyysssssyyyyyOO...",
    ".....OyyyO.OyyyO......",
    ".....OysyO.OysyO......",
    ".....OOOOO.OOOOO......",
)

_GRID_NAITU_1 = (
    "....OOO......OOO......",
    "...OyyyO....OyyyO.....",
    "...OyiyO....OyiyO.....",
    "...OyiyO....OyiyO.....",
    "...OyiyO....OyiyO.....",
    "...OyiyOOOOOOyiyO.....",
    "OO.OyyyyyyyyyyyyyO....",
    "OyyOyggyyyyyyyggyO....",
    ".OyyOgwOyyyyygwOyO....",
    "..OyykkOyyyyykkOyO....",
    "...OygOyyppOyggOyO....",
    "...OyyyyyOOyyyyyyO....",
    "...OyybbbbbbbyyyyO....",
    "...OybbbbbbbbbyyyOO...",
    "...OybbbbbbbbbyyyOaaO.",
    "...OysbbbbbbbsyyOaaaO.",
    "....OysbbbbbsyyyOaaO..",
    "....OyysssssyyyyyOO...",
    "....OysyO...OysyO.....",
    "....OOOO.....OOOO.....",
    "......................",
)

_CHAR_GRIDS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "naishu": (_GRID_NAISHU_0, _GRID_NAISHU_1),
    "naiwa": (_GRID_NAIWA_0, _GRID_NAIWA_1),
    "nailong": (_GRID_NAILONG_0, _GRID_NAILONG_1),
    "naimao": (_GRID_NAIMAO_0, _GRID_NAIMAO_1),
    "naitu": (_GRID_NAITU_0, _GRID_NAITU_1),
}

# --- 4 帧旋转像素独轮车（12x10） ---
_WHEEL_GRIDS = (
    (
        ".....OO.....",
        "....OmmO....",
        "..OOOOOOOO..",
        ".OkksssskkO.",
        "OkswwsswwskO",
        "OksshhhhsskO",
        "OksshhhhsskO",
        "OkswwsswwskO",
        ".OkksssskkO.",
        "..OOOOOOOO..",
    ),
    (
        ".....OO.....",
        "....OmmO....",
        "..OOOOOOOO..",
        ".OkkswwskkO.",
        "OksswsswsskO",
        "OksshhhhsskO",
        "OksshhhhsskO",
        "OksswsswsskO",
        ".OkkswwskkO.",
        "..OOOOOOOO..",
    ),
    (
        ".....OO.....",
        "....OmmO....",
        "..OOOOOOOO..",
        ".OkksssskkO.",
        "OksswwwwsskO",
        "OkwshhhhswoO",
        "OkwshhhhswoO",
        "OksswwwwsskO",
        ".OkksssskkO.",
        "..OOOOOOOO..",
    ),
    (
        ".....OO.....",
        "....OmmO....",
        "..OOOOOOOO..",
        ".OkkswwskkO.",
        "OksswwwwsskO",
        "OksshhhhsskO",
        "OksshhhhsskO",
        "OksswwwwsskO",
        ".OkkswwskkO.",
        "..OOOOOOOO..",
    ),
)


@lru_cache(maxsize=256)
def get_character_sprite(
    char_id: str,
    anim_frame: int = 0,
    wheel_frame: int = 0,
    mood: str = "normal",
    scale: int = PIXEL_SCALE,
    facing_left: bool = False,
) -> pygame.Surface:
    """生成并缓存「像素萌宠 + 旋转像素独轮车」组合精灵（纯最近邻缩放）。"""
    spec = get_character_by_id(char_id)
    body_grid = _CHAR_GRIDS[spec.id][anim_frame % 2]
    wheel_grid = _WHEEL_GRIDS[wheel_frame % len(_WHEEL_GRIDS)]

    eye_pupil = (224, 58, 58) if mood == "hurt" else (24, 18, 16)
    body_pal = {
        "O": OUTLINE_DARK,
        "y": spec.body_color,
        "s": spec.shade_color,
        "b": spec.belly_color,
        "a": spec.accent_color,
        "i": spec.ear_inner_color,
        "g": spec.eye_ring_color,
        "k": eye_pupil,
        "w": (255, 255, 255),
        "p": spec.nose_color,
    }
    wheel_pal = {
        "O": OUTLINE_DARK,
        "m": (196, 202, 214),
        "k": (62, 58, 68),
        "s": (146, 150, 164),
        "w": (244, 242, 234),
        "h": spec.wheel_hub_color,
        "o": (92, 92, 108),
    }

    body_surf = render_grid(body_grid, body_pal, scale)
    wheel_surf = render_grid(wheel_grid, wheel_pal, scale)

    # 拼合：角色稳稳站在独轮车立叉正上方
    overlap = 2 * scale
    total_w = max(body_surf.get_width(), wheel_surf.get_width())
    total_h = body_surf.get_height() + wheel_surf.get_height() - overlap
    combined = pygame.Surface((total_w, total_h), pygame.SRCALPHA)
    combined.blit(wheel_surf, ((total_w - wheel_surf.get_width()) // 2, total_h - wheel_surf.get_height()))
    combined.blit(body_surf, ((total_w - body_surf.get_width()) // 2, 0))

    if facing_left:
        combined = pygame.transform.flip(combined, True, False)
    return combined


def draw_character_on_wheel(
    surface: pygame.Surface,
    spec: CharacterSpec,
    x: float,
    bottom_y: float,
    wheel_angle: float,
    anim_time: float,
    *,
    scale: int = PIXEL_SCALE,
    facing_left: bool = False,
    mood: str = "normal",
    invuln_blink: bool = False,
    alpha: int = 255,
    tint_gold: bool = False,
) -> None:
    """在指定接地点 (x, bottom_y) 绘制像素小动物与旋转独轮车。"""
    anim_frame = int(anim_time * 5.0) % 2
    wheel_frame = int(abs(wheel_angle) * 2.5) % len(_WHEEL_GRIDS)
    sprite = get_character_sprite(
        spec.id,
        anim_frame=anim_frame,
        wheel_frame=wheel_frame,
        mood=mood,
        scale=scale,
        facing_left=facing_left,
    )

    if tint_gold or invuln_blink or alpha < 255:
        sprite = sprite.copy()
        if tint_gold:
            sprite.fill((255, 218, 86, 255), special_flags=pygame.BLEND_RGBA_MULT)
        final_alpha = alpha
        if invuln_blink and int(anim_time * 18) % 2 == 0:
            final_alpha = min(final_alpha, 115)
        sprite.set_alpha(final_alpha)

    dst = sprite.get_rect(midbottom=(int(x), int(bottom_y)))
    surface.blit(sprite, dst)
