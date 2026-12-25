"""v3.1 五大角色专属 10 把像素武器与 5 种技能弹道最近邻精灵图集。"""

from __future__ import annotations

import pygame

from .config import OUTLINE_DARK
from .pixel_art import render_grid

# --- 10 把专属像素武器矩阵（朝右横持） ---
_CHEESE_DAGGER_GRID = (
    ".........OOO...",
    "........OyywO..",
    ".......OyyoO...",
    "....OO.OyyO....",
    "...OggOyyO.....",
    "..OhhOggO......",
    ".OhhO.OO.......",
    "..OO...........",
)

_GOLDEN_CHEESE_BLADE_GRID = (
    "............OOO..",
    "..........OOwwyO.",
    ".........OwwyygO.",
    "........OwwyoggO.",
    "....OOO.OwwyygO..",
    "...OggGOwwyygO...",
    "..OggGOwwyygO....",
    ".OhhGOggyygO.....",
    "OhhO.OggGO.......",
    ".OO...OOO........",
)

_LOTUS_WHIP_GRID = (
    ".............OOO...",
    "............OggLO..",
    "..........OOggLO...",
    "........OOggLO.....",
    "......OOggLO.......",
    "..OOOOggLO.........",
    ".OhhOggO...........",
    "..OOOO.............",
)

_JADE_TRIDENT_GRID = (
    ".............OO...",
    "............OcwO..",
    "............OcwOO.",
    "..OOOOOOOOOOccwwcO",
    ".OhhOggggggOccwwcO",
    "..OOOOOOOOOOccwwcO",
    "............OcwOO.",
    "............OcwO..",
    ".............OO...",
)

_DRAGONBONE_BROADSWORD_GRID = (
    "...........OOO...",
    ".........OOwwwO..",
    "........OwwbbbO..",
    ".......OwwbbboO..",
    "....OOOwwbbboO...",
    "...OaaOwwbboO....",
    "..OaaOwwbboO.....",
    ".OhhOaabboO......",
    "OhhO.OaaO........",
    ".OO...OO.........",
)

_FLAME_DRAGON_GREATSWORD_GRID = (
    ".............OOO..",
    "...........OOywwO.",
    "..........OyyffwO.",
    ".........OyyffrrO.",
    "........OyyffrrO..",
    ".....OOOyyffrrO...",
    "....OggOyyffrO....",
    "...OggOyyffrO.....",
    "..OhhOggffrO......",
    ".OhhO.OggO........",
    "..OO...OO.........",
)

_CAT_CLAW_DAGGERS_GRID = (
    "........OOO.....",
    ".......OwwpO....",
    "......OwwppO....",
    "...OO.OwpOO.....",
    "..OkkOwwpO.OOO..",
    ".OkkO.OO..OwwpO.",
    "..OO.....OwwppO.",
    "........OkkwpO..",
    ".........OOOO...",
)

_MOONLIGHT_TWIN_SCYTHES_GRID = (
    ".........OOOOO..",
    ".......OOwwpppO.",
    "......OwwppyyO..",
    ".....OwwpOOOO...",
    "....OkkpO..OOOO.",
    "...OkkO..OOwwppO",
    "..OkkO..OwwppyyO",
    "...OO...OkkpOOO.",
    ".........OOO....",
)

_CARROT_MALLET_GRID = (
    "........OOOOO...",
    ".......OggLLgO..",
    "......OggOOOO...",
    ".....OoooOwwwO..",
    "....OooooOoooO..",
    "...OhhOooOoooO..",
    "..OhhO.OooooO...",
    ".OhhO...OOOO....",
    "OhhO............",
    ".OO.............",
)

_STARFROST_CARROT_HAMMER_GRID = (
    ".......OOOOOOO...",
    "......OwwccccwO..",
    ".....OwcOOOOOcwO.",
    "....OwcoooOOocwO.",
    "....OwcoooooocwO.",
    "...OhhOcooooccO..",
    "..OhhO.OwwcccO...",
    ".OhhO...OOOOO....",
    "OhhO.............",
    ".OO..............",
)

# --- 5 种专属技能弹道矩阵（每种 2 帧） ---
_CHEESE_BALL_FRAMES = (
    (
        "...OOOO...",
        "..OyyyyO..",
        ".OyLLoyyO.",
        "OyLwwyyyyO",
        "OyywwyyoyO",
        "OyyyyyoyyO",
        ".OyyoyyyO.",
        "..OooooO..",
        "...OOOO...",
    ),
    (
        "....OOO...",
        "..OyyyyO..",
        ".OyoLLyyO.",
        "OyywwyoyyO",
        "OyywwyyyyO",
        "OyoyyyyyyO",
        ".OyyyoyyO.",
        "..OooooO..",
        "...OOO....",
    ),
)

_BUBBLE_FRAMES = (
    (
        "...OOOO...",
        "..OccccO..",
        ".OcwwcccO.",
        "OcwwcccccO",
        "OcwccccccO",
        "OccccccbbO",
        ".OccccbbO.",
        "..ObbbbO..",
        "...OOOO...",
    ),
    (
        "...OOOO...",
        "..OccccO..",
        ".OccwwccO.",
        "OccwcccccO",
        "OccccwcccO",
        "OccccccbbO",
        ".OccccbbO.",
        "..ObbbbO..",
        "...OOOO...",
    ),
)

_DRAGON_FIRE_FRAMES = (
    (
        "....OOOOOO....",
        "..OOrrrrrrOO..",
        ".OrrffyyyyrrO.",
        "OrrfyywwwwyfrO",
        "OrfywwwwwwwfrO",
        "OrfyywwwwwyfrO",
        "OrrffyyyyyffrO",
        ".OrrrfffffrrO.",
        "..OOrrrrrrOO..",
        "....OOOOOO....",
    ),
    (
        "...OOOOOO.....",
        "..OOrrrrrrOO..",
        ".OrffyyyyyrrO.",
        "OrrfywwwwwyfrO",
        "OrfywwwwwwwyrO",
        "OrfyywwwwwyfrO",
        "OrrfyyyyyffrO.",
        ".OrrffffffrrO.",
        "..OOrrrrrrOO..",
        ".....OOOOOO...",
    ),
)

_SHURIKEN_FRAMES = (
    (
        "....OO....",
        "...OyyO...",
        "...OppO...",
        ".OOpyypOO.",
        "OypwwwwpyO",
        "OypwwwwpyO",
        ".OOpyypOO.",
        "...OppO...",
        "...OyyO...",
        "....OO....",
    ),
    (
        ".OO....OO.",
        "OyyO..OyyO",
        ".OppOOppO.",
        "..OpwwpO..",
        "..OwwwwO..",
        "..OwwwwO..",
        "..OpwwpO..",
        ".OppOOppO.",
        "OyyO..OyyO",
        ".OO....OO.",
    ),
)

_FROST_CARROT_FRAMES = (
    (
        "..OO..........",
        ".OggO..OOOO...",
        "OgggOOccccOO..",
        ".OggOcoooowcO.",
        "OgggOcoooowwcO",
        ".OggOcoooowcO.",
        "OgggOOccccOO..",
        ".OggO..OOOO...",
        "..OO..........",
    ),
    (
        "..OO..........",
        ".OggO..OOOO...",
        "OgggOOwwwwOO..",
        ".OggOcooooccO.",
        "OgggOcoooowwcO",
        ".OggOcooooccO.",
        "OgggOOwwwwOO..",
        ".OggO..OOOO...",
        "..OO..........",
    ),
)


def build_kit_weapon_sprites() -> tuple[dict[str, pygame.Surface], dict[str, pygame.Surface], dict[str, pygame.Surface]]:
    """生成 10 把专属像素武器（朝右、朝左、HUD 小图标）。"""
    o = OUTLINE_DARK
    right = {
        "cheese_dagger": render_grid(
            _CHEESE_DAGGER_GRID,
            {"O": o, "y": (255, 224, 72), "w": (255, 252, 206), "o": (224, 152, 34), "g": (244, 184, 52), "h": (146, 86, 46)},
            3,
        ),
        "golden_cheese_blade": render_grid(
            _GOLDEN_CHEESE_BLADE_GRID,
            {"O": o, "w": (255, 255, 224), "y": (255, 228, 74), "g": (252, 186, 38), "G": (255, 236, 128), "o": (214, 128, 22), "h": (134, 68, 36)},
            3,
        ),
        "lotus_whip": render_grid(
            _LOTUS_WHIP_GRID,
            {"O": o, "g": (68, 198, 104), "L": (156, 246, 168), "h": (134, 92, 54)},
            3,
        ),
        "jade_trident": render_grid(
            _JADE_TRIDENT_GRID,
            {"O": o, "c": (78, 224, 246), "w": (224, 255, 255), "g": (74, 206, 148), "h": (82, 128, 118)},
            3,
        ),
        "dragonbone_broadsword": render_grid(
            _DRAGONBONE_BROADSWORD_GRID,
            {"O": o, "w": (255, 250, 234), "b": (224, 206, 174), "o": (182, 156, 122), "a": (242, 140, 44), "h": (128, 72, 42)},
            3,
        ),
        "flame_dragon_greatsword": render_grid(
            _FLAME_DRAGON_GREATSWORD_GRID,
            {"O": o, "w": (255, 252, 214), "y": (255, 226, 76), "f": (255, 118, 34), "r": (222, 42, 34), "g": (255, 194, 52), "h": (108, 44, 34)},
            3,
        ),
        "cat_claw_daggers": render_grid(
            _CAT_CLAW_DAGGERS_GRID,
            {"O": o, "w": (255, 246, 250), "p": (255, 154, 196), "k": (184, 96, 134)},
            3,
        ),
        "moonlight_twin_scythes": render_grid(
            _MOONLIGHT_TWIN_SCYTHES_GRID,
            {"O": o, "w": (255, 250, 255), "p": (255, 118, 194), "y": (255, 232, 104), "k": (146, 76, 152)},
            3,
        ),
        "carrot_mallet": render_grid(
            _CARROT_MALLET_GRID,
            {"O": o, "o": (255, 142, 46), "w": (255, 208, 128), "g": (78, 196, 92), "L": (146, 238, 142), "h": (148, 96, 56)},
            3,
        ),
        "starfrost_carrot_hammer": render_grid(
            _STARFROST_CARROT_HAMMER_GRID,
            {"O": o, "w": (236, 252, 255), "c": (108, 222, 255), "o": (255, 156, 72), "h": (122, 168, 214)},
            3,
        ),
    }
    left = {k: pygame.transform.flip(v, True, False) for k, v in right.items()}
    icons = {k: pygame.transform.scale(v, (32, 24)) for k, v in right.items()}
    return right, left, icons


def build_skill_projectile_sprites() -> tuple[dict[str, tuple[pygame.Surface, ...]], dict[str, tuple[pygame.Surface, ...]], dict[str, pygame.Surface]]:
    """生成 5 种专属技能弹道贴图（朝右 2 帧、朝左 2 帧、HUD 22x22 图标）。"""
    o = OUTLINE_DARK
    right = {
        "cheese_ball": tuple(
            render_grid(g, {"O": o, "y": (255, 214, 62), "L": (255, 246, 156), "w": (255, 255, 236), "o": (228, 146, 28)}, 3)
            for g in _CHEESE_BALL_FRAMES
        ),
        "tidal_bubbles": tuple(
            render_grid(g, {"O": o, "c": (76, 218, 255), "w": (236, 255, 255), "b": (36, 152, 218)}, 3)
            for g in _BUBBLE_FRAMES
        ),
        "dragon_fireball": tuple(
            render_grid(g, {"O": o, "r": (228, 42, 30), "f": (255, 118, 32), "y": (255, 224, 72), "w": (255, 255, 234)}, 3)
            for g in _DRAGON_FIRE_FRAMES
        ),
        "star_shuriken": tuple(
            render_grid(g, {"O": o, "p": (255, 122, 196), "y": (255, 226, 92), "w": (255, 252, 244)}, 3)
            for g in _SHURIKEN_FRAMES
        ),
        "frost_carrot": tuple(
            render_grid(g, {"O": o, "g": (86, 216, 134), "c": (106, 224, 255), "w": (236, 254, 255), "o": (255, 148, 56)}, 3)
            for g in _FROST_CARROT_FRAMES
        ),
    }
    left = {
        k: tuple(pygame.transform.flip(frame, True, False) for frame in frames)
        for k, frames in right.items()
    }
    icons = {k: pygame.transform.scale(frames[0], (22, 22)) for k, frames in right.items()}
    return right, left, icons
