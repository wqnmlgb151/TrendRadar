# coding=utf-8
"""FastAPI 查询服务与大屏静态资源。

启动（VM）:
    bash infra/scripts/run_api.sh
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from bigdata.common.settings import Settings
from bigdata.common.timeutil import get_zone
from bigdata.serving.db import query, query_one

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="TrendRadar BigData API", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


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


@app.get("/api/realtime/hotwords")
def realtime_hotwords(
    limit: int = Query(20, ge=1, le=100),
) -> Dict[str, Any]:
    settings = Settings.from_env()
    rows = query(
        """
        SELECT keyword, SUM(mention_count) AS mention_count
        FROM rt_hotword_window
        WHERE window_end = (SELECT MAX(window_end) FROM rt_hotword_window)
        GROUP BY keyword
        ORDER BY mention_count DESC
        LIMIT %s
        """,
        (limit,),
        settings,
    )
    window = query_one(
        "SELECT MAX(window_start) AS start_ts, MAX(window_end) AS end_ts "
        "FROM rt_hotword_window"
    )
    return {
        "time": generated_at(settings),
        "window": window or {},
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
