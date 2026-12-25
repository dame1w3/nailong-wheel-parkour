"""奶龙独轮车 v3.1：专属技能武器与顺畅操控版 — 桌面端入口文件。"""

from __future__ import annotations

import argparse
import os
import sys

# 在初始化 Pygame/SDL2 之前禁用 Windows IME 候选窗弹出，避免拦截 WASD/JKL
os.environ.setdefault("SDL_IME_SHOW_UI", "0")

from game.engine import GameEngine, run_smoke_test


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="奶龙独轮车：百米爬升跑酷")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="以无头模式执行多状态冒烟验证并在通过后返回退出码 0",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.smoke_test:
        return run_smoke_test()

    engine = GameEngine(sound_enabled=True)
    engine.run_desktop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
