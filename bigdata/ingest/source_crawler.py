# coding=utf-8
"""独立采集模式：调用 TrendRadar 的 DataFetcher，不经过 SQLite。

适合没有跑主程序、或想单独演示「实时抓取 → Kafka」的场景。
注意：该模式依赖 TrendRadar 主依赖（requests / PyYAML 等）。
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Sequence, Tuple

from bigdata.common.schema import NewsEvent, build_event_id
from bigdata.common.timeutil import DEFAULT_TIMEZONE, get_zone, now_iso
from bigdata.ingest.sentiment import analyze_sentiment
from bigdata.ingest.sinks import make_sink
from bigdata.ingest.tokenizer import tokenize
from bigdata.common.settings import Settings


@dataclass
class CrawlResult:
    events: List[NewsEvent] = field(default_factory=list)
    failed_ids: List[str] = field(default_factory=list)


def crawl_once(
    timezone: str = DEFAULT_TIMEZONE,
    platform_ids: Optional[Sequence[str]] = None,
) -> CrawlResult:
    """调用 TrendRadar 采集一次热榜并转换成事件。"""
    from trendradar.core import load_config
    from trendradar.crawler import DataFetcher

    config = load_config()
    if not config.get("ENABLE_CRAWLER", True):
        raise RuntimeError("TrendRadar 配置中热榜采集已关闭（platforms.enabled=false）")

    selected = set(platform_ids or [])
    ids: List[Tuple[str, str]] = []
    domain_rules = {}
    for platform in config.get("PLATFORMS", []):
        platform_id = platform.get("id", "")
        if not platform_id or (selected and platform_id not in selected):
            continue
        ids.append((platform_id, platform.get("name", platform_id)))
        expected_domain = platform.get("expected_domain", "")
        if expected_domain:
            domain_rules[platform_id] = expected_domain

    if not ids:
        raise RuntimeError("没有可采集的平台，请检查 config/config.yaml")

    proxy_url = config.get("DEFAULT_PROXY", "") if config.get("USE_PROXY", False) else ""
    fetcher = DataFetcher(
        proxy_url=proxy_url or None,
        api_url=config.get("PLATFORMS_API_URL") or None,
    )
    results, id_to_name, failed_ids = fetcher.crawl_websites(
        ids,
        request_interval=int(config.get("REQUEST_INTERVAL", 100)),
        domain_rules=domain_rules,
    )

    now = datetime.now(get_zone(timezone))
    crawl_date = now.strftime("%Y-%m-%d")
    crawl_time = now.strftime("%H:%M")
    event_time = now.replace(second=0, microsecond=0).isoformat()
    ingest_ts = now_iso(timezone)

    events: List[NewsEvent] = []
    for platform_id, titles in results.items():
        platform_name = id_to_name.get(platform_id, platform_id)
        for title, data in titles.items():
            ranks = data.get("ranks", [])
            rank = int(ranks[0]) if ranks else 99
            url = data.get("url", "")
            mobile_url = data.get("mobileUrl", "")
            events.append(
                NewsEvent(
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
                    sentiment=analyze_sentiment(title),
                    tokens=tokenize(title),
                    ingest_ts=ingest_ts,
                )
            )

    return CrawlResult(events=events, failed_ids=list(failed_ids))


def main(argv: Optional[List[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="独立采集一次并发送事件")
    parser.add_argument("--platform", action="append", help="只采集指定平台 ID，可重复")
    parser.add_argument("--sink", choices=("dry-run", "file", "kafka"), default="dry-run")
    parser.add_argument("--output", help="file sink 的输出路径")
    parser.add_argument("--timezone", help="覆盖配置时区")
    parser.add_argument("--max-print", type=int, default=5)
    args = parser.parse_args(argv)

    settings = Settings.from_env()
    if args.timezone:
        settings.timezone = args.timezone

    try:
        result = crawl_once(settings.timezone, args.platform)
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
