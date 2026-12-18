"""教学班（开课）数据访问层：t_course_offering 表的 SQL 读写。

注意：enrolled_count 由数据库触发器自动维护，应用层不直接修改该字段。
"""
from __future__ import annotations

from typing import Any, Dict, List

from pymysql.connections import Connection


def list_offerings(conn: Connection, term: str | None = None, course_id: str | None = None,
                   teacher_id: str | None = None, keyword: str | None = None) -> List[Dict[str, Any]]:
    sql = """
        SELECT o.offering_id, o.course_id, c.course_name, c.credit, c.course_type,
               o.teacher_id, t.t_name AS teacher_name, o.term, o.capacity, o.enrolled_count,
               (o.capacity - o.enrolled_count) AS remaining,
               o.classroom, o.schedule
        FROM t_course_offering o
        JOIN t_course c ON c.course_id = o.course_id
        JOIN t_teacher t ON t.teacher_id = o.teacher_id
        WHERE 1 = 1
    """
    params: List[Any] = []
    if term:
        sql += " AND o.term = %s"
        params.append(term)
    if course_id:
        sql += " AND o.course_id = %s"
        params.append(course_id)
    if teacher_id:
        sql += " AND o.teacher_id = %s"
        params.append(teacher_id)
    if keyword:
        sql += " AND (c.course_name LIKE %s OR t.t_name LIKE %s OR o.classroom LIKE %s)"
        like = f"%{keyword.strip()}%"
        params.extend([like, like, like])
    sql += " ORDER BY o.term DESC, o.course_id, o.offering_id"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def get_offering(conn: Connection, offering_id: int) -> Dict[str, Any] | None:
    sql = """
        SELECT o.offering_id, o.course_id, c.course_name, c.credit, c.course_type,
               o.teacher_id, t.t_name AS teacher_name, o.term, o.capacity, o.enrolled_count,
               (o.capacity - o.enrolled_count) AS remaining, o.classroom, o.schedule
        FROM t_course_offering o
        JOIN t_course c ON c.course_id = o.course_id
        JOIN t_teacher t ON t.teacher_id = o.teacher_id
        WHERE o.offering_id = %s
    """
    with conn.cursor() as cur:
        cur.execute(sql, (offering_id,))
        return cur.fetchone()


def create_offering(conn: Connection, data: Dict[str, Any]) -> int:
    sql = """
        INSERT INTO t_course_offering (course_id, teacher_id, term, capacity, classroom, schedule)
        VALUES (%s, %s, %s, %s, %s, %s)
    """
    with conn.cursor() as cur:
        cur.execute(sql, (
            data["course_id"], data["teacher_id"], data["term"], data["capacity"],
            data.get("classroom"), data.get("schedule"),
        ))
        return int(cur.lastrowid)


def update_offering(conn: Connection, offering_id: int, data: Dict[str, Any]) -> int:
    sql = """
        UPDATE t_course_offering
        SET course_id=%s, teacher_id=%s, term=%s, capacity=%s, classroom=%s, schedule=%s
        WHERE offering_id=%s
    """
    with conn.cursor() as cur:
        return cur.execute(sql, (
            data["course_id"], data["teacher_id"], data["term"], data["capacity"],
            data.get("classroom"), data.get("schedule"), offering_id,
        ))


def delete_offering(conn: Connection, offering_id: int) -> int:
    with conn.cursor() as cur:
        return cur.execute("DELETE FROM t_course_offering WHERE offering_id = %s", (offering_id,))