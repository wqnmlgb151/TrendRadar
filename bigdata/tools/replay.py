# coding=utf-8
"""历史观测回放器。

把 `output/news/YYYY-MM-DD.db` 中的观测按指定速率重新发送，
用于在没有新抓取时演示实时窗口与消费者延迟。

示例:
    python -m bigdata.tools.replay --db output/news/2025-12-27.db --rate 30 --sink file
    python -m bigdata.tools.replay --db output/news/2025-12-27.db --rate 50 --sink kafka --limit 2000
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import List, Optional

from bigdata.common.settings import Settings
from bigdata.ingest.sinks import make_sink
from bigdata.ingest.source_sqlite import (
    build_events,
    iter_observations,
    parse_db_date,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="回放 TrendRadar 历史观测")
    parser.add_argument("--db", required=True, help="SQLite 文件，如 output/news/2025-12-27.db")
    parser.add_argument("--rate", type=int, default=None, help="每秒事件数，0 表示不等待")
    parser.add_argument("--limit", type=int, default=None, help="最多回放多少条事件")
    parser.add_argument(
        "--sink",
        choices=("dry-run", "file", "kafka"),
        default="dry-run",
        help="输出端，默认 dry-run",
    )
    parser.add_argument("--output", help="file sink 的输出路径")
    parser.add_argument("--timezone", help="覆盖配置时区")
    parser.add_argument("--max-print", type=int, default=5, help="dry-run 打印条数")
    return parser


def run(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    if args.timezone:
        settings.timezone = args.timezone
    rate = settings.replay_rate if args.rate is None else max(0, args.rate)

    db_path = Path(args.db)
    if not db_path.is_file():
        print(f"[回放] 数据库不存在: {db_path}")
        return 2
    crawl_date = parse_db_date(db_path)

    sink = make_sink(args.sink, output=args.output, settings=settings, max_print=args.max_print)
    total = 0
    skipped = 0
    interval = 1.0 / rate if rate > 0 else 0.0

    print(f"[回放] {settings.describe()}")
    print(f"[回放] 数据库: {db_path}  日期: {crawl_date}  速率: {rate or '不限'} 条/秒")

    try:
        limit_reached = False
        for row in iter_observations(db_path):
            events, row_skipped = build_events(
                [row],
                crawl_date=crawl_date,
                timezone=settings.timezone,
            )
            skipped += row_skipped
            for event in events:
                sink.send(event)
                total += 1
                if total % 500 == 0:
                    print(f"[回放] 已发送 {total} 条")
                if args.limit is not None and total >= args.limit:
                    limit_reached = True
                    break
                if interval:
                    time.sleep(interval)
            if limit_reached:
                break
    except KeyboardInterrupt:
        print("[回放] 收到中断")
    finally:
        result = sink.close()

    print(f"[回放] 完成：发送 {result.sent} 条，失败 {result.failed} 条，跳过 {skipped} 条")
    if result.errors:
        for error in result.errors:
            print(f"[回放] 发送错误: {error}")
    return 0 if result.failed == 0 else 1


def main(argv: Optional[List[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (FileNotFoundError, ValueError) as exc:
        print(f"[回放] {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
