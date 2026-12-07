# coding=utf-8
"""读取 TrendRadar 的 SQLite 观测数据。

TrendRadar 每小时把抓取结果写入 `output/news/YYYY-MM-DD.db`：
- `news_items` 保存标题、平台、URL 等基础信息；
- `rank_history` 保存每次抓取的排名观测。

本模块以 `rank_history.id` 为增量水位，产出统一 `NewsEvent`。
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Iterator, List, Optional, Tuple
from urllib.parse import quote

from bigdata.common.schema import NewsEvent, build_event_id, normalize_crawl_time
from bigdata.common.timeutil import DEFAULT_TIMEZONE, now_iso, to_event_time
from bigdata.ingest.sentiment import analyze_sentiment
from bigdata.ingest.tokenizer import tokenize

_DB_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})\.db$")

_OBSERVATION_SQL = """
SELECT
    rh.id AS history_id,
    rh.crawl_time AS crawl_time,
    ni.title AS title,
    ni.platform_id AS platform_id,
    COALESCE(p.name, ni.platform_id) AS platform_name,
    rh.rank AS rank,
    COALESCE(ni.url, '') AS url,
    COALESCE(ni.mobile_url, '') AS mobile_url,
    COALESCE(ni.first_crawl_time, '') AS first_crawl_time
FROM rank_history rh
JOIN news_items ni ON ni.id = rh.news_item_id
LEFT JOIN platforms p ON p.id = ni.platform_id
WHERE rh.id > ? AND TRIM(ni.title) != ''
"""


@dataclass
class ObservationRow:
    history_id: int
    crawl_time: str
    title: str
    platform_id: str
    platform_name: str
    rank: int
    url: str
    mobile_url: str
    first_crawl_time: str


@dataclass
class EventBatch:
    events: List[NewsEvent]
    rows: int
    skipped: int
    max_history_id: int


def parse_db_date(db_path: Path) -> str:
    match = _DB_DATE_RE.search(Path(db_path).name)
    if not match:
        raise ValueError(f"无法从文件名解析日期: {Path(db_path).name}")
    return match.group(1)


def discover_db(
    directory: str = "output/news",
    crawl_date: Optional[str] = None,
) -> Path:
    """选择数据库：指定日期优先，否则取文件名最新的一个。"""
    base = Path(directory)
    if crawl_date:
        path = base / f"{crawl_date}.db"
        if not path.exists():
            raise FileNotFoundError(f"数据库不存在: {path}")
        return path

    files = sorted(base.glob("*.db"))
    if not files:
        raise FileNotFoundError(f"目录下没有数据库: {base}")
    return files[-1]


def read_observations(
    db_path: Path,
    after_id: int = 0,
    limit: Optional[int] = None,
) -> List[ObservationRow]:
    """读取 `rank_history.id > after_id` 的观测。"""
    db_file = Path(db_path)
    if not db_file.exists():
        raise FileNotFoundError(f"数据库不存在: {db_file}")

    sql = _OBSERVATION_SQL
    params: List[object] = [int(after_id)]
    if limit is not None and limit > 0:
        sql += " ORDER BY rh.id ASC LIMIT ?"
        params.append(int(limit))
    else:
        sql += " ORDER BY rh.id ASC"

    uri_path = quote(db_file.resolve().as_posix(), safe="/:")
    connection = sqlite3.connect(f"file:{uri_path}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(sql, params).fetchall()
    except sqlite3.OperationalError as exc:
        raise ValueError(f"读取 {db_file} 失败，请确认是 TrendRadar 数据库: {exc}") from exc
    finally:
        connection.close()

    return [
        ObservationRow(
            history_id=int(row["history_id"]),
            crawl_time=str(row["crawl_time"] or ""),
            title=str(row["title"] or ""),
            platform_id=str(row["platform_id"] or ""),
            platform_name=str(row["platform_name"] or ""),
            rank=int(row["rank"] or 0),
            url=str(row["url"] or ""),
            mobile_url=str(row["mobile_url"] or ""),
            first_crawl_time=str(row["first_crawl_time"] or ""),
        )
        for row in rows
    ]


def iter_observations(
    db_path: Path,
    batch_size: int = 1000,
) -> Iterator[ObservationRow]:
    """分页遍历整库，供回放器使用。"""
    last_id = 0
    while True:
        rows = read_observations(db_path, after_id=last_id, limit=batch_size)
        if not rows:
            return
        yield from rows
        last_id = rows[-1].history_id


def build_events(
    rows: Iterable[ObservationRow],
    crawl_date: str,
    timezone: str = DEFAULT_TIMEZONE,
    mode: str = "observation",
    tokenize_func: Callable[[str], List[str]] = tokenize,
    sentiment_func: Callable[[str], object] = analyze_sentiment,
) -> Tuple[List[NewsEvent], int]:
    """把观测行转换为事件；返回 (events, skipped)。"""
    if mode not in ("observation", "new-only"):
        raise ValueError(f"未知模式: {mode!r}，可选 observation / new-only")

    events: List[NewsEvent] = []
    skipped = 0
    ingest_ts = now_iso(timezone)

    for row in rows:
        try:
            crawl_time = normalize_crawl_time(row.crawl_time)
            first_crawl_time = (
                normalize_crawl_time(row.first_crawl_time)
                if row.first_crawl_time
                else ""
            )
            if mode == "new-only" and first_crawl_time != crawl_time:
                skipped += 1
                continue

            event_time = to_event_time(crawl_date, crawl_time, timezone)
            sentiment = sentiment_func(row.title)
            events.append(
                NewsEvent(
                    event_id=build_event_id(
                        row.platform_id,
                        row.url,
                        row.title,
                        event_time,
                        row.rank,
                    ),
                    event_time=event_time,
                    crawl_date=crawl_date,
                    crawl_time=crawl_time,
                    platform_id=row.platform_id,
                    platform_name=row.platform_name,
                    title=row.title,
                    url=row.url,
                    mobile_url=row.mobile_url,
                    rank=row.rank,
                    sentiment=sentiment,  # type: ignore[arg-type]
                    tokens=tokenize_func(row.title),
                    ingest_ts=ingest_ts,
                )
            )
        except (TypeError, ValueError):
            skipped += 1

    return events, skipped


def read_batch(
    db_path: Path,
    after_id: int = 0,
    limit: Optional[int] = None,
    timezone: str = DEFAULT_TIMEZONE,
    mode: str = "observation",
) -> EventBatch:
    """读取一批观测并转换为事件。"""
    rows = read_observations(db_path, after_id=after_id, limit=limit)
    max_history_id = max((row.history_id for row in rows), default=after_id)
    events, skipped = build_events(
        rows,
        crawl_date=parse_db_date(db_path),
        timezone=timezone,
        mode=mode,
    )
    return EventBatch(
        events=events,
        rows=len(rows),
        skipped=skipped,
        max_history_id=max_history_id,
    )
