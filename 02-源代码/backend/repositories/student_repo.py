"""学生数据访问层：只负责 t_student 表的 SQL 读写（不返回 password_hash）。"""
from __future__ import annotations

from typing import Any, Dict, List

from pymysql.connections import Connection

_STUDENT_COLUMNS = """
    s.student_id, s.s_name, s.gender,
    DATE_FORMAT(s.birth_date, '%%Y-%%m-%%d') AS birth_date,
    s.class_id, c.class_name, s.phone, s.s_status,
    DATE_FORMAT(s.created_at, '%%Y-%%m-%%d %%H:%%i:%%s') AS created_at
"""


def list_students(conn: Connection, keyword: str | None = None, class_id: int | None = None,
                  s_status: str | None = None) -> List[Dict[str, Any]]:
    """多条件查询学生：关键字（学号/姓名/电话）+ 班级 + 学籍状态。"""
    sql = f"""
        SELECT {_STUDENT_COLUMNS}
        FROM t_student s
        JOIN t_class c ON c.class_id = s.class_id
        WHERE 1 = 1
    """
    params: List[Any] = []
    if keyword:
        sql += " AND (s.student_id LIKE %s OR s.s_name LIKE %s OR s.phone LIKE %s)"
        like = f"%{keyword.strip()}%"
        params.extend([like, like, like])
    if class_id is not None:
        sql += " AND s.class_id = %s"
        params.append(class_id)
    if s_status:
        sql += " AND s.s_status = %s"
        params.append(s_status)
    sql += " ORDER BY s.student_id"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def get_student(conn: Connection, student_id: str) -> Dict[str, Any] | None:
    sql = f"""
        SELECT {_STUDENT_COLUMNS}
        FROM t_student s JOIN t_class c ON c.class_id = s.class_id
        WHERE s.student_id = %s
    """
    with conn.cursor() as cur:
        cur.execute(sql, (student_id,))
        return cur.fetchone()


def create_student(conn: Connection, data: Dict[str, Any], password_hash: str) -> None:
    sql = """
        INSERT INTO t_student (student_id, s_name, gender, birth_date, class_id, phone, password_hash, s_status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """
    with conn.cursor() as cur:
        cur.execute(sql, (
            data["student_id"], data["s_name"], data["gender"], data.get("birth_date"),
            data["class_id"], data.get("phone"), password_hash, data["s_status"],
        ))


def update_student(conn: Connection, student_id: str, data: Dict[str, Any]) -> int:
    sql = """
        UPDATE t_student
        SET s_name=%s, gender=%s, birth_date=%s, class_id=%s, phone=%s, s_status=%s
        WHERE student_id=%s
    """
    with conn.cursor() as cur:
        return cur.execute(sql, (
            data["s_name"], data["gender"], data.get("birth_date"), data["class_id"],
            data.get("phone"), data["s_status"], student_id,
        ))


def delete_student(conn: Connection, student_id: str) -> int:
    with conn.cursor() as cur:
        return cur.execute("DELETE FROM t_student WHERE student_id = %s", (student_id,))


def update_student_password(conn: Connection, student_id: str, password_hash: str) -> int:
    with conn.cursor() as cur:
        return cur.execute("UPDATE t_student SET password_hash=%s WHERE student_id=%s", (password_hash, student_id))