"""教师数据访问层：只负责 t_teacher 表的 SQL 读写（不返回 password_hash）。"""
from __future__ import annotations

from typing import Any, Dict, List

from pymysql.connections import Connection


def list_teachers(conn: Connection, keyword: str | None = None, title: str | None = None,
                  dept: str | None = None) -> List[Dict[str, Any]]:
    """多条件查询教师：关键字（工号/姓名）、职称、院系。"""
    sql = "SELECT teacher_id, t_name, title, dept FROM t_teacher WHERE 1 = 1"
    params: List[Any] = []
    if keyword:
        sql += " AND (teacher_id LIKE %s OR t_name LIKE %s)"
        like = f"%{keyword.strip()}%"
        params.extend([like, like])
    if title:
        sql += " AND title = %s"
        params.append(title)
    if dept:
        sql += " AND dept LIKE %s"
        params.append(f"%{dept.strip()}%")
    sql += " ORDER BY teacher_id"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def get_teacher(conn: Connection, teacher_id: str) -> Dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute("SELECT teacher_id, t_name, title, dept FROM t_teacher WHERE teacher_id = %s", (teacher_id,))
        return cur.fetchone()


def create_teacher(conn: Connection, data: Dict[str, Any], password_hash: str) -> None:
    sql = "INSERT INTO t_teacher (teacher_id, t_name, title, dept, password_hash) VALUES (%s, %s, %s, %s, %s)"
    with conn.cursor() as cur:
        cur.execute(sql, (data["teacher_id"], data["t_name"], data.get("title"), data.get("dept"), password_hash))


def update_teacher(conn: Connection, teacher_id: str, data: Dict[str, Any]) -> int:
    sql = "UPDATE t_teacher SET t_name=%s, title=%s, dept=%s WHERE teacher_id=%s"
    with conn.cursor() as cur:
        return cur.execute(sql, (data["t_name"], data.get("title"), data.get("dept"), teacher_id))


def delete_teacher(conn: Connection, teacher_id: str) -> int:
    with conn.cursor() as cur:
        return cur.execute("DELETE FROM t_teacher WHERE teacher_id = %s", (teacher_id,))


def update_teacher_password(conn: Connection, teacher_id: str, password_hash: str) -> int:
    with conn.cursor() as cur:
        return cur.execute("UPDATE t_teacher SET password_hash=%s WHERE teacher_id=%s", (password_hash, teacher_id))