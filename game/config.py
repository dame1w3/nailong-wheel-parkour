"""v2.0 像素马里奥风百米攀登跑酷 — 核心常量、平台物理参数与海拔生态配色。"""

from __future__ import annotations

WINDOW_TITLE = "奶龙独轮车 v2.0：像素百米攀登"
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60

# 像素网格与瓦片尺寸（16x16 原始像素经 3x 最近邻放大为 48x48）
PIXEL_SCALE = 3
TILE_SIZE = 48

# 海拔换算：世界 Y 轴向上为负，起点地面在 Y=0，每向上 48px = 1m，100m 峰顶在 Y=-4800
WORLD_START_Y = 0.0
PIXELS_PER_METER = 48.0
MAX_ALTITUDE = 100.0
CHECKPOINT_ALTITUDES = (25, 50, 75)
MILESTONES = (25, 50, 75, 100)

# 生命值与无敌帧（v2.0 升级为 7 颗像素爱心）
MAX_HP = 7
INVULN_DURATION = 1.6

# 金币与道具系统（每 10 金币生成 1 个随机强化道具）
COINS_PER_POWERUP = 10
COIN_SCORE = 50
POWERUP_PICKUP_SCORE = 150
HEAL_FULL_BONUS_SCORE = 300
SPEED_BOOST_DURATION = 6.0
SHIELD_DURATION = 8.0
SHIELD_BREAK_INVULN = 1.1

# 2D 横版马里奥式平台跳跃物理
GRAVITY = 1920.0
FAST_FALL_ACCEL = 1900.0
MAX_FALL_SPEED = 900.0

MOVE_SPEED = 325.0
SPEED_BOOST_MULT = 1.42
GROUND_ACCEL = 2300.0
GROUND_FRICTION = 1950.0
AIR_ACCEL = 1550.0
AIR_DRAG = 380.0

JUMP_VELOCITY = -690.0
DOUBLE_JUMP_VELOCITY = -625.0
SPRING_VELOCITY = -980.0
SPEED_JUMP_MULT = 1.12
JUMP_CUT_MULT = 0.52  # 松开跳跃键时可变跳跃高度收束

COYOTE_TIME = 0.12
JUMP_BUFFER_TIME = 0.14
MAX_JUMPS = 2
DROP_THROUGH_TIME = 0.22

# 玩家碰撞盒（对应站在像素独轮车上的小动物）
PLAYER_W = 34.0
PLAYER_H = 66.0
WHEEL_RADIUS = 18.0

# 复古像素界面配色
OUTLINE_DARK = (43, 27, 14)       # #2B1B0E 头像同款深棕像素描边
CREAM_WHITE = (255, 250, 232)
CREAM_PANEL = (252, 241, 206)
PANEL_SHADOW = (212, 186, 134)
GOLD_ACCENT = (255, 212, 64)
COIN_GOLD = (255, 216, 74)
CORAL_RED = (232, 72, 72)
MINT_GREEN = (92, 214, 140)
SKY_BLUE = (92, 148, 252)
SHIELD_CYAN = (96, 224, 255)
SPEED_AMBER = (255, 176, 48)


def altitude_from_y(world_y: float) -> float:
    """将世界 Y 坐标换算为 [0, 100] 米海拔高度。"""
    meters = (WORLD_START_Y - world_y) / PIXELS_PER_METER
    return max(0.0, min(MAX_ALTITUDE, meters))


def y_from_altitude(altitude_m: float) -> float:
    """将米制海拔高度换算为世界 Y 坐标。"""
    return WORLD_START_Y - altitude_m * PIXELS_PER_METER


def lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def lerp_color(
    c1: tuple[int, int, int],
    c2: tuple[int, int, int],
    t: float,
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


# 海拔阶段像素生态配色（0-35m 晴空像素麓 -> 35-70m 云海像素阶 -> 70-100m 星耀黄金巅）
BIOMES = (
    {
        "name": "晴空像素麓",
        "min_alt": 0.0,
        "sky_top": (84, 146, 250),
        "sky_mid": (132, 188, 255),
        "sky_bottom": (196, 232, 255),
        "far_hill": (84, 168, 120),
        "near_hill": (54, 142, 86),
        "hill_hi": (116, 204, 128),
        "cloud_main": (255, 255, 255),
        "cloud_shade": (208, 230, 252),
        "stars_alpha": 0,
    },
    {
        "name": "云海像素阶",
        "min_alt": 35.0,
        "sky_top": (76, 98, 188),
        "sky_mid": (134, 132, 214),
        "sky_bottom": (218, 194, 240),
        "far_hill": (110, 114, 176),
        "near_hill": (82, 86, 146),
        "hill_hi": (148, 152, 212),
        "cloud_main": (252, 242, 255),
        "cloud_shade": (198, 184, 228),
        "stars_alpha": 90,
    },
    {
        "name": "星耀黄金巅",
        "min_alt": 70.0,
        "sky_top": (36, 38, 92),
        "sky_mid": (92, 68, 138),
        "sky_bottom": (236, 172, 108),
        "far_hill": (148, 104, 118),
        "near_hill": (118, 76, 88),
        "hill_hi": (244, 192, 110),
        "cloud_main": (255, 238, 198),
        "cloud_shade": (216, 168, 126),
        "stars_alpha": 255,
    },
)


def get_biome_palette(altitude: float) -> dict:
    """根据当前海拔平滑插值像素天空、远山、云层与星光透明度。"""
    alt = max(0.0, min(MAX_ALTITUDE, altitude))
    if alt < 35.0:
        t = max(0.0, (alt - 25.0) / 10.0)
        b1, b2 = BIOMES[0], BIOMES[1]
        zone_name = BIOMES[0]["name"]
    elif alt < 70.0:
        t = max(0.0, (alt - 60.0) / 10.0)
        b1, b2 = BIOMES[1], BIOMES[2]
        zone_name = BIOMES[1]["name"]
    else:
        t = 0.0
        b1, b2 = BIOMES[2], BIOMES[2]
        zone_name = BIOMES[2]["name"]

    result: dict = {"name": zone_name}
    for key in (
        "sky_top",
        "sky_mid",
        "sky_bottom",
        "far_hill",
        "near_hill",
        "hill_hi",
        "cloud_main",
        "cloud_shade",
    ):
        result[key] = lerp_color(b1[key], b2[key], t)
    result["stars_alpha"] = int(lerp(b1["stars_alpha"], b2["stars_alpha"], t))
    return result
