# coding=utf-8
"""新闻源报道时间归一化工具。

热榜接口多数平台没有逐条发布时间，只有顶层 updatedTime；
本模块把条目 extra.date / 源 updatedTime 统一成 MySQL 本地时间。
"""

from __future__ import annotations

from datetime import datetime
from hashlib import sha1
from typing import Any, Optional

from bigdata.common.timeutil import get_zone


def report_item_key(
    platform_id: str,
    crawl_date: str,
    url: str,
    mobile_url: str,
    title: str,
) -> str:
    """与 API SQL 的 SHA1(CONCAT_WS('|', platform_id, dt, url/mobile/title)) 保持一致。"""
    target = (url or "").strip() or (mobile_url or "").strip() or (title or "").strip()
    raw = f"{(platform_id or '').strip()}|{(crawl_date or '').strip()}|{target}"
    return sha1(raw.encode("utf-8")).hexdigest()


def parse_published_at(value: Any, timezone: str = "Asia/Shanghai") -> Optional[datetime]:
    """解析条目自身的发布时间字符串（如 2026-12-21 07:24:06）。"""
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    tz = get_zone(timezone)
    text = raw.replace("Z", "+00:00").replace(" ", "T", 1)
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    else:
        dt = dt.astimezone(tz)
    return dt.replace(tzinfo=None, second=dt.second, microsecond=0)


def parse_updated_time(value: Any, timezone: str = "Asia/Shanghai") -> Optional[datetime]:
    """解析 NewsNow 顶层 updatedTime（毫秒时间戳或秒/ISO）。"""
    if value is None or value == "":
        return None
    tz = get_zone(timezone)
    try:
        if isinstance(value, (int, float)) or str(value).isdigit():
            number = float(value)
            if number > 1e12:
                number /= 1000.0
            return datetime.fromtimestamp(number, tz).replace(tzinfo=None, microsecond=0)
    except (TypeError, ValueError, OSError):
        return None
    parsed = parse_published_at(value, timezone)
    return parsed
