"""数据库访问基础模块（基础设施层）。

职责：
- 创建 PyMySQL 连接（DictCursor，返回字段名映射的字典）；
- 提供 transaction() 上下文管理器：正常结束提交、异常回滚并统一翻译数据库错误；
- 提供 call_procedure() 封装存储过程调用。
业务 SQL 全部放在 repositories 中，service 不直接拼接 SQL，保证分层清晰。
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator, Sequence

import pymysql

from .config import settings
from .errors import AppError, translate_db_error


def new_connection() -> pymysql.connections.Connection:
    """创建一个新的数据库连接（关闭自动提交，事务由代码显式控制）。"""
    return pymysql.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_password,
        database=settings.db_name,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
        connect_timeout=5,
    )


@contextmanager
def transaction() -> Iterator[pymysql.connections.Connection]:
    """事务上下文管理器。

    用法：
        with db.transaction() as conn:
            repo.insert(conn, ...)
            repo.update(conn, ...)
    任意一步抛错都会回滚事务；MySQL 异常会被翻译为 AppError。
    注意：存储过程 sp_enroll / sp_drop_course / sp_input_grade 内部也使用事务，
    在外层事务中调用时由存储过程自行 COMMIT/ROLLBACK，这里额外 commit 无副作用。
    """
    conn = new_connection()
    try:
        yield conn
        conn.commit()
    except AppError:
        conn.rollback()
        raise
    except pymysql.MySQLError as exc:
        conn.rollback()
        raise translate_db_error(exc) from exc
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def call_procedure(conn: pymysql.connections.Connection, name: str, args: Sequence[Any]) -> None:
    """调用存储过程并消费返回结果集（本项目的存储过程没有 OUT 参数与返回结果集）。"""
    with conn.cursor() as cursor:
        cursor.callproc(name, tuple(args))
        # 消费可能存在的额外结果集，避免残留影响后续语句
        while cursor.nextset():
            pass