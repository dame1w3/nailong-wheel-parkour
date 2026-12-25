"""持久化 JSON 排行榜模块（默认保存至 %LOCALAPPDATA%\\NailongWheelParkour\\leaderboard.json）。"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from .config import MAX_ALTITUDE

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

    def sort_key(self) -> tuple[int, float, int, float]:
        """排序优先级：登顶优先 -> 最高海拔降序 -> 最高积分降序 -> 最快用时升序。"""
        return (
            0 if self.reached_summit else 1,
            -round(self.altitude, 2),
            -int(self.score),
            round(self.elapsed_time, 3),
        )

    @classmethod
    def from_dict(cls, raw: dict) -> "LeaderboardEntry":
        alt = float(raw.get("altitude", 0.0))
        reached = bool(raw.get("reached_summit", alt >= MAX_ALTITUDE))
        return cls(
            char_id=str(raw.get("char_id", "naishu")),
            char_name=str(raw.get("char_name", "奶鼠")),
            altitude=round(max(0.0, min(MAX_ALTITUDE, alt)), 2),
            reached_summit=reached,
            score=max(0, int(raw.get("score", 0))),
            elapsed_time=round(max(0.0, float(raw.get("elapsed_time", 0.0))), 2),
            coins=max(0, int(raw.get("coins", 0))),
            timestamp=str(raw.get("timestamp", "")),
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
            payload = {"version": 2, "entries": [asdict(e) for e in self.entries]}
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self.path)
        except Exception:
            # 文件系统只读或权限受限时静默保护，绝不导致游戏崩溃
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
        timestamp: str | None = None,
    ) -> tuple[int | None, bool]:
        """
        记录一局成绩并持久化。
        返回 (rank, is_new_record)：
        - rank: 若进入 Top 10 则为 1~10 的名次，否则为 None。
        - is_new_record: 是否刷新了第 1 名纪录。
        """
        clamped_alt = round(max(0.0, min(MAX_ALTITUDE, altitude)), 2)
        entry = LeaderboardEntry(
            char_id=char_id,
            char_name=char_name,
            altitude=clamped_alt,
            reached_summit=clamped_alt >= MAX_ALTITUDE,
            score=max(0, int(score)),
            elapsed_time=round(max(0.0, float(elapsed_time)), 2),
            coins=max(0, int(coins)),
            timestamp=timestamp or datetime.now().strftime("%Y-%m-%d %H:%M"),
        )

        # 使用唯一对象身份精确追踪本次成绩的新排名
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
