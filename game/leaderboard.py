"""持久化 JSON 排行榜模块（支持 v3.0 十关最高关数记录，向下兼容 v2.0 存档）。"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from .config import MAX_ALTITUDE
from .themes import TOTAL_LEVELS

MAX_LEADERBOARD_ENTRIES = 10


def default_leaderboard_path() -> Path:
    """获取默认用户本地排行榜 JSON 文件路径。"""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "NailongWheelParkour" / "leaderboard.json"
    return Path.home() / ".nailong_wheel_parkour" / "leaderboard.json"


@dataclass(frozen=True)
class LeaderboardEntry:
    char_id: str
    char_name: str
    altitude: float
    reached_summit: bool
    score: int
    elapsed_time: float
    coins: int
    timestamp: str
    level_num: int = 1
    all_cleared: bool = False

    def sort_key(self) -> tuple[int, int, int, float, int, float]:
        """排序优先级：全十关通关优先 -> 最高关数降序 -> 当关登顶 -> 海拔降序 -> 积分降序 -> 用时升序。"""
        return (
            0 if self.all_cleared else 1,
            -int(self.level_num),
            0 if self.reached_summit else 1,
            -round(self.altitude, 2),
            -int(self.score),
            round(self.elapsed_time, 3),
        )

    @classmethod
    def from_dict(cls, raw: dict) -> "LeaderboardEntry":
        alt = float(raw.get("altitude", 0.0))
        lvl = max(1, min(TOTAL_LEVELS, int(raw.get("level_num", 1))))
        reached = bool(raw.get("reached_summit", alt >= MAX_ALTITUDE))
        all_cleared = bool(raw.get("all_cleared", lvl >= TOTAL_LEVELS and reached))
        return cls(
            char_id=str(raw.get("char_id", "naishu")),
            char_name=str(raw.get("char_name", "奶鼠")),
            altitude=round(max(0.0, min(MAX_ALTITUDE, alt)), 2),
            reached_summit=reached,
            score=max(0, int(raw.get("score", 0))),
            elapsed_time=round(max(0.0, float(raw.get("elapsed_time", 0.0))), 2),
            coins=max(0, int(raw.get("coins", 0))),
            timestamp=str(raw.get("timestamp", "")),
            level_num=lvl,
            all_cleared=all_cleared,
        )


class LeaderboardManager:
    """管理本地 Top 10 排行榜的读取、排序、截断与持久化写入。"""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_leaderboard_path()
        self.entries: list[LeaderboardEntry] = []
        self.load()

    def load(self) -> list[LeaderboardEntry]:
        if not self.path.is_file():
            self.entries = []
            return self.entries
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            raw_list = data.get("entries", []) if isinstance(data, dict) else data
            parsed = [
                LeaderboardEntry.from_dict(item)
                for item in raw_list
                if isinstance(item, dict)
            ]
            parsed.sort(key=lambda e: e.sort_key())
            self.entries = parsed[:MAX_LEADERBOARD_ENTRIES]
        except Exception:
            self.entries = []
        return self.entries

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"version": 3, "entries": [asdict(e) for e in self.entries]}
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self.path)
        except Exception:
            pass

    def record_run(
        self,
        *,
        char_id: str,
        char_name: str,
        altitude: float,
        score: int,
        elapsed_time: float,
        coins: int,
        level_num: int = 1,
        all_cleared: bool = False,
        timestamp: str | None = None,
    ) -> tuple[int | None, bool]:
        clamped_alt = round(max(0.0, min(MAX_ALTITUDE, altitude)), 2)
        clamped_lvl = max(1, min(TOTAL_LEVELS, int(level_num)))
        reached = clamped_alt >= MAX_ALTITUDE
        entry = LeaderboardEntry(
            char_id=char_id,
            char_name=char_name,
            altitude=clamped_alt,
            reached_summit=reached,
            score=max(0, int(score)),
            elapsed_time=round(max(0.0, float(elapsed_time)), 2),
            coins=max(0, int(coins)),
            timestamp=timestamp or datetime.now().strftime("%Y-%m-%d %H:%M"),
            level_num=clamped_lvl,
            all_cleared=bool(all_cleared),
        )

        tagged = [(e, False) for e in self.entries]
        tagged.append((entry, True))
        tagged.sort(key=lambda item: item[0].sort_key())
        top = tagged[:MAX_LEADERBOARD_ENTRIES]

        self.entries = [item[0] for item in top]
        self.save()

        rank: int | None = None
        for idx, (_, is_current) in enumerate(top, start=1):
            if is_current:
                rank = idx
                break
        return rank, (rank == 1)
