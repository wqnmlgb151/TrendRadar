# coding=utf-8
"""标题 TF-IDF + KMeans 聚类，轮廓系数选 k。

用法（VM）:
    bash infra/scripts/run_ads.sh 2025-12-27
"""

from __future__ import annotations

import argparse
from typing import List, Optional, Tuple

from pyspark.ml.clustering import KMeans
from pyspark.ml.evaluation import ClusteringEvaluator
from pyspark.ml.feature import CountVectorizer, IDF
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.functions import col, size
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
    parser = argparse.ArgumentParser(description="KMeans 标题聚类")
    parser.add_argument("--dt", help="日期分区，默认 DWD 最新一天")
    parser.add_argument("--k", type=int, default=8, help="输出聚类数，默认 8")
    args = parser.parse_args(argv)

    spark = (
        SparkSession.builder.appName("trendradar-kmeans")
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
        print(f"[KMEANS] no rows for dt={dt}")
        spark.stop()
        return 1

    vectorizer = CountVectorizer(
        inputCol="tokens",
        outputCol="raw_features",
        vocabSize=2000,
        minDF=2.0,
    )
    vectorizer_model = vectorizer.fit(source)
    vectorized = vectorizer_model.transform(source)

    idf = IDF(inputCol="raw_features", outputCol="features")
    idf_model = idf.fit(vectorized)
    data = idf_model.transform(vectorized)

    evaluator = ClusteringEvaluator(
        featuresCol="features",
        metricName="silhouette",
        distanceMeasure="squaredEuclidean",
    )

    candidates = {}
    best_k = None
    best_score = None
    for k_candidate in range(2, 13):
        model_candidate = KMeans(
            featuresCol="features",
            predictionCol="prediction",
            k=k_candidate,
            seed=42,
            maxIter=20,
        ).fit(data)
        predictions_candidate = model_candidate.transform(data)
        score_candidate = evaluator.evaluate(predictions_candidate)
        candidates[k_candidate] = (score_candidate, model_candidate, predictions_candidate)
        print(f"[KMEANS] k={k_candidate} silhouette={score_candidate:.4f}")
        if best_score is None or score_candidate > best_score:
            best_score, best_k = score_candidate, k_candidate

    target_k = args.k if args.k in candidates else 8
    score, model, predictions = candidates[target_k]
    k = target_k
    print(f"[KMEANS] output_k={k} silhouette={score:.4f} best_metric_k={best_k} best_silhouette={best_score:.4f}")
    vocab = vectorizer_model.vocabulary

    rows = []
    for cluster_id, center in enumerate(model.clusterCenters()):
        top_indices = sorted(
            range(len(center)), key=lambda index: center[index], reverse=True
        )[:8]
        terms = [vocab[index] for index in top_indices if index < len(vocab)]
        count = predictions.filter(col("prediction") == cluster_id).count()
        rows.append(
            (
                "kmeans",
                cluster_id,
                "/".join(terms[:3]),
                count,
                " ".join(terms),
                float(score),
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

    print(f"[KMEANS] output_k={k} silhouette={score:.4f} rows={written} dt={dt}")
    spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
