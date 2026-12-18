"""班级数据访问层：只负责 t_class 表的 SQL 读写。"""
from __future__ import annotations

from typing import Any, Dict, List

from pymysql.connections import Connection


def list_classes(conn: Connection, keyword: str | None = None, major: str | None = None,
                 grade: int | None = None) -> List[Dict[str, Any]]:
    """多条件查询班级：支持名称/专业/班主任关键字、专业、年级。"""
    sql = """
        SELECT c.class_id, c.class_name, c.major, c.grade, c.advisor,
               (SELECT COUNT(*) FROM t_student s WHERE s.class_id = c.class_id) AS student_count
        FROM t_class c
        WHERE 1 = 1
    """
    params: List[Any] = []
    if keyword:
        sql += " AND (c.class_name LIKE %s OR c.major LIKE %s OR c.advisor LIKE %s)"
        like = f"%{keyword.strip()}%"
        params.extend([like, like, like])
    if major:
        sql += " AND c.major LIKE %s"
        params.append(f"%{major.strip()}%")
    if grade is not None:
        sql += " AND c.grade = %s"
        params.append(grade)
    sql += " ORDER BY c.grade DESC, c.class_id"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def get_class(conn: Connection, class_id: int) -> Dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM t_class WHERE class_id = %s", (class_id,))
        return cur.fetchone()


def find_class_by_name(conn: Connection, class_name: str) -> Dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM t_class WHERE class_name = %s", (class_name,))
        return cur.fetchone()


def create_class(conn: Connection, data: Dict[str, Any]) -> int:
    sql = "INSERT INTO t_class (class_name, major, grade, advisor) VALUES (%s, %s, %s, %s)"
    with conn.cursor() as cur:
        cur.execute(sql, (data["class_name"], data["major"], data["grade"], data.get("advisor")))
        return int(cur.lastrowid)


def update_class(conn: Connection, class_id: int, data: Dict[str, Any]) -> int:
    sql = "UPDATE t_class SET class_name=%s, major=%s, grade=%s, advisor=%s WHERE class_id=%s"
    with conn.cursor() as cur:
        return cur.execute(sql, (data["class_name"], data["major"], data["grade"], data.get("advisor"), class_id))


def delete_class(conn: Connection, class_id: int) -> int:
    with conn.cursor() as cur:
        return cur.execute("DELETE FROM t_class WHERE class_id = %s", (class_id,))