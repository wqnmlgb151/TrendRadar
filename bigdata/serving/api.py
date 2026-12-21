# coding=utf-8
"""FastAPI 查询服务与大屏静态资源。

启动（VM）:
    bash infra/scripts/run_api.sh
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from bigdata.common.settings import Settings
from bigdata.common.timeutil import get_zone
from bigdata.serving.collector import COLLECTOR
from bigdata.serving.db import query, query_one

STATIC_DIR = Path(__file__).resolve().parent / "static"

@asynccontextmanager
async def lifespan(_app: FastAPI):
    COLLECTOR.start()
    try:
        yield
    finally:
        COLLECTOR.stop()


app = FastAPI(title="TrendRadar BigData API", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.middleware("http")
async def no_cache_dashboard_assets(request: Request, call_next):
    """首页与静态资源不缓存，避免浏览器继续使用旧版 JS/CSS。"""
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


def generated_at(settings: Settings) -> str:
    return datetime.now(get_zone(settings.timezone)).isoformat(timespec="seconds")


def latest_dt(table: str, dt: Optional[str]) -> str:
    if dt:
        return dt
    row = query_one(f"SELECT MAX(dt) AS dt FROM {table}")
    return row["dt"] if row and row["dt"] else ""


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> Dict[str, Any]:
    settings = Settings.from_env()
    row = query_one(
        """
        SELECT
          (SELECT COUNT(*) FROM rt_hotword_window) AS hotword_rows,
          (SELECT COUNT(*) FROM rt_sentiment_window) AS sentiment_rows,
          (SELECT COUNT(*) FROM rt_news_feed) AS news_rows,
          (SELECT COUNT(*) FROM ads_platform_activity) AS platform_rows,
          (SELECT COUNT(*) FROM ads_topic_cluster) AS topic_rows
        """,
        settings=settings,
    )
    return {
        "ok": True,
        "time": generated_at(settings),
        "db": row or {},
    }


def _iso_ts(value: Optional[float], settings: Settings) -> Optional[str]:
    if value is None:
        return None
    return datetime.fromtimestamp(value, get_zone(settings.timezone)).isoformat(timespec="seconds")


def _collector_payload(settings: Settings) -> Dict[str, Any]:
    snap = COLLECTOR.snapshot()
    return {
        "time": generated_at(settings),
        "interval_minutes": snap["interval_minutes"],
        "next_run_at": _iso_ts(snap["next_run_at"], settings),
        "last_run_at": _iso_ts(snap["last_run_at"], settings),
        "last_finished_at": _iso_ts(snap["last_finished_at"], settings),
        "running": snap["running"],
        "last_status": snap["last_status"],
        "last_message": snap["last_message"],
        "options": snap["options"],
        "min_interval": snap["min_interval"],
        "max_interval": snap["max_interval"],
    }


@app.get("/api/config/collect")
def get_collect_config() -> Dict[str, Any]:
    settings = Settings.from_env()
    return _collector_payload(settings)


@app.post("/api/config/collect")
def set_collect_config(
    interval_minutes: int = Query(..., ge=1, le=120),
) -> Dict[str, Any]:
    settings = Settings.from_env()
    COLLECTOR.set_interval(interval_minutes)
    return _collector_payload(settings)


def _parse_local_dt(value: str, settings: Settings) -> datetime:
    raw = (value or "").strip().replace(" ", "T")
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"非法时间: {value!r}") from exc
    tz = get_zone(settings.timezone)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    else:
        dt = dt.astimezone(tz)
    return dt.replace(tzinfo=None, second=0, microsecond=0)


def _resolve_range(
    minutes: Optional[int],
    start: Optional[str],
    end: Optional[str],
    settings: Settings,
) -> tuple[datetime, datetime, str]:
    """返回 MySQL 本地 naive 时间范围。"""
    if start or end:
        if not (start and end):
            raise HTTPException(status_code=400, detail="start 和 end 必须同时提供")
        start_dt = _parse_local_dt(start, settings)
        end_dt = _parse_local_dt(end, settings)
        if start_dt >= end_dt:
            raise HTTPException(status_code=400, detail="统计窗口开始时间必须早于结束时间")
        if end_dt - start_dt > timedelta(days=366):
            raise HTTPException(status_code=400, detail="统计窗口最长 366 天")
        return start_dt, end_dt, "range"
    span = int(minutes or 30)
    tz = get_zone(settings.timezone)
    end_dt = datetime.now(tz).replace(second=0, microsecond=0, tzinfo=None)
    start_dt = end_dt - timedelta(minutes=span)
    return start_dt, end_dt, "relative"


def _window_payload(start_dt: datetime, end_dt: datetime) -> Dict[str, str]:
    return {
        "start_ts": start_dt.isoformat(timespec="seconds"),
        "end_ts": end_dt.isoformat(timespec="seconds"),
    }


@app.get("/api/realtime/hotwords")
def realtime_hotwords(
    limit: int = Query(20, ge=1, le=100),
    minutes: Optional[int] = Query(None, ge=1, le=43200),
    start: Optional[str] = None,
    end: Optional[str] = None,
) -> Dict[str, Any]:
    settings = Settings.from_env()
    win_start, win_end, mode = _resolve_range(minutes, start, end, settings)
    rows = query(
        """
        SELECT keyword, SUM(mention_count) AS mention_count
        FROM rt_hotword_window
        WHERE window_end >= %s AND window_end <= %s
          AND MOD(MINUTE(window_end), 5) = 0
          AND keyword NOT REGEXP '^[0-9]'
          AND keyword NOT IN ('为什么', '什么', '怎么', '如何', '哪些', '多少')
        GROUP BY keyword
        ORDER BY mention_count DESC
        LIMIT %s
        """,
        (win_start, win_end, limit),
        settings,
    )
    return {
        "time": generated_at(settings),
        "minutes": minutes,
        "mode": mode,
        "window": _window_payload(win_start, win_end),
        "items": rows,
    }


@app.get("/api/realtime/keywords")
def realtime_keywords(
    limit: int = Query(20, ge=1, le=100),
    minutes: Optional[int] = Query(None, ge=1, le=43200),
    start: Optional[str] = None,
    end: Optional[str] = None,
) -> Dict[str, Any]:
    settings = Settings.from_env()
    win_start, win_end, mode = _resolve_range(minutes, start, end, settings)
    rows = query(
        """
        SELECT keyword, SUM(mention_count) AS mention_count
        FROM rt_hotword_window
        WHERE window_end >= %s AND window_end <= %s
          AND MOD(MINUTE(window_end), 5) = 0
          AND keyword NOT REGEXP '^[0-9]'
          AND keyword REGEXP '[一-龥]'
          AND keyword NOT IN ('为什么', '什么', '怎么', '如何', '哪些', '多少',
                              '一人', '一切', '一周', '一年', '一次', '一起',
                              '七成', '万人', '万元', 'n年')
        GROUP BY keyword
        ORDER BY mention_count DESC
        LIMIT %s
        """,
        (win_start, win_end, limit),
        settings,
    )
    return {
        "time": generated_at(settings),
        "minutes": minutes,
        "mode": mode,
        "window": _window_payload(win_start, win_end),
        "items": rows,
    }


@app.get("/api/realtime/news")
def realtime_news(
    limit: int = Query(30, ge=1, le=200),
    platform: Optional[str] = None,
    keyword: Optional[str] = None,
    sentiment: Optional[str] = None,
    minutes: Optional[int] = Query(None, ge=1, le=1440),
) -> Dict[str, Any]:
    settings = Settings.from_env()
    clauses: List[str] = []
    params: List[Any] = []
    if platform:
        clauses.append("platform_id = %s")
        params.append(platform)
    if sentiment:
        clauses.append("sentiment_label = %s")
        params.append(sentiment)
    if keyword:
        clauses.append("title LIKE %s")
        params.append(f"%{keyword}%")
    if minutes:
        clauses.append(
            "event_time >= (SELECT MAX(event_time) FROM rt_news_feed) - INTERVAL %s MINUTE"
        )
        params.append(minutes)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = query(
        f"""
        SELECT event_id, event_time, crawl_date, crawl_time, platform_id, platform_name,
               title, url, mobile_url, news_rank,
               sentiment_label, sentiment_score, ingest_ts
        FROM rt_news_feed
        {where}
        ORDER BY event_time DESC, news_rank ASC
        LIMIT %s
        """,
        (*params, limit),
        settings,
    )
    latest = query_one(
        "SELECT MAX(event_time) AS latest_event FROM rt_news_feed",
        settings=settings,
    )
    return {
        "time": generated_at(settings),
        "latest_event": latest["latest_event"] if latest else None,
        "items": rows,
    }


@app.get("/api/realtime/platforms")
def realtime_platforms(
    minutes: Optional[int] = Query(None, ge=1, le=43200),
    start: Optional[str] = None,
    end: Optional[str] = None,
) -> Dict[str, Any]:
    settings = Settings.from_env()
    win_start, win_end, mode = _resolve_range(minutes, start, end, settings)
    rows = query(
        """
        SELECT
          s.platform_id,
          COALESCE(
            (SELECT f.platform_name
             FROM rt_news_feed f
             WHERE f.platform_id = s.platform_id
             ORDER BY f.event_time DESC
             LIMIT 1),
            s.platform_id
          ) AS platform_name,
          SUM(s.event_count) AS event_count
        FROM rt_sentiment_window s
        WHERE s.window_end >= %s AND s.window_end <= %s
          AND MOD(MINUTE(s.window_end), 5) = 0
        GROUP BY s.platform_id
        ORDER BY event_count DESC
        """,
        (win_start, win_end),
        settings,
    )
    return {
        "time": generated_at(settings),
        "minutes": minutes,
        "mode": mode,
        "window": _window_payload(win_start, win_end),
        "items": rows,
    }


@app.get("/api/realtime/sentiment-trend")
def realtime_sentiment_trend(
    minutes: Optional[int] = Query(None, ge=1, le=43200),
    start: Optional[str] = None,
    end: Optional[str] = None,
) -> Dict[str, Any]:
    """按热点报道/首次获取时间统计情感趋势。

    同一平台下同一热点（优先 URL，缺失时用标题）取最早的 event_time 作为
    报道时间，只统计每个热点的首次出现，不再按采集窗口重复累计。
    """
    settings = Settings.from_env()
    win_start, win_end, mode = _resolve_range(minutes, start, end, settings)
    rows = query(
        """
        WITH first_seen AS (
          SELECT event_time AS first_time,
                 sentiment_label,
                 SHA1(CONCAT_WS('|', platform_id, DATE_FORMAT(event_time, '%%Y-%%m-%%d'),
                      COALESCE(NULLIF(url, ''), NULLIF(mobile_url, ''), title))) AS item_key,
                 ROW_NUMBER() OVER (
                   PARTITION BY platform_id, DATE_FORMAT(event_time, '%%Y-%%m-%%d'),
                     COALESCE(NULLIF(url, ''), NULLIF(mobile_url, ''), title)
                   ORDER BY event_time ASC, ingest_ts ASC
                 ) AS rn
          FROM rt_news_feed
        ),
        reported AS (
          SELECT fs.sentiment_label,
                 COALESCE(rt.report_time, fs.first_time) AS report_time
          FROM first_seen fs
          LEFT JOIN rt_news_report_time rt ON rt.item_key = fs.item_key
          WHERE fs.rn = 1
        )
        SELECT report_time, sentiment_label, COUNT(*) AS event_count
        FROM reported
        WHERE report_time >= %s AND report_time <= %s
        GROUP BY report_time, sentiment_label
        ORDER BY report_time, sentiment_label
        """,
        (win_start, win_end),
        settings,
    )
    return {
        "time": generated_at(settings),
        "minutes": minutes,
        "mode": mode,
        "time_basis": "report_time_source_or_first_seen",
        "window": _window_payload(win_start, win_end),
        "items": rows,
    }


@app.get("/api/realtime/sentiment")
def realtime_sentiment() -> Dict[str, Any]:
    settings = Settings.from_env()
    rows = query(
        """
        SELECT platform_id, sentiment_label, SUM(event_count) AS event_count
        FROM rt_sentiment_window
        WHERE window_end = (SELECT MAX(window_end) FROM rt_sentiment_window)
        GROUP BY platform_id, sentiment_label
        ORDER BY platform_id, sentiment_label
        """,
        settings=settings,
    )
    window = query_one(
        "SELECT MAX(window_start) AS start_ts, MAX(window_end) AS end_ts "
        "FROM rt_sentiment_window"
    )
    return {
        "time": generated_at(settings),
        "window": window or {},
        "items": rows,
    }


@app.get("/api/offline/platform-activity")
def platform_activity(dt: Optional[str] = None) -> Dict[str, Any]:
    settings = Settings.from_env()
    day = latest_dt("ads_platform_activity", dt)
    rows = query(
        """
        SELECT platform_id, platform_name, event_count, unique_news, avg_rank,
               positive_count, neutral_count, negative_count
        FROM ads_platform_activity
        WHERE dt = %s
        ORDER BY event_count DESC
        """,
        (day,),
        settings,
    )
    return {"time": generated_at(settings), "dt": day, "items": rows}


@app.get("/api/offline/keywords")
def keyword_topn(
    dt: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
) -> Dict[str, Any]:
    settings = Settings.from_env()
    day = latest_dt("ads_keyword_topn", dt)
    rows = query(
        """
        SELECT keyword, mention_count, rank_no
        FROM ads_keyword_topn
        WHERE dt = %s
        ORDER BY rank_no
        LIMIT %s
        """,
        (day, limit),
        settings,
    )
    return {"time": generated_at(settings), "dt": day, "items": rows}


@app.get("/api/offline/sentiment-trend")
def sentiment_trend(dt: Optional[str] = None) -> Dict[str, Any]:
    settings = Settings.from_env()
    day = latest_dt("ads_sentiment_trend", dt)
    rows = query(
        """
        SELECT hr, sentiment_label, event_count
        FROM ads_sentiment_trend
        WHERE dt = %s
        ORDER BY hr, sentiment_label
        """,
        (day,),
        settings,
    )
    return {"time": generated_at(settings), "dt": day, "items": rows}


@app.get("/api/offline/topics")
def topics(dt: Optional[str] = None) -> Dict[str, Any]:
    settings = Settings.from_env()
    day = latest_dt("ads_topic_cluster", dt)
    rows = query(
        """
        SELECT method, cluster_id, cluster_name, news_count, top_terms, metric
        FROM ads_topic_cluster
        WHERE dt = %s
        ORDER BY method, cluster_id
        """,
        (day,),
        settings,
    )
    return {"time": generated_at(settings), "dt": day, "items": rows}
