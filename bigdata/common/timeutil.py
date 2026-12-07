# coding=utf-8
"""时间处理工具：把 TrendRadar 的日期 + HH-MM 转成带时区的 ISO 时间。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone as datetime_timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from bigdata.common.schema import normalize_crawl_time

DEFAULT_TIMEZONE = "Asia/Shanghai"

# Windows 默认没有系统 tzdata；为课程常用时区提供固定偏移兜底。
_FIXED_OFFSET_HOURS = {
    "UTC": 0,
    "Etc/UTC": 0,
    "Asia/Shanghai": 8,
    "Asia/Hong_Kong": 8,
    "Asia/Singapore": 8,
    "Asia/Tokyo": 9,
}


def get_zone(timezone: str = DEFAULT_TIMEZONE) -> tzinfo:
    try:
        return ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError):
        hours = _FIXED_OFFSET_HOURS.get(timezone)
        if hours is None:
            raise ValueError(
                f"未知时区: {timezone!r}；Windows 上可安装 tzdata，"
                f"或使用 {', '.join(_FIXED_OFFSET_HOURS)}"
            )
        return datetime_timezone(timedelta(hours=hours))


class EventTimeFactory:
    """同一批事件共享日期与时区解析，只对每条记录做 replace。"""

    def __init__(self, crawl_date: str, timezone: str = DEFAULT_TIMEZONE):
        try:
            self._day = datetime.strptime(crawl_date, "%Y-%m-%d")
        except (TypeError, ValueError) as exc:
            raise ValueError(f"非法 crawl_date: {crawl_date!r}，期望 YYYY-MM-DD") from exc
        self._tz = get_zone(timezone)

    def at(self, crawl_time: str) -> str:
        hhmm = normalize_crawl_time(crawl_time)
        hour, minute = (int(part) for part in hhmm.split(":"))
        return self._day.replace(hour=hour, minute=minute, tzinfo=self._tz).isoformat()


def to_event_time(
    crawl_date: str,
    crawl_time: str,
    timezone: str = DEFAULT_TIMEZONE,
) -> str:
    """把 `2025-12-07` + `10-33` 转成 `2025-12-07T10:33:00+08:00`。"""
    return EventTimeFactory(crawl_date, timezone).at(crawl_time)


def now_iso(timezone: str = DEFAULT_TIMEZONE) -> str:
    """当前时间（带时区，精确到秒）。"""
    return datetime.now(get_zone(timezone)).isoformat(timespec="seconds")
