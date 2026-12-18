"""课程与先修关系数据访问层。"""
from __future__ import annotations

from typing import Any, Dict, List

from pymysql.connections import Connection


def list_courses(conn: Connection, keyword: str | None = None, course_type: str | None = None) -> List[Dict[str, Any]]:
    """多条件查询课程，并聚合展示先修课程文本。"""
    sql = """
        SELECT c.course_id, c.course_name, c.credit, c.course_type, c.hours,
               (SELECT GROUP_CONCAT(CONCAT(p.prereq_course_id, ' ', pc.course_name) ORDER BY p.prereq_course_id SEPARATOR '、')
                FROM t_prerequisite p JOIN t_course pc ON pc.course_id = p.prereq_course_id
                WHERE p.course_id = c.course_id) AS prerequisites
        FROM t_course c
        WHERE 1 = 1
    """
    params: List[Any] = []
    if keyword:
        sql += " AND (c.course_id LIKE %s OR c.course_name LIKE %s)"
        like = f"%{keyword.strip()}%"
        params.extend([like, like])
    if course_type:
        sql += " AND c.course_type = %s"
        params.append(course_type)
    sql += " ORDER BY c.course_id"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def get_course(conn: Connection, course_id: str) -> Dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT course_id, course_name, credit, course_type, hours FROM t_course WHERE course_id = %s",
            (course_id,),
        )
        return cur.fetchone()


def create_course(conn: Connection, data: Dict[str, Any]) -> None:
    sql = "INSERT INTO t_course (course_id, course_name, credit, course_type, hours) VALUES (%s, %s, %s, %s, %s)"
    with conn.cursor() as cur:
        cur.execute(sql, (data["course_id"], data["course_name"], data["credit"], data["course_type"], data["hours"]))


def update_course(conn: Connection, course_id: str, data: Dict[str, Any]) -> int:
    sql = "UPDATE t_course SET course_name=%s, credit=%s, course_type=%s, hours=%s WHERE course_id=%s"
    with conn.cursor() as cur:
        return cur.execute(sql, (
            data["course_name"], data["credit"], data["course_type"], data["hours"], course_id,
        ))


def delete_course(conn: Connection, course_id: str) -> int:
    with conn.cursor() as cur:
        return cur.execute("DELETE FROM t_course WHERE course_id = %s", (course_id,))


def list_prerequisites(conn: Connection, course_id: str | None = None) -> List[Dict[str, Any]]:
    """查询先修关系；传入 course_id 时仅看该课程的先修课。"""
    sql = """
        SELECT p.course_id, c.course_name,
               p.prereq_course_id, pc.course_name AS prereq_course_name
        FROM t_prerequisite p
        JOIN t_course c ON c.course_id = p.course_id
        JOIN t_course pc ON pc.course_id = p.prereq_course_id
        WHERE 1 = 1
    """
    params: List[Any] = []
    if course_id:
        sql += " AND p.course_id = %s"
        params.append(course_id)
    sql += " ORDER BY p.course_id, p.prereq_course_id"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def add_prerequisite(conn: Connection, course_id: str, prereq_course_id: str) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO t_prerequisite (course_id, prereq_course_id) VALUES (%s, %s)",
            (course_id, prereq_course_id),
        )


def delete_prerequisite(conn: Connection, course_id: str, prereq_course_id: str) -> int:
    with conn.cursor() as cur:
        return cur.execute(
            "DELETE FROM t_prerequisite WHERE course_id=%s AND prereq_course_id=%s",
            (course_id, prereq_course_id),
        )