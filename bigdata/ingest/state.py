# coding=utf-8
"""Producer 增量水位。

按日期记录已处理的最大 rank_history.id，重启后从断点继续。
同一 Producer 只能单实例运行（不做文件锁，课程场景够用）。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, Union


class JsonState:
    def __init__(self, path: Union[str, Path]):
        self.path = Path(path)
        self.data: Dict[str, int] = self._load()

    def _load(self) -> Dict[str, int]:
        if not self.path.exists():
            return {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(raw, dict):
            return {}
        result: Dict[str, int] = {}
        for key, value in raw.items():
            try:
                result[str(key)] = int(value)
            except (TypeError, ValueError):
                continue
        return result

    def get_last_id(self, crawl_date: str) -> int:
        return self.data.get(crawl_date, 0)

    def set_last_id(self, crawl_date: str, history_id: int) -> None:
        self.data[crawl_date] = int(history_id)
        self._save()

    def reset(self) -> None:
        self.data = {}
        self._save()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp_path.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        os.replace(tmp_path, self.path)
