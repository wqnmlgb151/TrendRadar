# coding=utf-8
"""事件契约。

Producer 把 TrendRadar 的每次抓取观测转换成 NewsEvent，
以 JSON 写入 Kafka；HDFS / Hive / Spark 全部复用该结构。
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

SCHEMA_VERSION = 1
SENTIMENT_LABELS = ("positive", "neutral", "negative")
_CRAWL_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def normalize_crawl_time(value: str) -> str:
    """把 TrendRadar 的 HH-MM 或 HH:MM 统一成 HH:MM。"""
    raw = (value or "").strip().replace("-", ":")
    if not _CRAWL_TIME_RE.match(raw):
        raise ValueError(f"非法 crawl_time: {value!r}，期望 HH:MM 或 HH-MM")
    return raw


def build_event_id(
    platform_id: str,
    url: str,
    title: str,
    event_time: str,
    rank: int,
) -> str:
    """生成稳定事件 ID。

    同一次抓取观测重复投递时 event_id 相同，供 DWD 去重；
    时间或排名变化会被视为新的观测。
    """
    key = "|".join(
        [
            (platform_id or "").strip(),
            (url or "").strip(),
            (title or "").strip(),
            (event_time or "").strip(),
            str(int(rank)),
        ]
    )
    return hashlib.sha1(key.encode("utf-8")).hexdigest()


@dataclass
class Sentiment:
    """初步情感结果。"""

    label: str = "neutral"
    score: float = 0.0
    method: str = "lexicon"

    def __post_init__(self) -> None:
        if self.label not in SENTIMENT_LABELS:
            raise ValueError(
                f"非法情感标签: {self.label!r}，可选: {', '.join(SENTIMENT_LABELS)}"
            )
        self.score = float(self.score)
        if not -1.0 <= self.score <= 1.0:
            raise ValueError(f"情感分数必须在 [-1, 1] 内: {self.score}")
        if not self.method:
            raise ValueError("情感方法不能为空")

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "Sentiment":
        if not data:
            return cls()
        return cls(
            label=data.get("label", "neutral"),
            score=float(data.get("score", 0.0)),
            method=data.get("method", "lexicon"),
        )


@dataclass
class NewsEvent:
    """Kafka 中的统一新闻事件。"""

    event_id: str
    event_time: str
    crawl_date: str
    crawl_time: str
    platform_id: str
    platform_name: str
    title: str
    url: str = ""
    mobile_url: str = ""
    rank: int = 0
    source: str = "trendradar"
    schema_version: int = SCHEMA_VERSION
    sentiment: Sentiment = field(default_factory=Sentiment)
    tokens: List[str] = field(default_factory=list)
    ingest_ts: str = ""

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        """校验必填字段与格式；失败抛 ValueError。"""
        if self.schema_version != SCHEMA_VERSION:
            raise ValueError(
                f"不支持的事件版本: {self.schema_version}，当前为 {SCHEMA_VERSION}"
            )
        if not (self.event_id or "").strip():
            raise ValueError("event_id 不能为空")
        if not (self.platform_id or "").strip():
            raise ValueError("platform_id 不能为空")
        if not (self.title or "").strip():
            raise ValueError("title 不能为空")
        if not (self.crawl_date or "").strip():
            raise ValueError("crawl_date 不能为空")

        self.crawl_time = normalize_crawl_time(self.crawl_time)

        try:
            event_dt = datetime.fromisoformat(self.event_time)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"event_time 必须是 ISO 8601 字符串: {self.event_time!r}"
            ) from exc
        if event_dt.tzinfo is None:
            raise ValueError("event_time 必须带时区，例如 2025-12-07T10:33:00+08:00")

        if isinstance(self.rank, bool) or not isinstance(self.rank, int) or self.rank < 0:
            raise ValueError(f"rank 必须是非负整数: {self.rank!r}")

        if not isinstance(self.sentiment, Sentiment):
            raise ValueError("sentiment 必须是 Sentiment 实例")
        if not isinstance(self.tokens, list) or any(
            not isinstance(token, str) for token in self.tokens
        ):
            raise ValueError("tokens 必须是字符串列表")

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, separators=(",", ":"))

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NewsEvent":
        sentiment_data = data.get("sentiment")
        sentiment = (
            sentiment_data
            if isinstance(sentiment_data, Sentiment)
            else Sentiment.from_dict(sentiment_data)
        )
        return cls(
            event_id=data.get("event_id", ""),
            event_time=data.get("event_time", ""),
            crawl_date=data.get("crawl_date", ""),
            crawl_time=data.get("crawl_time", ""),
            platform_id=data.get("platform_id", ""),
            platform_name=data.get("platform_name", ""),
            title=data.get("title", ""),
            url=data.get("url", ""),
            mobile_url=data.get("mobile_url", ""),
            rank=data.get("rank", 0),
            source=data.get("source", "trendradar"),
            schema_version=int(data.get("schema_version", SCHEMA_VERSION)),
            sentiment=sentiment,
            tokens=list(data.get("tokens") or []),
            ingest_ts=data.get("ingest_ts", ""),
        )

    @classmethod
    def from_json(cls, payload: str) -> "NewsEvent":
        return cls.from_dict(json.loads(payload))


def serialize_events(events: Iterable[NewsEvent]) -> List[str]:
    """批量序列化，便于 Producer 统一编码。"""
    return [event.to_json() for event in events]
