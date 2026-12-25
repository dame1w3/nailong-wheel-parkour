"""Windows 中文字体自动解析与缓存，避免中文界面显示为方框乱码。"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import pygame

WINDOWS_FONT_CANDIDATES = (
    "msyhbd.ttc",  # 微软雅黑粗体（清晰圆润，UI首选）
    "msyh.ttc",    # 微软雅黑常规
    "simhei.ttf",  # 黑体
    "Dengb.ttf",   # 等线粗体
    "Deng.ttf",    # 等线
    "simsun.ttc",  # 宋体
)

REGULAR_FONT_CANDIDATES = (
    "msyh.ttc",
    "simhei.ttf",
    "Deng.ttf",
    "simsun.ttc",
    "msyhbd.ttc",
)


def resolve_chinese_font_path(bold: bool = False) -> str | None:
    """从 Windows Fonts 目录查找可用的中文字体路径，找不到时返回 None。"""
    win_dir = os.environ.get("WINDIR", r"C:\Windows")
    font_dirs = [
        Path(win_dir) / "Fonts",
        Path(r"C:\Windows\Fonts"),
        Path.home() / "AppData" / "Local" / "Microsoft" / "Windows" / "Fonts",
    ]
    candidates = WINDOWS_FONT_CANDIDATES if bold else REGULAR_FONT_CANDIDATES
    for directory in font_dirs:
        if not directory.exists():
            continue
        for filename in candidates:
            candidate = directory / filename
            if candidate.is_file():
                return str(candidate)
    return None


class FontManager:
    """字体缓存管理器，按字号与粗体状态复用 pygame.font.Font 对象。"""

    def __init__(self) -> None:
        self._cache: dict[tuple[int, bool], pygame.font.Font] = {}
        self.regular_path = resolve_chinese_font_path(bold=False)
        self.bold_path = resolve_chinese_font_path(bold=True) or self.regular_path

    def get(self, size: int, bold: bool = False) -> pygame.font.Font:
        key = (size, bold)
        if key in self._cache:
            return self._cache[key]

        if not pygame.font.get_init():
            pygame.font.init()

        font_path = self.bold_path if bold else self.regular_path
        font: pygame.font.Font
        if font_path:
            try:
                font = pygame.font.Font(font_path, size)
                if bold and font_path == self.regular_path:
                    font.set_bold(True)
            except Exception:
                font = pygame.font.SysFont("microsoftyahei,simhei,simsun", size, bold=bold)
        else:
            font = pygame.font.SysFont("microsoftyahei,simhei,simsun", size, bold=bold)

        self._cache[key] = font
        return font


@lru_cache(maxsize=1)
def get_font_manager() -> FontManager:
    return FontManager()
