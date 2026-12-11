# coding=utf-8
"""Kafka → HDFS ODS → Hive ODS。

Spark Structured Streaming 读取 `trendradar.news.raw`，
解析事件 JSON，按 dt/hr 分区写 Parquet，并刷新 Hive 外部表分区。

用法（VM）:
    spark-submit --master yarn --deploy-mode client \
      bigdata/warehouse/ingest_ods.py --once
"""

from __future__ import annotations

import argparse
from typing import List, Optional

from pyspark.sql import SparkSession
from pyspark.sql.functions import col, from_json, hour, lpad, to_date, to_timestamp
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Kafka → Hive ODS")
    parser.add_argument("--topic", default="trendradar.news.raw")
    parser.add_argument("--bootstrap", default="localhost:9092")
    parser.add_argument("--table", default="trendradar.ods_news_event")
    parser.add_argument(
        "--path",
        default="hdfs://localhost:9000/warehouse/trendradar.db/ods_news_event",
    )
    parser.add_argument(
        "--checkpoint",
        default="hdfs://localhost:9000/checkpoints/streaming/ods_ingest",
    )
    parser.add_argument("--starting-offsets", default="earliest")
    parser.add_argument("--max-offsets-per-trigger", type=int, default=1000)
    parser.add_argument("--trigger", default="30 seconds")
    parser.add_argument(
        "--once",
        action="store_true",
        help="使用 availableNow 处理当前可用数据后退出",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    spark = (
        SparkSession.builder.appName("trendradar-ods-ingest")
        .enableHiveSupport()
        .getOrCreate()
    )
    spark.conf.set("spark.sql.session.timeZone", "Asia/Shanghai")
    spark.sparkContext.setLogLevel("WARN")

    raw = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", args.bootstrap)
        .option("subscribe", args.topic)
        .option("startingOffsets", args.starting_offsets)
        .option("maxOffsetsPerTrigger", str(args.max_offsets_per_trigger))
        .load()
    )

    parsed = (
        raw.select(from_json(col("value").cast("string"), EVENT_SCHEMA).alias("e"))
        .select(
            "e.schema_version",
            "e.event_id",
            "e.event_time",
            "e.crawl_date",
            "e.crawl_time",
            "e.platform_id",
            "e.platform_name",
            "e.title",
            "e.url",
            "e.mobile_url",
            "e.rank",
            "e.source",
            col("e.sentiment.label").alias("sentiment_label"),
            col("e.sentiment.score").alias("sentiment_score"),
            col("e.sentiment.method").alias("sentiment_method"),
            "e.tokens",
            "e.ingest_ts",
            to_date(col("e.event_time")).alias("dt"),
            lpad(hour(to_timestamp(col("e.event_time"))).cast("string"), 2, "0").alias("hr"),
        )
        .filter(col("event_id").isNotNull() & (col("event_id") != ""))
    )

    def write_batch(batch_df, batch_id: int) -> None:
        count = batch_df.count()
        if count == 0:
            return
        batch_df.write.mode("append").partitionBy("dt", "hr").parquet(args.path)
        spark.sql(f"MSCK REPAIR TABLE {args.table}")
        print(f"[ODS] batch={batch_id} rows={count}")

    writer = (
        parsed.writeStream.foreachBatch(write_batch)
        .option("checkpointLocation", args.checkpoint)
        .outputMode("append")
    )
    if args.once:
        query = writer.trigger(availableNow=True).start()
    else:
        query = writer.trigger(processingTime=args.trigger).start()

    query.awaitTermination()
    spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
