# coding=utf-8
"""Spark SQL 离线报表：平台活跃度、关键词 TopN、情感趋势。

结果写 Hive ADS，并镜像到 MySQL serving 表。
用法（VM）:
    bash infra/scripts/run_ads.sh 2025-12-27
"""

from __future__ import annotations

import argparse
from typing import List, Optional

from pyspark.sql import DataFrame, SparkSession

from bigdata.common.settings import Settings
from bigdata.streaming.mysql_sink import upsert_dataframe


def write_hive(df: DataFrame, table: str, path: str) -> None:
    df.write.mode("overwrite").partitionBy("dt").parquet(path)
    df.sparkSession.sql(f"MSCK REPAIR TABLE {table}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ADS 离线报表")
    parser.add_argument("--dt", help="只处理某个日期分区，如 2025-12-27")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    spark = (
        SparkSession.builder.appName("trendradar-ads-report")
        .enableHiveSupport()
        .getOrCreate()
    )
    spark.conf.set("spark.sql.session.timeZone", "Asia/Shanghai")
    spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")
    spark.sparkContext.setLogLevel("WARN")

    where = f"WHERE dt = '{args.dt}'" if args.dt else ""

    platform = spark.sql(
        f"""
        SELECT
          dt,
          platform_id,
          platform_name,
          sum(event_count) AS event_count,
          sum(unique_news) AS unique_news,
          round(avg(avg_rank), 2) AS avg_rank,
          sum(positive_count) AS positive_count,
          sum(neutral_count) AS neutral_count,
          sum(negative_count) AS negative_count
        FROM trendradar.dws_platform_hourly
        {where}
        GROUP BY dt, platform_id, platform_name
        """
    )

    keyword = spark.sql(
        f"""
        SELECT dt, keyword, mention_count, rank_no
        FROM (
          SELECT
            dt,
            keyword,
            sum(mention_count) AS mention_count,
            row_number() OVER (PARTITION BY dt ORDER BY sum(mention_count) DESC) AS rank_no
          FROM trendradar.dws_keyword_hourly
          {where}
          GROUP BY dt, keyword
        ) ranked
        WHERE rank_no <= 50
        """
    )

    sentiment = spark.sql(
        f"""
        SELECT dt, hr, sentiment_label, sum(event_count) AS event_count
        FROM trendradar.dws_sentiment_hourly
        {where}
        GROUP BY dt, hr, sentiment_label
        """
    )

    write_hive(
        platform,
        "trendradar.ads_platform_activity",
        "hdfs://localhost:9000/warehouse/trendradar.db/ads_platform_activity",
    )
    write_hive(
        keyword,
        "trendradar.ads_keyword_topn",
        "hdfs://localhost:9000/warehouse/trendradar.db/ads_keyword_topn",
    )
    write_hive(
        sentiment,
        "trendradar.ads_sentiment_trend",
        "hdfs://localhost:9000/warehouse/trendradar.db/ads_sentiment_trend",
    )

    settings = Settings.from_env()
    platform_rows = upsert_dataframe(
        platform,
        "ads_platform_activity",
        [
            "dt",
            "platform_id",
            "platform_name",
            "event_count",
            "unique_news",
            "avg_rank",
            "positive_count",
            "neutral_count",
            "negative_count",
        ],
        [
            "platform_name",
            "event_count",
            "unique_news",
            "avg_rank",
            "positive_count",
            "neutral_count",
            "negative_count",
        ],
        settings,
    )
    keyword_rows = upsert_dataframe(
        keyword,
        "ads_keyword_topn",
        ["dt", "keyword", "mention_count", "rank_no"],
        ["mention_count", "rank_no"],
        settings,
    )
    sentiment_rows = upsert_dataframe(
        sentiment,
        "ads_sentiment_trend",
        ["dt", "hr", "sentiment_label", "event_count"],
        ["event_count"],
        settings,
    )

    print(
        f"[ADS] platform={platform_rows} keyword={keyword_rows} "
        f"sentiment={sentiment_rows} dt={args.dt or 'ALL'}"
    )
    spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
