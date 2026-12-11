# coding=utf-8
"""独立采集模式：调用 TrendRadar 的 DataFetcher，不经过 SQLite。

适合没有跑主程序、或想单独演示「实时抓取 → Kafka」的场景。
注意：该模式依赖 TrendRadar 主依赖（requests / PyYAML 等）。
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Sequence, Tuple

from bigdata.common.cli import add_common_args, force_utf8_stdio, settings_from_args
from bigdata.common.schema import NewsEvent
from bigdata.common.timeutil import EventTimeFactory, get_zone, now_iso
from bigdata.ingest.event_builder import make_event
from bigdata.ingest.sinks import SINK_KINDS, make_sink


@dataclass
class CrawlResult:
    events: List[NewsEvent] = field(default_factory=list)
    failed_ids: List[str] = field(default_factory=list)


def crawl_once(
    timezone: Optional[str] = None,
    platform_ids: Optional[Sequence[str]] = None,
) -> CrawlResult:
    """调用 TrendRadar 采集一次热榜并转换成事件。"""
    from trendradar.context import AppContext
    from trendradar.core import load_config
    from trendradar.crawler import DataFetcher
    from trendradar.storage.base import convert_crawl_results_to_news_data

    ctx = AppContext(load_config())
    if not ctx.config.get("ENABLE_CRAWLER", True):
        raise RuntimeError("TrendRadar 配置中热榜采集已关闭（platforms.enabled=false）")

    selected = set(platform_ids or [])
    ids: List[Tuple[str, str]] = []
    domain_rules = {}
    for platform in ctx.platforms:
        platform_id = platform.get("id", "")
        if not platform_id or (selected and platform_id not in selected):
            continue
        ids.append((platform_id, platform.get("name", platform_id)))
        expected_domain = platform.get("expected_domain", "")
        if expected_domain:
            domain_rules[platform_id] = expected_domain

    if not ids:
        raise RuntimeError("没有可采集的平台，请检查 config/config.yaml")

    proxy_url = (
        ctx.config.get("DEFAULT_PROXY", "")
        if ctx.config.get("USE_PROXY", False)
        else ""
    )
    fetcher = DataFetcher(
        proxy_url=proxy_url or None,
        api_url=ctx.config.get("PLATFORMS_API_URL") or None,
    )
    results, id_to_name, failed_ids = fetcher.crawl_websites(
        ids,
        request_interval=int(ctx.config.get("REQUEST_INTERVAL", 100)),
        domain_rules=domain_rules,
    )

    effective_timezone = timezone or ctx.timezone
    now = datetime.now(get_zone(effective_timezone))
    crawl_date = now.strftime("%Y-%m-%d")
    crawl_time = now.strftime("%H:%M")
    time_factory = EventTimeFactory(crawl_date, effective_timezone)
    event_time = time_factory.at(crawl_time)
    ingest_ts = now_iso(effective_timezone)

    news_data = convert_crawl_results_to_news_data(
        results,
        id_to_name,
        failed_ids,
        crawl_time,
        crawl_date,
    )
    events: List[NewsEvent] = []
    for source_id, items in news_data.items.items():
        platform_name = news_data.id_to_name.get(source_id, source_id)
        for item in items:
            events.append(
                make_event(
                    platform_id=item.source_id,
                    platform_name=platform_name,
                    title=item.title,
                    url=item.url,
                    mobile_url=item.mobile_url,
                    rank=item.rank,
                    event_time=event_time,
                    crawl_date=crawl_date,
                    crawl_time=crawl_time,
                    ingest_ts=ingest_ts,
                )
            )

    return CrawlResult(events=events, failed_ids=list(failed_ids))


def main(argv: Optional[List[str]] = None) -> int:
    force_utf8_stdio()

    parser = argparse.ArgumentParser(description="独立采集一次并发送事件")
    parser.add_argument("--platform", action="append", help="只采集指定平台 ID，可重复")
    add_common_args(parser, SINK_KINDS)
    args = parser.parse_args(argv)

    settings = settings_from_args(args)

    try:
        result = crawl_once(args.timezone, args.platform)
    except RuntimeError as exc:
        print(f"[独立采集] {exc}")
        return 2
    except Exception as exc:  # 网络/配置错误统一给出可读提示
        print(f"[独立采集] 采集失败: {exc}")
        return 1

    sink = make_sink(args.sink, output=args.output, settings=settings, max_print=args.max_print)
    try:
        for event in result.events:
            sink.send(event)
    finally:
        sink_result = sink.close()

    print(
        f"[独立采集] 平台失败 {len(result.failed_ids)} 个，"
        f"发送 {sink_result.sent} 条，失败 {sink_result.failed} 条"
    )
    return 0 if sink_result.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
