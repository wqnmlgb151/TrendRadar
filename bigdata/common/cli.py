# coding=utf-8
"""CLI 公共参数与控制台兼容。"""

from __future__ import annotations

import sys
from argparse import ArgumentParser, Namespace
from typing import Sequence

from bigdata.common.settings import Settings


def force_utf8_stdio() -> None:
    """Windows 默认 GBK 控制台会把中文/JSON 输出成乱码；能改则统一 UTF-8。"""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass


def add_common_args(parser: ArgumentParser, sink_kinds: Sequence[str]) -> None:
    parser.add_argument(
        "--sink",
        choices=tuple(sink_kinds),
        default="dry-run",
        help="输出端，默认 dry-run",
    )
    parser.add_argument("--output", help="file sink 的输出路径")
    parser.add_argument("--timezone", help="覆盖配置时区，如 Asia/Shanghai")
    parser.add_argument("--max-print", type=int, default=5, help="dry-run 打印条数")


def settings_from_args(args: Namespace) -> Settings:
    settings = Settings.from_env()
    timezone = getattr(args, "timezone", None)
    if timezone:
        settings.timezone = timezone
    return settings
