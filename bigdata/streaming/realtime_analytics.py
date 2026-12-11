# coding=utf-8
"""5 分钟滑动窗口实时热词/情感统计 + 单条新闻流。

事件时间窗口：5 分钟窗口、1 分钟滑动、10 分钟水位线。
聚合结果写入 `rt_hotword_window` / `rt_sentiment_window`；
单条事件写入 `rt_news_feed`，供大屏点击跳转原文。

用法（VM）:
    bash infra/scripts/run_realtime.sh --once
"""

from __future__ import annotations

import argparse
from typing import List, Optional

from pyspark.sql import SparkSession
from pyspark.sql.functions import col, explode, from_json, length, to_timestamp, window

from bigdata.common.settings import Settings
from bigdata.common.spark_schema import EVENT_SCHEMA
from bigdata.streaming.mysql_sink import upsert_dataframe

HOT_TABLE = "rt_hotword_window"
SENTIMENT_TABLE = "rt_sentiment_window"
NEWS_TABLE = "rt_news_feed"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="实时热词/情感窗口统计")
    parser.add_argument("--topic", default="trendradar.news.raw")
    parser.add_argument("--bootstrap", default="localhost:9092")
    parser.add_argument("--starting-offsets", default="earliest")
    parser.add_argument("--max-offsets-per-trigger", type=int, default=1000)
    parser.add_argument("--trigger", default="30 seconds")
    parser.add_argument("--watermark", default="10 minutes")
    parser.add_argument(
        "--hot-checkpoint",
        default="hdfs://localhost:9000/checkpoints/streaming/realtime_hot",
    )
    parser.add_argument(
        "--sentiment-checkpoint",
        default="hdfs://localhost:9000/checkpoints/streaming/realtime_sentiment",
    )
    parser.add_argument(
        "--news-checkpoint",
        default="hdfs://localhost:9000/checkpoints/streaming/realtime_news",
    )
    parser.add_argument("--once", action="store_true")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    settings = Settings.from_env()

    spark = (
        SparkSession.builder.appName("trendradar-realtime")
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

    events = (
        raw.select(from_json(col("value").cast("string"), EVENT_SCHEMA).alias("e"))
        .select(
            col("e.event_id").alias("event_id"),
            to_timestamp(col("e.event_time")).alias("event_time"),
            col("e.crawl_date").alias("crawl_date"),
            col("e.crawl_time").alias("crawl_time"),
            col("e.platform_id").alias("platform_id"),
            col("e.platform_name").alias("platform_name"),
            col("e.title").alias("title"),
            col("e.url").alias("url"),
            col("e.mobile_url").alias("mobile_url"),
            col("e.rank").alias("rank"),
            col("e.sentiment.label").alias("sentiment_label"),
            col("e.sentiment.score").alias("sentiment_score"),
            col("e.tokens").alias("tokens"),
            to_timestamp(col("e.ingest_ts")).alias("ingest_ts"),
        )
        .filter(col("event_time").isNotNull() & col("event_id").isNotNull())
        .withWatermark("event_time", args.watermark)
    )

    hot_agg = (
        events.select(
            "event_time", "platform_id", explode("tokens").alias("keyword")
        )
        .where(length(col("keyword")) > 1)
        .groupBy(window("event_time", "5 minutes", "1 minute"), "platform_id", "keyword")
        .count()
    )

    sentiment_agg = events.groupBy(
        window("event_time", "5 minutes", "1 minute"),
        "platform_id",
        "sentiment_label",
    ).count()

    def hot_batch(batch_df, batch_id: int) -> None:
        out = batch_df.select(
            col("window.start").alias("window_start"),
            col("window.end").alias("window_end"),
            "platform_id",
            "keyword",
            col("count").alias("mention_count"),
        )
        written = upsert_dataframe(
            out,
            HOT_TABLE,
            ["window_start", "window_end", "platform_id", "keyword", "mention_count"],
            ["mention_count"],
            settings,
        )
        print(f"[RT-HOT] batch={batch_id} rows={written}")

    def sentiment_batch(batch_df, batch_id: int) -> None:
        out = batch_df.select(
            col("window.start").alias("window_start"),
            col("window.end").alias("window_end"),
            "platform_id",
            "sentiment_label",
            col("count").alias("event_count"),
        )
        written = upsert_dataframe(
            out,
            SENTIMENT_TABLE,
            ["window_start", "window_end", "platform_id", "sentiment_label", "event_count"],
            ["event_count"],
            settings,
        )
        print(f"[RT-SENT] batch={batch_id} rows={written}")

    def news_batch(batch_df, batch_id: int) -> None:
        out = batch_df.select(
            "event_id",
            "event_time",
            "crawl_date",
            "crawl_time",
            "platform_id",
            "platform_name",
            "title",
            "url",
            "mobile_url",
            col("rank").alias("news_rank"),
            "sentiment_label",
            "sentiment_score",
            "ingest_ts",
        ).dropDuplicates(["event_id"])
        written = upsert_dataframe(
            out,
            NEWS_TABLE,
            [
                "event_id",
                "event_time",
                "crawl_date",
                "crawl_time",
                "platform_id",
                "platform_name",
                "title",
                "url",
                "mobile_url",
                "news_rank",
                "sentiment_label",
                "sentiment_score",
                "ingest_ts",
            ],
            [
                "event_time",
                "crawl_date",
                "crawl_time",
                "platform_id",
                "platform_name",
                "title",
                "url",
                "mobile_url",
                "news_rank",
                "sentiment_label",
                "sentiment_score",
                "ingest_ts",
            ],
            settings,
        )
        print(f"[RT-NEWS] batch={batch_id} rows={written}")

    hot_writer = (
        hot_agg.writeStream.foreachBatch(hot_batch)
        .outputMode("update")
        .option("checkpointLocation", args.hot_checkpoint)
    )
    sentiment_writer = (
        sentiment_agg.writeStream.foreachBatch(sentiment_batch)
        .outputMode("update")
        .option("checkpointLocation", args.sentiment_checkpoint)
    )
    news_writer = (
        events.writeStream.foreachBatch(news_batch)
        .outputMode("append")
        .option("checkpointLocation", args.news_checkpoint)
    )

    if args.once:
        hot_query = hot_writer.trigger(availableNow=True).start()
        sentiment_query = sentiment_writer.trigger(availableNow=True).start()
        news_query = news_writer.trigger(availableNow=True).start()
    else:
        hot_query = hot_writer.trigger(processingTime=args.trigger).start()
        sentiment_query = sentiment_writer.trigger(processingTime=args.trigger).start()
        news_query = news_writer.trigger(processingTime=args.trigger).start()

    try:
        hot_query.awaitTermination()
        sentiment_query.awaitTermination()
        news_query.awaitTermination()
    finally:
        for query in spark.streams.active:
            query.stop()
        spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
