# coding=utf-8
"""Spark 侧事件 JSON schema（仅被 Spark 作业导入，不影响 common 的标准库独立性）。"""

from pyspark.sql.types import (
    ArrayType,
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

EVENT_SCHEMA = StructType(
    [
        StructField("schema_version", IntegerType()),
        StructField("event_id", StringType()),
        StructField("event_time", StringType()),
        StructField("crawl_date", StringType()),
        StructField("crawl_time", StringType()),
        StructField("platform_id", StringType()),
        StructField("platform_name", StringType()),
        StructField("title", StringType()),
        StructField("url", StringType()),
        StructField("mobile_url", StringType()),
        StructField("rank", IntegerType()),
        StructField("source", StringType()),
        StructField(
            "sentiment",
            StructType(
                [
                    StructField("label", StringType()),
                    StructField("score", DoubleType()),
                    StructField("method", StringType()),
                ]
            ),
        ),
        StructField("tokens", ArrayType(StringType())),
        StructField("ingest_ts", StringType()),
    ]
)
