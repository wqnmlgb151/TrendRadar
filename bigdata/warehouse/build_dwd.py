# coding=utf-8
"""ODS → DWD：按 event_id 去重、解析时间、写明细层。

用法（VM）:
    spark-submit --master yarn --deploy-mode client \
      bigdata/warehouse/build_dwd.py --dt 2025-12-27
"""

from __future__ import annotations

import argparse
from typing import List, Optional

from pyspark.sql import SparkSession


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ODS → DWD")
    parser.add_argument("--dt", help="只处理某个日期分区，如 2025-12-27")
    parser.add_argument("--table", default="trendradar.dwd_news_detail")
    parser.add_argument(
        "--path",
        default="hdfs://localhost:9000/warehouse/trendradar.db/dwd_news_detail",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    spark = (
        SparkSession.builder.appName("trendradar-dwd")
        .enableHiveSupport()
        .getOrCreate()
    )
    spark.conf.set("spark.sql.session.timeZone", "Asia/Shanghai")
    spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")
    spark.sparkContext.setLogLevel("WARN")

    where = f"WHERE dt = '{args.dt}'" if args.dt else ""
    df = spark.sql(
        f"""
        SELECT
          event_id,
          to_timestamp(event_time) AS event_time,
          crawl_date,
          crawl_time,
          platform_id,
          platform_name,
          title,
          url,
          mobile_url,
          rank,
          sentiment_label,
          sentiment_score,
          tokens,
          to_timestamp(ingest_ts) AS ingest_ts,
          dt
        FROM (
          SELECT
            *,
            row_number() OVER (PARTITION BY event_id ORDER BY ingest_ts DESC) AS rn
          FROM trendradar.ods_news_event
          {where}
        ) ranked
        WHERE rn = 1
          AND event_id IS NOT NULL
          AND event_id != ''
          AND event_time IS NOT NULL
        """
    )

    count = df.count()
    df.write.mode("overwrite").partitionBy("dt").parquet(args.path)
    spark.sql(f"MSCK REPAIR TABLE {args.table}")
    print(f"[DWD] rows={count} dt={args.dt or 'ALL'}")
    spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
