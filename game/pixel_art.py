"""纯代码复古像素画精灵图集（严格使用最近邻缩放 pygame.transform.scale，绝不模糊）。"""

from __future__ import annotations

from functools import lru_cache

import pygame

from .config import OUTLINE_DARK, PANEL_SHADOW, PIXEL_SCALE


def render_grid(
    rows: list[str] | tuple[str, ...],
    palette: dict[str, tuple[int, int, int] | tuple[int, int, int, int]],
    scale: int = PIXEL_SCALE,
) -> pygame.Surface:
    """将字符像素矩阵渲染为透明底 Surface，并按整数倍最近邻缩放。"""
    h = len(rows)
    w = max((len(r) for r in rows), default=1)
    base = pygame.Surface((w, h), pygame.SRCALPHA)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in (".", " "):
                continue
            col = palette.get(ch)
            if col is not None:
                base.set_at((x, y), col)
    if scale <= 1:
        return base
    return pygame.transform.scale(base, (w * scale, h * scale))


def draw_pixel_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    fill: tuple[int, int, int] = (252, 241, 206),
    border: tuple[int, int, int] = OUTLINE_DARK,
    highlight: tuple[int, int, int] = (255, 253, 244),
    shadow: tuple[int, int, int] = PANEL_SHADOW,
    px: int = 3,
) -> None:
    """绘制复古像素斜角边框面板（带像素高光、阴影与缺角外框）。"""
    x, y, w, h = rect.x, rect.y, rect.w, rect.h
    # 像素投射阴影
    pygame.draw.rect(surface, (36, 24, 16), (x + px * 2, y + px * 2, w - px, h - px))
    # 主外框（四角缩进 1 像素格呈现经典像素圆角）
    pygame.draw.rect(surface, border, (x + px, y, w - px * 2, h))
    pygame.draw.rect(surface, border, (x, y + px, w, h - px * 2))
    # 内底色
    inner = pygame.Rect(x + px, y + px, w - px * 2, h - px * 2)
    pygame.draw.rect(surface, fill, inner)
    # 顶部与左侧高光线
    pygame.draw.rect(surface, highlight, (inner.x, inner.y, inner.w, px))
    pygame.draw.rect(surface, highlight, (inner.x, inner.y, px, inner.h))
    # 底部与右侧内阴影线
    pygame.draw.rect(surface, shadow, (inner.x, inner.bottom - px, inner.w, px))
    pygame.draw.rect(surface, shadow, (inner.right - px, inner.y, px, inner.h))


# --- 16x16 地形瓦片矩阵 ---
_GRASS_BRICK_GRID = (
    "OOOOOOOOOOOOOOOO",
    "OggggGGGGGGggggO",
    "OggGGGGGGGGGGggO",
    "OggddggggggddggO",
    "OodddOddddOdddOO",
    "ObbbbbbbbbbbbbbO",
    "ObbBBbbObbBBbbbO",
    "ObbbbbbObbbbbbbO",
    "ObbbbbbObbbbbbbO",
    "OOOOOOOOOOOOOOOO",
    "ObbbObbbbbbObbbO",
    "ObBbObbBBbbObBbO",
    "ObbbObbbbbbObbbO",
    "ObbbObbbbbbObbbO",
    "OdddOddddddOdddO",
    "OOOOOOOOOOOOOOOO",
)

_BRICK_GRID = (
    "OOOOOOOOOOOOOOOO",
    "ObbBBbbObbBBbbbO",
    "ObbbbbbObbbbbbbO",
    "ObbddbbObbddbbbO",
    "OOOOOOOOOOOOOOOO",
    "ObbbObbBBbbObbbO",
    "ObbbObbbbbbObbbO",
    "ObdbObbddbbObdbO",
    "OOOOOOOOOOOOOOOO",
    "ObbBBbbObbBBbbbO",
    "ObbbbbbObbbbbbbO",
    "ObbddbbObbddbbbO",
    "OOOOOOOOOOOOOOOO",
    "ObbbObbBBbbObbbO",
    "ObdbObbddbbObdbO",
    "OOOOOOOOOOOOOOOO",
)

_STONE_GRID = (
    "OOOOOOOOOOOOOOOO",
    "OLLLLLLLLLLLLLLO",
    "OLssssssssssssDO",
    "OLsLLLLLLLLssDDO",
    "OLsLssssssDsSDDO",
    "OLsLssssssDsSDDO",
    "OLsLssLLssDsSDDO",
    "OLsLssLLssDsSDDO",
    "OLsLssssssDsSDDO",
    "OLsLssssssDsSDDO",
    "OLsLssssssDsSDDO",
    "OLsDDDDDDDDsSDDO",
    "OLsssssssssssDDO",
    "OODDDDDDDDDDDDDO",
    "ODDDDDDDDDDDDDDO",
    "OOOOOOOOOOOOOOOO",
)

_QUESTION_GRID = (
    "OOOOOOOOOOOOOOOO",
    "OLLLLLLLLLLLLLLO",
    "OLyOyyyyyyyyOyDO",
    "OLyyyyOOOOyyyyDO",
    "OLyyyOwwwwOyyyDO",
    "OLyyOwwOOwwOyyDO",
    "OLyyOwwOOwwOyyDO",
    "OLyyyOOyOwwOyyDO",
    "OLyyyyyOwwOyyyDO",
    "OLyyyyOwwOyyyyDO",
    "OLyyyyOwwOyyyyDO",
    "OLyyyyyOOyyyyyDO",
    "OLyyyyOwwOyyyyDO",
    "OLyOyyOwwOyyOyDO",
    "ODDDDDDDDDDDDDDO",
    "OOOOOOOOOOOOOOOO",
)

_QUESTION_USED_GRID = (
    "OOOOOOOOOOOOOOOO",
    "OmmmmmmmmmmmmmmO",
    "OmOmmmmmmmmmmOmO",
    "OmmmmmmmmmmmmmmO",
    "OmmddddddddddmmO",
    "OmmdmmmmmmmmddmO",
    "OmmdmmmmmmmmddmO",
    "OmmdmmmmmmmmddmO",
    "OmmdmmmmmmmmddmO",
    "OmmdmmmmmmmmddmO",
    "OmmdmmmmmmmmddmO",
    "OmmddddddddddmmO",
    "OmmmmmmmmmmmmmmO",
    "OmOmmmmmmmmmmOmO",
    "OddddddddddddddO",
    "OOOOOOOOOOOOOOOO",
)

_ONEWAY_GRID = (
    "OOOOOOOOOOOOOOOO",
    "OLLLLLLLLLLLLLLO",
    "OwwwwwOwwwwwOwwO",
    "OwwwwwOwwwwwOwwO",
    "OdddddOdddddOddO",
    "OOOOOOOOOOOOOOOO",
    "..OO........OO..",
    "..OO........OO..",
)

_MOVING_GRID = (
    "OOOOOOOOOOOOOOOO",
    "OggggggggggggggO",
    "OggOOggggggOOggO",
    "OmmmmmmmmmmmmmmO",
    "OmmLLmmLLmmLLmmO",
    "OddddddddddddddO",
    "OOOOOOOOOOOOOOOO",
)

_SPRING_IDLE = (
    "..OOOOOOOOOOOO..",
    ".OrrrrrrrrrrrrO.",
    ".OrRRRrrrrRRRrO.",
    "..OOOOOOOOOOOO..",
    "....OyyyyyyO....",
    "...OyyOOOOyyO...",
    "....OyyyyyyO....",
    "...OyyOOOOyyO...",
    "....OyyyyyyO....",
    "..OOOOOOOOOOOO..",
    ".OssssssssssssO.",
    "OOOOOOOOOOOOOOOO",
)

_SPRING_PRESSED = (
    "................",
    "................",
    "................",
    "................",
    "..OOOOOOOOOOOO..",
    ".OrrrrrrrrrrrrO.",
    ".OrRRRrrrrRRRrO.",
    "..OOOOOOOOOOOO..",
    "...OyyyyyyyyO...",
    "..OOOOOOOOOOOO..",
    ".OssssssssssssO.",
    "OOOOOOOOOOOOOOOO",
)

_SPIKE_GRID = (
    "................",
    "................",
    "................",
    "................",
    "...O........O...",
    "..OwO......OwO..",
    "..OwsO....OwsO..",
    ".OwssO....OwssO.",
    ".OwssDO..OwssDO.",
    "OwsssDO..OwsssDO",
    "OwsssDDOOwsssDDO",
    "OwssssDDOwssssDO",
    "OsssssDDOsssssDO",
    "ODDDDDDDDDDDDDDO",
    "OOOOOOOOOOOOOOOO",
    "OOOOOOOOOOOOOOOO",
)

# --- 旋转像素金币（4 帧） ---
_COIN_FRAMES = (
    (
        "...OOOOOO...",
        "..OyyyyyyO..",
        ".OyLLyyddyO.",
        "OyLyyOOyydyO",
        "OyLyOwwOydyO",
        "OyLyOwwOydyO",
        "OyLyOwwOydyO",
        "OyLyOwwOydyO",
        "OyLyyOOyydyO",
        ".OyLLyyddyO.",
        "..OyyyyyyO..",
        "...OOOOOO...",
    ),
    (
        "....OOOO....",
        "...OyyyyO...",
        "..OyLyydyO..",
        "..OyLOydyO..",
        "..OyLOydyO..",
        "..OyLOydyO..",
        "..OyLOydyO..",
        "..OyLOydyO..",
        "..OyLOydyO..",
        "..OyLyydyO..",
        "...OyyyyO...",
        "....OOOO....",
    ),
    (
        ".....OO.....",
        "....OyyO....",
        "....OyLO....",
        "....OyLO....",
        "....OyLO....",
        "....OyLO....",
        "....OyLO....",
        "....OyLO....",
        "....OyLO....",
        "....OyLO....",
        "....OyyO....",
        ".....OO.....",
    ),
    (
        "....OOOO....",
        "...OyyyyO...",
        "..OydyyLyO..",
        "..OydyOLyO..",
        "..OydyOLyO..",
        "..OydyOLyO..",
        "..OydyOLyO..",
        "..OydyOLyO..",
        "..OydyOLyO..",
        "..OydyyLyO..",
        "...OyyyyO...",
        "....OOOO....",
    ),
)

# --- 像素爱心（满 / 空） ---
_HEART_GRID = (
    "..OOO...OOO..",
    ".OrrrO.OrrrO.",
    "OrwwrrOrrrrrO",
    "OrwrrrrrrrrrO",
    "OrrrrrrrrrrrO",
    "OrrrrrrrrrrdO",
    ".OrrrrrrrrdO.",
    "..OrrrrrrdO..",
    "...OrrrrdO...",
    "....OrrdO....",
    ".....OdO.....",
    "......O......",
)

# --- 3 种道具像素图标（14x14） ---
_PWR_SPEED = (
    "....OOOOOO....",
    "..OObbbbbbOO..",
    ".ObbyyyyyybbO.",
    ".ObyyyOOyybbO.",
    "ObbyyOwwOyybbO",
    "ObbyOwwwOyybbO",
    "ObbOwwwwwOybbO",
    "ObbOOOwwwOybbO",
    "ObbyyOwwOyybbO",
    "ObbyOwwOyyybbO",
    ".ObyOwOyyybbO.",
    ".ObbOOyyyybbO.",
    "..OObbbbbbOO..",
    "....OOOOOO....",
)

_PWR_HEAL = (
    "....OOOOOO....",
    "..OOwwwwwwOO..",
    ".OwwOOwwOOwwO.",
    ".OwOrrOOrrOwO.",
    "OwOrwrrrrrrOwO",
    "OwOrrrrrrrrOwO",
    "OwOrrrrrrrrOwO",
    "Ow.OrrrrrrO.wO",
    "Ow..OrrrrO..wO",
    "Ow...OrrO...wO",
    ".Ow...OO...wO.",
    ".Oww......wwO.",
    "..OOwwwwwwOO..",
    "....OOOOOO....",
)

_PWR_SHIELD = (
    "....OOOOOO....",
    "..OOccccccOO..",
    ".OccOOOOOOccO.",
    ".OcOwwccccOcO.",
    "OcOwccccccdOcO",
    "OcOwccwwccdOcO",
    "OcOcccwwccdOcO",
    "OcOcccccccdOcO",
    "Oc.OcccccdO.cO",
    "Oc..OcccdO..cO",
    ".Oc..OcdO..cO.",
    ".Occ..OO..ccO.",
    "..OOccccccOO..",
    "....OOOOOO....",
)

_HAMMER_HEAD_GRID = (
    "..OOOOOOOOOOOO..",
    ".OLLLLLLLLLLLLO.",
    "OLmmmmmmmmmmmmDO",
    "OLmmOOmmmmOOmmDO",
    "OLmmmmmmmmmmmmDO",
    "OLmmmmmmmmmmmmDO",
    "ODDDDDDDDDDDDDDO",
    ".OOOOOOOOOOOOOO.",
)

_CHECKPOINT_GRID = (
    "....OO..........",
    "...OyyO.........",
    "....OO..........",
    "....OOrrrrrrrr..",
    "....OOrRRRRrrO..",
    "....OOrrrrrrrO..",
    "....OOrrdddrrO..",
    "....OOrrrrrrrr..",
    "....OO..........",
    "....OO..........",
    "....OO..........",
    "....OO..........",
    "....OO..........",
    "....OO..........",
    "..OOOOOO........",
    ".OssssssO.......",
)

_CLOUD_GRID = (
    "......OOOOOO......",
    "....OOwwwwwwOO....",
    "...OwwwwwwwwwwO...",
    ".OOwwwwwwwwwwwwOO.",
    "OwwwwwwwwwwwwwwwwO",
    "OwwwwwwwwwwwwwwwwO",
    "OwwsssssssssssswwO",
    ".OssssssssssssssO.",
    "..OOOOOOOOOOOOOO..",
)

_CASTLE_GRID = (
    "..OO..OO..OO..OO..",
    "..Ob..Ob..Ob..Ob..",
    "..OOOOOOOOOOOOOO..",
    "..ObbBBbbbbBBbbO..",
    "..ObbbbbbbbbbbbO..",
    "OOObObbbbbbbbObOOO",
    "ObOObbbbbbbbbbOObO",
    "ObbObbObbbbObbObbO",
    "ObbObbOOOOOObbObbO",
    "ObbObbOkkkkObbObbO",
    "ObbObbOkkkkObbObbO",
    "ObbObbOkkkkObbObbO",
    "ObbObbOkkkkObbObbO",
    "ObbObbOkkkkObbObbO",
    "OOOOOOOOOOOOOOOOOO",
)


class PixelAtlas:
    """集中缓存全部最近邻像素精灵贴图，零运行时重复构造开销。"""

    def __init__(self) -> None:
        o = OUTLINE_DARK
        self.grass_brick = render_grid(
            _GRASS_BRICK_GRID,
            {
                "O": o,
                "g": (58, 178, 72),
                "G": (108, 224, 96),
                "d": (118, 56, 30),
                "o": (34, 118, 48),
                "b": (196, 98, 52),
                "B": (232, 138, 86),
            },
            PIXEL_SCALE,
        )
        self.brick = render_grid(
            _BRICK_GRID,
            {"O": o, "b": (192, 92, 46), "B": (234, 136, 82), "d": (140, 62, 32)},
            PIXEL_SCALE,
        )
        self.stone = render_grid(
            _STONE_GRID,
            {"O": o, "L": (222, 228, 236), "s": (162, 172, 188), "S": (128, 138, 156), "D": (102, 112, 130)},
            PIXEL_SCALE,
        )
        self.question_frames = tuple(
            render_grid(
                _QUESTION_GRID,
                {
                    "O": o,
                    "L": hi,
                    "y": body,
                    "D": shade,
                    "w": (255, 253, 240),
                },
                PIXEL_SCALE,
            )
            for hi, body, shade in (
                ((255, 244, 146), (248, 192, 44), (196, 126, 22)),
                ((255, 250, 186), (255, 214, 72), (214, 146, 30)),
                ((255, 236, 128), (236, 174, 34), (180, 112, 18)),
            )
        )
        self.question_used = render_grid(
            _QUESTION_USED_GRID,
            {"O": o, "m": (168, 132, 94), "d": (126, 94, 62)},
            PIXEL_SCALE,
        )
        self.oneway = render_grid(
            _ONEWAY_GRID,
            {"O": o, "L": (250, 212, 144), "w": (214, 152, 82), "d": (156, 102, 48)},
            PIXEL_SCALE,
        )
        self.moving = render_grid(
            _MOVING_GRID,
            {
                "O": o,
                "g": (255, 212, 68),
                "m": (118, 178, 236),
                "L": (196, 232, 255),
                "d": (72, 118, 178),
            },
            PIXEL_SCALE,
        )
        spring_pal = {
            "O": o,
            "r": (232, 68, 68),
            "R": (255, 146, 132),
            "y": (252, 208, 68),
            "s": (176, 184, 198),
        }
        self.spring_idle = render_grid(_SPRING_IDLE, spring_pal, PIXEL_SCALE)
        self.spring_pressed = render_grid(_SPRING_PRESSED, spring_pal, PIXEL_SCALE)
        self.spike = render_grid(
            _SPIKE_GRID,
            {"O": o, "w": (246, 250, 255), "s": (182, 192, 208), "D": (118, 126, 146)},
            PIXEL_SCALE,
        )
        coin_pal = {
            "O": o,
            "y": (255, 206, 46),
            "L": (255, 246, 156),
            "w": (255, 255, 232),
            "d": (208, 140, 24),
        }
        self.coin_frames = tuple(render_grid(g, coin_pal, 3) for g in _COIN_FRAMES)
        self.heart_full = render_grid(
            _HEART_GRID,
            {"O": o, "r": (236, 62, 74), "w": (255, 196, 204), "d": (176, 34, 48)},
            2,
        )
        self.heart_empty = render_grid(
            _HEART_GRID,
            {"O": o, "r": (118, 102, 92), "w": (146, 132, 120), "d": (86, 74, 66)},
            2,
        )
        self.powerups = {
            "speed": render_grid(
                _PWR_SPEED,
                {"O": o, "b": (255, 158, 36), "y": (255, 224, 72), "w": (255, 255, 232)},
                3,
            ),
            "heal": render_grid(
                _PWR_HEAL,
                {"O": o, "w": (255, 246, 236), "r": (238, 66, 82)},
                3,
            ),
            "shield": render_grid(
                _PWR_SHIELD,
                {"O": o, "c": (76, 198, 250), "w": (226, 250, 255), "d": (44, 134, 198)},
                3,
            ),
        }
        self.powerups_small = {
            k: pygame.transform.scale(v, (28, 28)) for k, v in self.powerups.items()
        }
        self.hammer_pendulum = render_grid(
            _HAMMER_HEAD_GRID,
            {"O": o, "L": (238, 118, 104), "m": (196, 64, 64), "D": (132, 38, 42)},
            PIXEL_SCALE,
        )
        self.hammer_smash = render_grid(
            _HAMMER_HEAD_GRID,
            {"O": o, "L": (255, 220, 96), "m": (122, 128, 148), "D": (76, 80, 98)},
            PIXEL_SCALE,
        )
        self.checkpoint_off = render_grid(
            _CHECKPOINT_GRID,
            {
                "O": o,
                "y": (186, 192, 204),
                "r": (152, 162, 178),
                "R": (198, 206, 220),
                "d": (112, 120, 136),
                "s": (162, 170, 184),
            },
            4,
        )
        self.checkpoint_on = render_grid(
            _CHECKPOINT_GRID,
            {
                "O": o,
                "y": (255, 222, 68),
                "r": (76, 208, 116),
                "R": (162, 246, 176),
                "d": (42, 146, 76),
                "s": (196, 204, 218),
            },
            4,
        )
        self.cloud_base = _CLOUD_GRID
        self.castle = render_grid(
            _CASTLE_GRID,
            {
                "O": o,
                "b": (198, 136, 98),
                "B": (232, 176, 132),
                "k": (44, 34, 48),
            },
            8,
        )

    def make_cloud(self, main: tuple[int, int, int], shade: tuple[int, int, int], scale: int = 4) -> pygame.Surface:
        return render_grid(self.cloud_base, {"O": (98, 116, 148), "w": main, "s": shade}, scale)


@lru_cache(maxsize=1)
def get_pixel_atlas() -> PixelAtlas:
    return PixelAtlas()
