# coding=utf-8
"""MySQL 查询封装。"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional, Sequence

import pymysql
from pymysql.cursors import DictCursor

from bigdata.common.settings import Settings


@contextmanager
def get_connection(settings: Optional[Settings] = None) -> Iterator[Any]:
    settings = settings or Settings.from_env()
    connection = pymysql.connect(
        host=settings.mysql_host,
        port=settings.mysql_port,
        user=settings.mysql_user,
        password=settings.mysql_password,
        database=settings.mysql_database,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=True,
    )
    try:
        yield connection
    finally:
        connection.close()


def query(
    sql: str,
    params: Sequence[Any] = (),
    settings: Optional[Settings] = None,
) -> List[Dict[str, Any]]:
    with get_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return list(cursor.fetchall())


def query_one(
    sql: str,
    params: Sequence[Any] = (),
    settings: Optional[Settings] = None,
) -> Optional[Dict[str, Any]]:
    rows = query(sql, params, settings)
    return rows[0] if rows else None
