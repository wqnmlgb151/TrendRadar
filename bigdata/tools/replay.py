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
import time
from pathlib import Path
from typing import List, Optional

from bigdata.common.cli import add_common_args, force_utf8_stdio, settings_from_args
from bigdata.ingest.sinks import SINK_KINDS, make_sink
from bigdata.ingest.source_sqlite import (
    build_events,
    iter_observation_batches,
    parse_db_date,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="回放 TrendRadar 历史观测")
    parser.add_argument("--db", required=True, help="SQLite 文件，如 output/news/2025-12-27.db")
    parser.add_argument("--rate", type=int, default=None, help="每秒事件数，0 表示不等待")
    parser.add_argument("--limit", type=int, default=None, help="最多回放多少条事件")
    add_common_args(parser, SINK_KINDS)
    return parser


def run(args: argparse.Namespace) -> int:
    settings = settings_from_args(args)
    rate = settings.replay_rate if args.rate is None else max(0, args.rate)

    db_path = Path(args.db)
    if not db_path.is_file():
        print(f"[回放] 数据库不存在: {db_path}")
        return 2
    crawl_date = parse_db_date(db_path)

    sink = make_sink(args.sink, output=args.output, settings=settings, max_print=args.max_print)
    total = 0
    skipped = 0
    stop = False
    interval = 1.0 / rate if rate > 0 else 0.0

    print(f"[回放] {settings.describe()}")
    print(f"[回放] 数据库: {db_path}  日期: {crawl_date}  速率: {rate or '不限'} 条/秒")

    def emit(rows) -> None:
        nonlocal total, skipped, stop
        events, row_skipped = build_events(
            rows,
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
                stop = True
                return
            if interval:
                time.sleep(interval)

    try:
        for rows in iter_observation_batches(db_path, batch_size=500):
            emit(rows)
            if stop:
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
    force_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (FileNotFoundError, ValueError) as exc:
        print(f"[回放] {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
