# coding=utf-8
"""DWD → DWS：平台小时汇总、关键词小时汇总、情感小时汇总。

用法（VM）:
    spark-submit --master yarn --deploy-mode client \
      bigdata/warehouse/build_dws.py --dt 2025-12-27
"""

from __future__ import annotations

import argparse
from typing import List, Optional

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.functions import (
    avg,
    col,
    count,
    countDistinct,
    explode,
    hour,
    length,
    lpad,
    round,
    sum,
    when,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="DWD → DWS")
    parser.add_argument("--dt", help="只处理某个日期分区，如 2025-12-27")
    return parser


def write_table(df: DataFrame, table: str, path: str) -> None:
    df.write.mode("overwrite").partitionBy("dt").parquet(path)
    df.sparkSession.sql(f"MSCK REPAIR TABLE {table}")


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    spark = (
        SparkSession.builder.appName("trendradar-dws")
        .enableHiveSupport()
        .getOrCreate()
    )
    spark.conf.set("spark.sql.session.timeZone", "Asia/Shanghai")
    spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")
    spark.sparkContext.setLogLevel("WARN")

    dwd = spark.table("trendradar.dwd_news_detail")
    if args.dt:
        dwd = dwd.where(col("dt") == args.dt)
    dwd = dwd.withColumn(
        "hr", lpad(hour(col("event_time")).cast("string"), 2, "0")
    )

    platform_hourly = dwd.groupBy("dt", "hr", "platform_id", "platform_name").agg(
        count("*").alias("event_count"),
        countDistinct("title").alias("unique_news"),
        round(avg("rank"), 2).alias("avg_rank"),
        sum(when(col("sentiment_label") == "positive", 1).otherwise(0)).alias(
            "positive_count"
        ),
        sum(when(col("sentiment_label") == "neutral", 1).otherwise(0)).alias(
            "neutral_count"
        ),
        sum(when(col("sentiment_label") == "negative", 1).otherwise(0)).alias(
            "negative_count"
        ),
    )

    keyword_hourly = (
        dwd.select("dt", "hr", "platform_id", explode("tokens").alias("keyword"))
        .where(length(col("keyword")) > 1)
        .groupBy("dt", "hr", "platform_id", "keyword")
        .agg(count("*").alias("mention_count"))
    )

    sentiment_hourly = dwd.groupBy(
        "dt", "hr", "platform_id", "sentiment_label"
    ).agg(count("*").alias("event_count"))

    write_table(
        platform_hourly,
        "trendradar.dws_platform_hourly",
        "hdfs://localhost:9000/warehouse/trendradar.db/dws_platform_hourly",
    )
    write_table(
        keyword_hourly,
        "trendradar.dws_keyword_hourly",
        "hdfs://localhost:9000/warehouse/trendradar.db/dws_keyword_hourly",
    )
    write_table(
        sentiment_hourly,
        "trendradar.dws_sentiment_hourly",
        "hdfs://localhost:9000/warehouse/trendradar.db/dws_sentiment_hourly",
    )

    print(
        "[DWS] "
        f"platform={platform_hourly.count()} "
        f"keyword={keyword_hourly.count()} "
        f"sentiment={sentiment_hourly.count()} "
        f"dt={args.dt or 'ALL'}"
    )
    spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
