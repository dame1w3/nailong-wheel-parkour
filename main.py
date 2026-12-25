"""奶龙独轮车：百米爬升跑酷 — 桌面端入口文件。"""

from __future__ import annotations

import argparse
import sys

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
