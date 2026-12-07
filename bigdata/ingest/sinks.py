# coding=utf-8
"""Producer 输出端：dry-run / JSONL 文件 / Kafka。"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from bigdata.common.schema import NewsEvent
from bigdata.common.settings import Settings

SINK_KINDS = ("dry-run", "file", "kafka")


@dataclass
class SinkResult:
    sent: int = 0
    failed: int = 0
    errors: List[str] = field(default_factory=list)


class BaseSink:
    # 是否推进增量水位；dry-run 不应改写生产状态
    persists_progress = True

    def send(self, event: NewsEvent) -> None:
        raise NotImplementedError

    def close(self) -> SinkResult:
        raise NotImplementedError


class DryRunSink(BaseSink):
    """只打印前 N 条，不落盘、不写状态。"""

    persists_progress = False

    def __init__(self, max_print: int = 5):
        self.max_print = max(0, max_print)
        self.result = SinkResult()

    def send(self, event: NewsEvent) -> None:
        self.result.sent += 1
        if self.result.sent <= self.max_print:
            print(event.to_json())

    def close(self) -> SinkResult:
        return self.result


class FileSink(BaseSink):
    """追加写入 JSONL，便于本机联调与离线检查。"""

    def __init__(self, output: str):
        self.path = Path(output)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open("a", encoding="utf-8", newline="\n")
        self.result = SinkResult()

    def send(self, event: NewsEvent) -> None:
        self.handle.write(event.to_json() + "\n")
        self.result.sent += 1

    def close(self) -> SinkResult:
        self.handle.flush()
        self.handle.close()
        return self.result


class KafkaSink(BaseSink):
    """Kafka 输出；kafka-python-ng 未安装时给出明确提示。"""

    def __init__(self, settings: Settings, topic: Optional[str] = None):
        try:
            from kafka import KafkaProducer
        except ImportError as exc:  # pragma: no cover - 依赖缺失路径
            raise RuntimeError(
                "未安装 Kafka 客户端。请安装可选依赖："
                "`uv sync --extra bigdata` 或 `pip install kafka-python-ng`"
            ) from exc

        self.topic = topic or settings.kafka_topic
        self.result = SinkResult()
        self._lock = threading.Lock()
        self.producer = KafkaProducer(
            bootstrap_servers=[item.strip() for item in settings.kafka_bootstrap.split(",") if item.strip()],
            acks="all",
            retries=3,
            linger_ms=50,
            key_serializer=lambda key: key.encode("utf-8") if isinstance(key, str) else key,
            value_serializer=lambda value: value.encode("utf-8") if isinstance(value, str) else value,
        )

    def _on_success(self, _metadata) -> None:
        with self._lock:
            self.result.sent += 1

    def _on_error(self, error) -> None:
        with self._lock:
            self.result.failed += 1
            if len(self.result.errors) < 20:
                self.result.errors.append(str(error))

    def send(self, event: NewsEvent) -> None:
        future = self.producer.send(
            self.topic,
            key=event.platform_id,
            value=event.to_json(),
        )
        future.add_callback(self._on_success)
        future.add_errback(self._on_error)

    def close(self) -> SinkResult:
        self.producer.flush(timeout=30)
        self.producer.close(timeout=10)
        return self.result


def make_sink(
    kind: str,
    output: Optional[str] = None,
    settings: Optional[Settings] = None,
    max_print: int = 5,
) -> BaseSink:
    settings = settings or Settings.from_env()
    if kind == "dry-run":
        return DryRunSink(max_print=max_print)
    if kind == "file":
        return FileSink(output or settings.event_file)
    if kind == "kafka":
        return KafkaSink(settings)
    raise ValueError(f"未知 sink: {kind!r}，可选 {', '.join(SINK_KINDS)}")
