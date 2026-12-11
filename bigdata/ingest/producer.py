# coding=utf-8
"""成员 A：TrendRadar SQLite → 事件 → Kafka / JSONL。

示例:
    # 干跑，只看前 5 条
    python -m bigdata.ingest.producer --db output/news/2025-12-27.db --sink dry-run

    # 写本地 JSONL
    python -m bigdata.ingest.producer --db output/news/2025-12-27.db --sink file

    # 持续跟踪当天数据库
    python -m bigdata.ingest.producer --db output/news --date 2025-12-27 --sink kafka --follow
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path
from typing import List, Optional

from bigdata.common.cli import add_common_args, force_utf8_stdio, settings_from_args
from bigdata.ingest.sinks import SINK_KINDS, make_sink
from bigdata.ingest.source_sqlite import (
    discover_db,
    parse_db_date,
    read_batch,
)
from bigdata.ingest.state import JsonState
from bigdata.ingest.tokenizer import HAS_JIEBA


def resolve_db(path_arg: str, crawl_date: Optional[str]) -> Path:
    path = Path(path_arg)
    if path.is_file():
        return path
    return discover_db(str(path), crawl_date)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="TrendRadar 事件 Producer")
    parser.add_argument(
        "--db",
        default="output/news",
        help="SQLite 文件或目录（目录时取最新或 --date 指定日期）",
    )
    parser.add_argument("--date", help="指定日期，格式 YYYY-MM-DD")
    parser.add_argument("--limit", type=int, default=500, help="每批最多读取多少条观测")
    parser.add_argument("--state", help="增量水位文件路径")
    parser.add_argument("--reset-state", action="store_true", help="清空水位后重新开始")
    parser.add_argument("--mode", choices=("observation", "new-only"), default="observation")
    parser.add_argument("--follow", action="store_true", help="持续轮询新观测")
    parser.add_argument("--poll-interval", type=int, default=30, help="轮询间隔（秒）")
    add_common_args(parser, SINK_KINDS)
    return parser


def run(args: argparse.Namespace) -> int:
    settings = settings_from_args(args)
    state_path = args.state or settings.state_path

    db_path = resolve_db(args.db, args.date)
    crawl_date = parse_db_date(db_path)
    state = JsonState(state_path)
    if args.reset_state:
        state.reset()

    try:
        sink = make_sink(
            args.sink,
            output=args.output,
            settings=settings,
            max_print=args.max_print,
        )
    except RuntimeError as exc:
        print(f"[采集] {exc}")
        return 2
    persist_state = sink.persists_progress
    last_id = state.get_last_id(crawl_date)

    print(f"[采集] {settings.describe()}")
    print(f"[采集] 数据库: {db_path}  日期: {crawl_date}  水位: {last_id}")
    print(f"[采集] sink: {args.sink}  模式: {args.mode}  状态文件: {state_path}")
    if not HAS_JIEBA:
        print("[采集] 未安装 jieba，使用中文二元组退化分词；建议 `uv sync --extra bigdata`")

    total_rows = 0
    total_skipped = 0
    try:
        while True:
            batch = read_batch(
                db_path,
                after_id=last_id,
                limit=args.limit,
                timezone=settings.timezone,
                mode=args.mode,
            )
            if batch.rows == 0:
                print("[采集] 无新增观测")
                if not args.follow:
                    break
            else:
                for event in batch.events:
                    sink.send(event)

                last_id = batch.max_history_id
                if persist_state:
                    state.set_last_id(crawl_date, last_id)

                total_rows += batch.rows
                total_skipped += batch.skipped
                print(
                    f"[采集] 读取 {batch.rows} 条，事件 {len(batch.events)} 条，"
                    f"跳过 {batch.skipped} 条，水位 {last_id}"
                )

            if args.follow:
                time.sleep(max(1, args.poll_interval))
    except KeyboardInterrupt:
        print("[采集] 收到中断，正在关闭")
    finally:
        result = sink.close()

    print(
        f"[采集] 完成：读取 {total_rows} 条，发送 {result.sent} 条，"
        f"失败 {result.failed} 条，跳过 {total_skipped} 条"
    )
    if result.errors:
        for error in result.errors:
            print(f"[采集] 发送错误: {error}")
    return 0 if result.failed == 0 else 1


def main(argv: Optional[List[str]] = None) -> int:
    force_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (FileNotFoundError, ValueError) as exc:
        print(f"[采集] {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
