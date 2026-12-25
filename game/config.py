"""游戏核心常量、物理参数、地形几何与海拔生态配色。"""

from __future__ import annotations

WINDOW_TITLE = "奶龙独轮车：百米爬升跑酷"
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60

# 海拔与里程碑配置
MAX_ALTITUDE = 100.0
MILESTONES = (25, 50, 75, 100)

# 3 条爬升跑道（0=上轨, 1=中轨, 2=下轨）
NUM_LANES = 3
LANE_NAMES = ("上轨", "中轨", "下轨")
LANE_BASE_Y = (472.0, 554.0, 636.0)
LANE_SPACING = 82.0
# 跑道从左向右自然上坡的斜率（每向右 1px，屏幕 Y 减小 0.115px）
SLOPE_DY_PER_PX = -0.115

# 玩家移动与独轮车物理
PLAYER_DEFAULT_X = 320.0
PLAYER_MIN_X = 165.0
PLAYER_MAX_X = 560.0
PLAYER_HORIZ_ACCEL = 980.0
PLAYER_HORIZ_RETURN = 340.0
WHEEL_RADIUS = 22.0

# 跳跃参数（手感爽快，含土狼时间、跳跃缓冲、二段跳）
GRAVITY = 2550.0
JUMP_VELOCITY = 840.0
DOUBLE_JUMP_VELOCITY = 720.0
BOOST_JUMP_VELOCITY = 980.0
COYOTE_TIME = 0.11
JUMP_BUFFER_TIME = 0.14
MAX_JUMPS = 2

# 速度与海拔换算（正常游玩约 55~70 秒登顶 100m）
BASE_SCROLL_SPEED = 355.0
MAX_SCROLL_SPEED = 495.0
BRAKE_SPEED_MULT = 0.68
ACCEL_SPEED_MULT = 1.32
METERS_PER_PIXEL = 1.0 / 265.0
BOOST_ALTITUDE_BONUS = 2.5

# 生命值与无敌帧
MAX_HP = 3
INVULN_DURATION = 1.65

# 通用暖色系描边与界面配色
OUTLINE_DARK = (74, 53, 40)
CREAM_WHITE = (255, 251, 242)
CREAM_PANEL = (255, 248, 232)
GOLD_ACCENT = (255, 198, 66)
CORAL_RED = (242, 92, 92)
MINT_GREEN = (98, 206, 152)
SKY_BLUE = (95, 180, 245)


def track_surface_y(x: float, lane_f: float) -> float:
    """计算指定屏幕横坐标 x 与浮点轨道 lane_f（0~2）上的跑道路面 Y 坐标。"""
    base_y = LANE_BASE_Y[0] + lane_f * LANE_SPACING
    return base_y + x * SLOPE_DY_PER_PX


def lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


# 海拔阶段生态定义（0-35m 晴空山麓 -> 35-70m 云海古阶 -> 70-100m 金色天巅）
BIOMES = (
    {
        "name": "晴空山麓",
        "min_alt": 0.0,
        "sky_top": (84, 178, 246),
        "sky_bottom": (222, 245, 255),
        "sun_color": (255, 236, 150),
        "far_hill": (140, 198, 178),
        "mid_hill": (108, 176, 134),
        "near_hill": (88, 156, 108),
        "cloud_color": (255, 253, 248),
        "track_top": (244, 219, 178),
        "track_side": (196, 156, 110),
        "track_edge": (255, 238, 206),
    },
    {
        "name": "云海古阶",
        "min_alt": 35.0,
        "sky_top": (92, 136, 218),
        "sky_bottom": (226, 218, 248),
        "sun_color": (255, 224, 178),
        "far_hill": (146, 158, 208),
        "mid_hill": (122, 136, 186),
        "near_hill": (104, 118, 166),
        "cloud_color": (246, 240, 255),
        "track_top": (214, 226, 236),
        "track_side": (142, 160, 182),
        "track_edge": (238, 246, 252),
    },
    {
        "name": "金色天巅",
        "min_alt": 70.0,
        "sky_top": (242, 150, 96),
        "sky_bottom": (255, 238, 184),
        "sun_color": (255, 248, 200),
        "far_hill": (236, 176, 126),
        "mid_hill": (218, 146, 102),
        "near_hill": (190, 118, 86),
        "cloud_color": (255, 245, 224),
        "track_top": (255, 234, 176),
        "track_side": (212, 166, 86),
        "track_edge": (255, 248, 214),
    },
)


def get_biome_palette(altitude: float) -> dict:
    """根据当前海拔平滑插值天空、山脉、云朵与跑道配色。"""
    alt = max(0.0, min(MAX_ALTITUDE, altitude))
    if alt < 35.0:
        # 25m~35m 平滑过渡到云海古阶
        t = max(0.0, (alt - 25.0) / 10.0)
        b1, b2 = BIOMES[0], BIOMES[1]
        zone_name = BIOMES[0]["name"]
    elif alt < 70.0:
        # 60m~70m 平滑过渡到金色天巅
        t = max(0.0, (alt - 60.0) / 10.0)
        b1, b2 = BIOMES[1], BIOMES[2]
        zone_name = BIOMES[1]["name"]
    else:
        t = 0.0
        b1, b2 = BIOMES[2], BIOMES[2]
        zone_name = BIOMES[2]["name"]

    result = {"name": zone_name}
    for key in (
        "sky_top",
        "sky_bottom",
        "sun_color",
        "far_hill",
        "mid_hill",
        "near_hill",
        "cloud_color",
        "track_top",
        "track_side",
        "track_edge",
    ):
        result[key] = lerp_color(b1[key], b2[key], t)
    return result
