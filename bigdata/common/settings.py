# coding=utf-8
"""大数据流水线运行配置。

优先读环境变量；集群上由 infra/profiles/*.env 经 bootstrap.sh 写入环境。
本模块只依赖标准库，保证未安装 bigdata 可选依赖时也能导入。
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Union

DEFAULT_PROFILE = "medium-20g"


def _env_str(name: str, default: str = "") -> str:
    value = os.environ.get(name, "").strip()
    return value or default


def _env_int(name: str, default: int) -> int:
    value = os.environ.get(name, "").strip()
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name, "").strip().lower()
    if not value:
        return default
    return value in ("1", "true", "yes", "on")


def load_profile_file(path: Union[str, Path]) -> Dict[str, str]:
    """读取 profile .env 文件（KEY=VALUE，支持 # 注释）。"""
    result: Dict[str, str] = {}
    profile_path = Path(path)
    if not profile_path.exists():
        raise FileNotFoundError(f"profile 文件不存在: {profile_path}")
    for line in profile_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            result[key] = value
    return result


@dataclass
class Settings:
    """流水线运行参数。字段名与 BIGDATA_* / KAFKA_* 环境变量对应。"""

    profile: str = DEFAULT_PROFILE
    timezone: str = "Asia/Shanghai"
    state_path: str = "data/state/ingest_state.json"
    event_file: str = "data/raw/events.jsonl"
    kafka_bootstrap: str = "localhost:9092"
    kafka_topic: str = "trendradar.news.raw"
    kafka_dlq_topic: str = "trendradar.news.dlq"
    kafka_partitions: int = 2
    hdfs_uri: str = "hdfs://localhost:9000"
    hdfs_base: str = "/trendradar"
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "trendradar"
    mysql_password: str = ""
    mysql_database: str = "trendradar_serving"
    spark_master: str = "yarn"
    spark_driver_memory: str = "1g"
    spark_executor_memory: str = "3g"
    spark_executor_cores: int = 2
    spark_executor_instances: int = 1
    spark_shuffle_partitions: int = 8
    replay_rate: int = 30
    debug: bool = False

    @classmethod
    def from_env(cls) -> "Settings":
        defaults = cls()
        return cls(
            profile=_env_str("BIGDATA_PROFILE", defaults.profile),
            timezone=_env_str("BIGDATA_TIMEZONE", defaults.timezone),
            state_path=_env_str("BIGDATA_STATE_PATH", defaults.state_path),
            event_file=_env_str("BIGDATA_EVENT_FILE", defaults.event_file),
            kafka_bootstrap=_env_str("KAFKA_BOOTSTRAP_SERVERS", defaults.kafka_bootstrap),
            kafka_topic=_env_str("KAFKA_TOPIC", defaults.kafka_topic),
            kafka_dlq_topic=_env_str("KAFKA_DLQ_TOPIC", defaults.kafka_dlq_topic),
            kafka_partitions=_env_int("KAFKA_PARTITIONS", defaults.kafka_partitions),
            hdfs_uri=_env_str("HDFS_URI", defaults.hdfs_uri),
            hdfs_base=_env_str("HDFS_BASE", defaults.hdfs_base),
            mysql_host=_env_str("MYSQL_HOST", defaults.mysql_host),
            mysql_port=_env_int("MYSQL_PORT", defaults.mysql_port),
            mysql_user=_env_str("MYSQL_USER", defaults.mysql_user),
            mysql_password=_env_str("MYSQL_PASSWORD", defaults.mysql_password),
            mysql_database=_env_str("MYSQL_DATABASE", defaults.mysql_database),
            spark_master=_env_str("SPARK_MASTER", defaults.spark_master),
            spark_driver_memory=_env_str("SPARK_DRIVER_MEMORY", defaults.spark_driver_memory),
            spark_executor_memory=_env_str("SPARK_EXECUTOR_MEMORY", defaults.spark_executor_memory),
            spark_executor_cores=_env_int("SPARK_EXECUTOR_CORES", defaults.spark_executor_cores),
            spark_executor_instances=_env_int(
                "SPARK_EXECUTOR_INSTANCES", defaults.spark_executor_instances
            ),
            spark_shuffle_partitions=_env_int(
                "SPARK_SHUFFLE_PARTITIONS", defaults.spark_shuffle_partitions
            ),
            replay_rate=_env_int("REPLAY_RATE", defaults.replay_rate),
            debug=_env_bool("BIGDATA_DEBUG", defaults.debug),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def describe(self) -> str:
        return (
            f"profile={self.profile} tz={self.timezone} "
            f"kafka={self.kafka_bootstrap}/{self.kafka_topic} "
            f"hdfs={self.hdfs_uri}{self.hdfs_base} spark={self.spark_master} "
            f"executor={self.spark_executor_memory}x{self.spark_executor_instances} "
            f"shuffle_partitions={self.spark_shuffle_partitions}"
        )
