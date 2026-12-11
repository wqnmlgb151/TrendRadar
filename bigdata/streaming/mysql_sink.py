# coding=utf-8
"""MySQL upsert 工具：按主键幂等写入实时窗口结果。"""

from __future__ import annotations

from typing import List, Optional, Sequence

import pymysql
from pyspark.sql import DataFrame

from bigdata.common.settings import Settings


def upsert_dataframe(
    df: DataFrame,
    table: str,
    columns: Sequence[str],
    update_columns: Sequence[str],
    settings: Optional[Settings] = None,
) -> int:
    """把 DataFrame 的指定列 upsert 到 MySQL；返回写入行数。"""
    settings = settings or Settings.from_env()
    rows = df.select(*columns).collect()
    if not rows:
        return 0

    connection = pymysql.connect(
        host=settings.mysql_host,
        port=settings.mysql_port,
        user=settings.mysql_user,
        password=settings.mysql_password,
        database=settings.mysql_database,
        charset="utf8mb4",
        autocommit=False,
    )
    placeholders = ",".join(["%s"] * len(columns))
    updates = ",".join(f"{name}=VALUES({name})" for name in update_columns)
    sql = (
        f"INSERT INTO {table} ({','.join(columns)}) VALUES ({placeholders}) "
        f"ON DUPLICATE KEY UPDATE {updates}"
    )
    values = [tuple(row[name] for name in columns) for row in rows]

    try:
        with connection.cursor() as cursor:
            cursor.executemany(sql, values)
        connection.commit()
    finally:
        connection.close()
    return len(values)
