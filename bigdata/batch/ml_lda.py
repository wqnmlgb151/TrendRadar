# coding=utf-8
"""标题 CountVectorizer + LDA 主题模型。

用法（VM）:
    bash infra/scripts/run_ads.sh 2025-12-27
"""

from __future__ import annotations

import argparse
from typing import List, Optional

from pyspark.ml.clustering import LDA
from pyspark.ml.feature import CountVectorizer
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.functions import col, size, udf
from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
)

from bigdata.common.settings import Settings
from bigdata.streaming.mysql_sink import upsert_dataframe

RESULT_SCHEMA = StructType(
    [
        StructField("method", StringType()),
        StructField("cluster_id", IntegerType()),
        StructField("cluster_name", StringType()),
        StructField("news_count", LongType()),
        StructField("top_terms", StringType()),
        StructField("metric", DoubleType()),
        StructField("dt", StringType()),
    ]
)


def latest_dt(spark: SparkSession) -> str:
    row = spark.sql("SELECT max(dt) AS dt FROM trendradar.dwd_news_detail").collect()[0]
    if not row["dt"]:
        raise RuntimeError("DWD 没有可用分区")
    return row["dt"]


def write_hive(df: DataFrame) -> None:
    path = "hdfs://localhost:9000/warehouse/trendradar.db/ads_topic_cluster"
    df.write.mode("overwrite").partitionBy("dt", "method").parquet(path)
    df.sparkSession.sql("MSCK REPAIR TABLE trendradar.ads_topic_cluster")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="LDA 主题模型")
    parser.add_argument("--dt", help="日期分区，默认 DWD 最新一天")
    parser.add_argument("--k", type=int, default=8, help="主题数，默认 8")
    args = parser.parse_args(argv)

    spark = (
        SparkSession.builder.appName("trendradar-lda")
        .enableHiveSupport()
        .getOrCreate()
    )
    spark.conf.set("spark.sql.session.timeZone", "Asia/Shanghai")
    spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")
    spark.sparkContext.setLogLevel("WARN")

    dt = args.dt or latest_dt(spark)
    source = (
        spark.table("trendradar.dwd_news_detail")
        .where(col("dt") == dt)
        .select("event_id", "title", "tokens")
        .where(size(col("tokens")) > 0)
    )
    if source.rdd.isEmpty():
        print(f"[LDA] no rows for dt={dt}")
        spark.stop()
        return 1

    vectorizer = CountVectorizer(
        inputCol="tokens",
        outputCol="raw_features",
        vocabSize=2000,
        minDF=2.0,
    )
    vectorizer_model = vectorizer.fit(source)
    data = vectorizer_model.transform(source)
    vocab = vectorizer_model.vocabulary

    model = LDA(
        k=args.k,
        maxIter=10,
        featuresCol="raw_features",
        seed=42,
    ).fit(data)
    perplexity = float(model.logPerplexity(data))

    topics = model.describeTopics(maxTermsPerTopic=8).collect()
    argmax = udf(lambda vector: int(vector.argmax()), IntegerType())
    assigned = model.transform(data).withColumn(
        "topic", argmax(col("topicDistribution"))
    )
    counts = {
        int(row["topic"]): int(row["count"])
        for row in assigned.groupBy("topic").count().collect()
    }

    rows = []
    for row in topics:
        indices = list(row["termIndices"])
        terms = [vocab[index] for index in indices if index < len(vocab)]
        topic_id = int(row["topic"])
        rows.append(
            (
                "lda",
                topic_id,
                "/".join(terms[:3]),
                counts.get(topic_id, 0),
                " ".join(terms),
                perplexity,
                dt,
            )
        )

    result = spark.createDataFrame(rows, schema=RESULT_SCHEMA)
    write_hive(result)
    settings = Settings.from_env()
    written = upsert_dataframe(
        result,
        "ads_topic_cluster",
        [
            "dt",
            "method",
            "cluster_id",
            "cluster_name",
            "news_count",
            "top_terms",
            "metric",
        ],
        ["cluster_name", "news_count", "top_terms", "metric"],
        settings,
    )

    print(
        f"[LDA] k={args.k} log_perplexity={perplexity:.4f} "
        f"topics={len(rows)} rows={written} dt={dt}"
    )
    spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
