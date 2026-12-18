"""登录账号查询数据访问层：按账号在三类角色表中查找登录信息。"""
from __future__ import annotations

from typing import Any, Dict, List

from pymysql.connections import Connection


def find_admin(conn: Connection, account: str) -> Dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT admin_id, a_name, account, password_hash FROM t_admin WHERE account = %s",
            (account,),
        )
        return cur.fetchone()


def find_teacher(conn: Connection, teacher_id: str) -> Dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT teacher_id, t_name, title, dept, password_hash FROM t_teacher WHERE teacher_id = %s",
            (teacher_id,),
        )
        return cur.fetchone()


def find_student(conn: Connection, student_id: str) -> Dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT student_id, s_name, class_id, s_status, password_hash FROM t_student WHERE student_id = %s",
            (student_id,),
        )
        return cur.fetchone()


def list_all_login_accounts(conn: Connection) -> List[Dict[str, str]]:
    """列出全部可登录账号（供演示口令初始化脚本批量写入 password_hash）。"""
    accounts: List[Dict[str, str]] = []
    with conn.cursor() as cur:
        cur.execute("SELECT account FROM t_admin")
        accounts.extend({"table": "t_admin", "id": row["account"]} for row in cur.fetchall())
        cur.execute("SELECT teacher_id FROM t_teacher")
        accounts.extend({"table": "t_teacher", "id": row["teacher_id"]} for row in cur.fetchall())
        cur.execute("SELECT student_id FROM t_student")
        accounts.extend({"table": "t_student", "id": row["student_id"]} for row in cur.fetchall())
    return accounts


def update_password_hash(conn: Connection, table: str, id_value: str, password_hash: str) -> None:
    """按表批量初始化口令哈希；table 只能取代码内置白名单，避免 SQL 注入。"""
    whitelist = {
        "t_admin": ("account", "t_admin"),
        "t_teacher": ("teacher_id", "t_teacher"),
        "t_student": ("student_id", "t_student"),
    }
    if table not in whitelist:
        raise ValueError(f"unsupported table: {table}")
    id_column, _ = whitelist[table]
    with conn.cursor() as cur:
        cur.execute(f"UPDATE {table} SET password_hash = %s WHERE {id_column} = %s", (password_hash, id_value))