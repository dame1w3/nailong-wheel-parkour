"""v3.0 战斗、主题哥布林、像素武器、新机关与十关主题地形砖块最近邻精灵图集。"""

from __future__ import annotations

from functools import lru_cache

import pygame

from .config import OUTLINE_DARK, PIXEL_SCALE
from .pixel_art import _BRICK_GRID, _GRASS_BRICK_GRID, _STONE_GRID, render_grid
from .themes import get_level_theme

# --- 4 把像素武器矩阵（朝右横持，便于绘制在角色手边与挥砍动画） ---
_HERO_SWORD_GRID = (
    "...........OO...",
    "..........OwwO..",
    ".........OwwbO..",
    "........OwwbbO..",
    "....OO.OwwbbO...",
    "...OggOwwbbO....",
    "..OggOwwbbO.....",
    ".OhgOwwbbO......",
    "OhhOggbbO.......",
    ".OO.OggO........",
    ".....OO.........",
)

_FLAME_GREATSWORD_GRID = (
    ".............OO..",
    "...........OOyyO.",
    "..........OyyffO.",
    ".........OyyffrO.",
    "........OyyffrO..",
    ".....OOOyyffrO...",
    "....OggOyyfrO....",
    "...OggOyyfrO.....",
    "..OhhOggfrO......",
    ".OhhO.OggO.......",
    "..OO...OO........",
)

_FROST_AXE_GRID = (
    "........OOOOO...",
    ".......OwwcccO..",
    "......OwwccccbO.",
    ".....OwwccOOcbO.",
    ".....OwwcO.OcbO.",
    "....OhhOO..OOO..",
    "...OhhO.........",
    "..OhhO..........",
    ".OhhO...........",
    "OhhO............",
    ".OO.............",
)

_THUNDER_SPEAR_GRID = (
    "..............OOO..",
    "............OOwyyO.",
    "...........OwwyycO.",
    "..OOOOOOOOOwwyyccO.",
    ".OhhObbbbbOwwyycO..",
    "..OOOOOOOOOOwyyO...",
    ".............OO....",
)

# --- 2 帧像素火球（10x10） ---
_FIREBALL_FRAMES = (
    (
        "...OOOO...",
        "..OrrrrO..",
        ".OrffyyOO.",
        "OrffywwyrO",
        "OrfywwwyrO",
        "OrffywwyrO",
        ".OrffyyfO.",
        "..OrrrrO..",
        "...OOOO...",
    ),
    (
        "....OOO...",
        "..OrrrrO..",
        ".OrfyyffO.",
        "OrfyywwyrO",
        "OrfywwwfO.",
        "OrfyywwyrO",
        ".OrfyyfrO.",
        "..OrrrrO..",
        "...OOO....",
    ),
)

# --- 3 阶主题哥布林（2 帧行走：h=头饰/帽/盔, g=绿皮, d=暗绿, e=眼白, r=红/黄瞳, c=服饰/甲, w=手持武器） ---
_GOBLIN_FOREST_0 = (
    "....OOOOOO......",
    "...OhhhhhhO.....",
    ".OOggggggggOO...",
    "OgOggggggggOgO..",
    ".OOgOerOerOgOO..",
    "...OggggggggO...",
    "...OggOOOOggO...",
    "..OOccccccccOO..",
    ".OgOccccccccOwO.",
    ".OO.OccccccO.OwO",
    "....OccccccO..OO",
    "....OddOOddO....",
    "...OdddOOdddO...",
    "...OOOO..OOOO...",
)

_GOBLIN_FOREST_1 = (
    "....OOOOOO......",
    "...OhhhhhhO.....",
    ".OOggggggggOO...",
    "OgOggggggggOgO..",
    ".OOgOerOerOgOO..",
    "...OggggggggO...",
    "...OggOOOOggO...",
    "..OOccccccccOO..",
    ".OgOccccccccOwO.",
    "..O.OccccccO.OwO",
    "....OccccccO..OO",
    "...OddO..OddO...",
    "..OdddO..OdddO..",
    "..OOOO....OOOO..",
)

_GOBLIN_ELITE_0 = (
    "..OO.OOOO.OO....",
    "..OhOhhhhOhO....",
    "...OhhhhhhO.....",
    ".OOggggggggOO...",
    "OgOggOerOerOgO..",
    ".OOggggggggOO...",
    "..OOccccccccOO..",
    ".OhOcccwwcccOhO.",
    ".OOOcccccccccOwO",
    "...OccccccccO.Ow",
    "...OccccccccO.OO",
    "....OddOOddO....",
    "...OhhhOOhhhO...",
    "...OOOO..OOOO...",
)

_GOBLIN_ELITE_1 = (
    "..OO.OOOO.OO....",
    "..OhOhhhhOhO....",
    "...OhhhhhhO.....",
    ".OOggggggggOO...",
    "OgOggOerOerOgO..",
    ".OOggggggggOO...",
    "..OOccccccccOO..",
    ".OhOcccwwcccOhO.",
    "..OOcccccccccOwO",
    "...OccccccccO.Ow",
    "...OccccccccO.OO",
    "...OddO..OddO...",
    "..OhhhO..OhhhO..",
    "..OOOO....OOOO..",
)

# --- 新机关像素矩阵 ---
_CRUMBLE_SOLID_GRID = (
    "OOOOOOOOOOOOOOOO",
    "ObBBbObbbbObbBBO",
    "ObbbbObOObbbbbBO",
    "ObbObbObbObbdbbO",
    "OOOOObbOOOObbOOO",
    "ObbbObbBBbObbbbO",
    "ObbOObObbbObdbbO",
    "ObbbObbObbObbbbO",
    "OOOOOOOOOOOOOOOO",
    "ObbBBObbbbObbBBO",
    "ObbbbObbObbbbbbO",
    "ObdbbObbbbObdbbO",
    "OOOObbOOOOObbOOO",
    "ObbbbObbBBObbbbO",
    "ObdbbObdbbObdbbO",
    "OOOOOOOOOOOOOOOO",
)

_FLAME_VENT_GRID = (
    "..OOOOOOOOOOOO..",
    ".OLLLLLLLLLLLLO.",
    ".OLggggggggggDO.",
    "OOLggOOOOOOggDOO",
    "OLgggOccccOgggDO",
    "OLgggOccccOgggDO",
    "ODDDDDDDDDDDDDDO",
    "OOOOOOOOOOOOOOOO",
)

_FLAME_PILLAR_FRAMES = (
    (
        "....OO....",
        "...OrrO...",
        "..OrffrO..",
        ".OrfyyfrO.",
        ".OrfywfrO.",
        "OrffywffrO",
        "OrfyywyfrO",
        "OrffywffrO",
        ".OrfyyfrO.",
        ".OrffffrO.",
    ),
    (
        "...OO.....",
        "..OrrO....",
        ".OrffrO...",
        ".OrfyfrO..",
        "OrffywfrO.",
        "OrfyywffrO",
        "OrffywffrO",
        "OrfyywyfrO",
        ".OrfyyfrO.",
        ".OrffffrO.",
    ),
)

_SAWBLADE_FRAMES = (
    (
        ".....OO.....",
        "..OO.OwO.OO.",
        ".OwsOOOOOswO",
        "..OsssssssO.",
        ".OwsOrrrOswO",
        "OwssOrwrOsswO",
        ".OwsOrrrOswO",
        "..OsssssssO.",
        ".OwsOOOOOswO",
        "..OO.OwO.OO.",
        ".....OO.....",
    ),
    (
        "....OO.OO...",
        "...OwsOswO..",
        ".OOsssssssOO",
        "OwsOsrrrsOswO",
        ".OwsOrwrOswO",
        ".OwsOrwrOswO",
        "OwsOsrrrsOswO",
        ".OOsssssssOO",
        "...OwsOswO..",
        "....OO.OO...",
    ),
)

_CANNON_GRID = (
    "..OOOOOOOOOOOO..",
    ".OmmmmmmmmmmmmO.",
    "OkkOmmmmmmLLmmOO",
    "OkkOmmmmmmLLmmmO",
    "OkkOmmmmmmmmmmmO",
    "OkkOmmddddmmmmOO",
    ".OmmmmddddmmmmO.",
    "..OOOOOOOOOOOO..",
    "....OssssssO....",
    "...OssssssssO...",
    "..OOOOOOOOOOOO..",
)

_STONE_BALL_GRID = (
    "..OOOO..",
    ".OmmLLo.",
    "OmmLLddO",
    "OmmmdddO",
    "OmmddddO",
    ".OddddO.",
    "..OOOO..",
)


@lru_cache(maxsize=64)
def get_themed_tiles(level_num: int) -> tuple[pygame.Surface, pygame.Surface, pygame.Surface]:
    """为第 1~10 关生成专属像素草地砖、普通砖与石砖（严格最近邻缩放）。"""
    th = get_level_theme(level_num)
    o = OUTLINE_DARK
    grass = render_grid(
        _GRASS_BRICK_GRID,
        {
            "O": o,
            "g": th.grass_main,
            "G": th.grass_hi,
            "d": th.brick_dark,
            "o": (max(10, th.grass_main[0] - 40), max(10, th.grass_main[1] - 45), max(10, th.grass_main[2] - 40)),
            "b": th.brick_main,
            "B": th.brick_hi,
        },
        PIXEL_SCALE,
    )
    brick = render_grid(
        _BRICK_GRID,
        {"O": o, "b": th.brick_main, "B": th.brick_hi, "d": th.brick_dark},
        PIXEL_SCALE,
    )
    stone = render_grid(
        _STONE_GRID,
        {
            "O": o,
            "L": th.stone_hi,
            "s": th.stone_main,
            "S": th.stone_dark,
            "D": (max(12, th.stone_dark[0] - 24), max(12, th.stone_dark[1] - 24), max(12, th.stone_dark[2] - 24)),
        },
        PIXEL_SCALE,
    )
    return grass, brick, stone


@lru_cache(maxsize=256)
def get_goblin_sprite(
    level_num: int,
    tier: str,
    anim_frame: int = 0,
    facing_left: bool = True,
    hurt: bool = False,
) -> pygame.Surface:
    """按关卡主题与哥布林阶层生成并缓存像素哥布林精灵。"""
    th = get_level_theme(level_num)
    if tier == "elite":
        grid = _GOBLIN_ELITE_0 if anim_frame % 2 == 0 else _GOBLIN_ELITE_1
    else:
        grid = _GOBLIN_FOREST_0 if anim_frame % 2 == 0 else _GOBLIN_FOREST_1

    skin = (255, 198, 198) if hurt else th.goblin_skin
    dark_skin = (224, 118, 118) if hurt else (
        max(16, th.goblin_skin[0] - 34),
        max(16, th.goblin_skin[1] - 46),
        max(16, th.goblin_skin[2] - 28),
    )
    cloth = (210, 186, 118) if tier == "elite" else (112, 78, 52)
    pal = {
        "O": OUTLINE_DARK,
        "h": th.goblin_hat,
        "g": skin,
        "d": dark_skin,
        "e": (255, 252, 232),
        "r": (236, 46, 54) if tier == "elite" else (242, 188, 38),
        "c": cloth,
        "w": th.goblin_weapon,
    }
    surf = render_grid(grid, pal, 3)
    if facing_left:
        surf = pygame.transform.flip(surf, True, False)
    return surf


class CombatAtlas:
    """缓存武器、火球、新机关等全部 v3.0 像素精灵。"""

    def __init__(self) -> None:
        o = OUTLINE_DARK
        raw_weapons = {
            "hero_sword": render_grid(
                _HERO_SWORD_GRID,
                {"O": o, "w": (246, 250, 255), "b": (176, 196, 224), "g": (248, 206, 72), "h": (146, 88, 48)},
                3,
            ),
            "flame_greatsword": render_grid(
                _FLAME_GREATSWORD_GRID,
                {"O": o, "y": (255, 232, 92), "f": (255, 126, 36), "r": (224, 48, 36), "g": (255, 196, 56), "h": (118, 52, 36)},
                3,
            ),
            "frost_axe": render_grid(
                _FROST_AXE_GRID,
                {"O": o, "w": (236, 252, 255), "c": (106, 214, 255), "b": (52, 138, 214), "h": (132, 92, 62)},
                3,
            ),
            "thunder_spear": render_grid(
                _THUNDER_SPEAR_GRID,
                {"O": o, "w": (255, 255, 232), "y": (255, 228, 68), "c": (92, 236, 255), "b": (124, 152, 196), "h": (98, 74, 52)},
                3,
            ),
        }
        self.weapons_right = raw_weapons
        self.weapons_left = {k: pygame.transform.flip(v, True, False) for k, v in raw_weapons.items()}
        self.weapon_icons = {k: pygame.transform.scale(v, (32, 24)) for k, v in raw_weapons.items()}

        fire_pal = {
            "O": o,
            "r": (236, 56, 34),
            "f": (255, 134, 34),
            "y": (255, 224, 72),
            "w": (255, 255, 232),
        }
        self.fireball_frames = tuple(render_grid(g, fire_pal, 3) for g in _FIREBALL_FRAMES)
        self.fire_orb_frames = tuple(render_grid(g, fire_pal, 2) for g in _FIREBALL_FRAMES)
        self.flame_pillar_frames = tuple(render_grid(g, fire_pal, 4) for g in _FLAME_PILLAR_FRAMES)

        self.crumble_solid = render_grid(
            _CRUMBLE_SOLID_GRID,
            {"O": o, "b": (182, 132, 92), "B": (222, 174, 128), "d": (122, 82, 54)},
            PIXEL_SCALE,
        )
        self.crumble_shaking = render_grid(
            _CRUMBLE_SOLID_GRID,
            {"O": o, "b": (226, 114, 72), "B": (255, 176, 116), "d": (146, 56, 38)},
            PIXEL_SCALE,
        )
        self.flame_vent_idle = render_grid(
            _FLAME_VENT_GRID,
            {"O": o, "L": (188, 196, 210), "g": (126, 132, 148), "D": (76, 80, 96), "c": (126, 48, 38)},
            PIXEL_SCALE,
        )
        self.flame_vent_warn = render_grid(
            _FLAME_VENT_GRID,
            {"O": o, "L": (255, 214, 116), "g": (188, 92, 52), "D": (106, 44, 34), "c": (255, 224, 78)},
            PIXEL_SCALE,
        )
        saw_pal = {"O": o, "w": (246, 250, 255), "s": (176, 188, 206), "r": (226, 56, 62)}
        self.sawblade_frames = tuple(render_grid(g, saw_pal, 3) for g in _SAWBLADE_FRAMES)
        cannon_pal = {"O": o, "m": (84, 92, 112), "L": (152, 162, 184), "d": (48, 54, 68), "k": (28, 24, 32), "s": (146, 112, 74)}
        self.cannon_left = render_grid(_CANNON_GRID, cannon_pal, 3)
        self.cannon_right = pygame.transform.flip(self.cannon_left, True, False)
        self.stone_ball = render_grid(
            _STONE_BALL_GRID,
            {"O": o, "m": (132, 142, 162), "L": (212, 220, 234), "d": (72, 78, 96), "o": (48, 52, 66)},
            3,
        )


@lru_cache(maxsize=1)
def get_combat_atlas() -> CombatAtlas:
    return CombatAtlas()
