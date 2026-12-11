# coding=utf-8
"""统一事件构造。

SQLite 读取、独立采集、回放都通过这里组装 NewsEvent，
避免字段映射、ID 生成、情感与分词在多个入口各写一遍。
"""

from __future__ import annotations

from typing import List, Optional

from bigdata.common.schema import NewsEvent, Sentiment, build_event_id
from bigdata.ingest.sentiment import analyze_sentiment
from bigdata.ingest.tokenizer import tokenize


def make_event(
    *,
    platform_id: str,
    platform_name: str,
    title: str,
    url: str,
    mobile_url: str,
    rank: int,
    event_time: str,
    crawl_date: str,
    crawl_time: str,
    ingest_ts: str,
    sentiment: Optional[Sentiment] = None,
    tokens: Optional[List[str]] = None,
) -> NewsEvent:
    """按统一规则构造事件；调用方可注入已算好的情感/分词。"""
    return NewsEvent(
        event_id=build_event_id(platform_id, url, title, event_time, rank),
        event_time=event_time,
        crawl_date=crawl_date,
        crawl_time=crawl_time,
        platform_id=platform_id,
        platform_name=platform_name,
        title=title,
        url=url,
        mobile_url=mobile_url,
        rank=rank,
        sentiment=sentiment if sentiment is not None else analyze_sentiment(title),
        tokens=tokens if tokens is not None else tokenize(title),
        ingest_ts=ingest_ts,
    )
