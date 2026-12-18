"""选课记录数据访问层：查询选课/名单，以及调用数据库存储过程完成选课/退选。"""
from __future__ import annotations

from typing import Any, Dict, List

from pymysql.connections import Connection

from .. import db


def call_sp_enroll(conn: Connection, student_id: str, offering_id: int) -> None:
    """调用甲提供的 sp_enroll 存储过程。

    该过程内部完成：锁学生行、学籍校验(E101/E102)、教学班存在(E103)、
    同学期重复课程(E104)、先修校验(E105)、25 学分上限(E106)、
    锁教学班行容量校验(E107)，并插入选课记录（触发器自动 enrolled_count+1）。
    所有业务规则以数据库为准，应用层不重复实现，避免两层规则不一致。
    """
    db.call_procedure(conn, "sp_enroll", (student_id, offering_id))


def call_sp_drop_course(conn: Connection, student_id: str, offering_id: int) -> None:
    """调用 sp_drop_course：锁选课记录，E201 不存在、E202 已出分不可退选，删除后触发器 -1。"""
    db.call_procedure(conn, "sp_drop_course", (student_id, offering_id))


def list_student_enrollments(conn: Connection, student_id: str, term: str | None = None) -> List[Dict[str, Any]]:
    """查询某学生的选课记录（我的选课/课表）。"""
    sql = """
        SELECT e.enrollment_id, e.offering_id, o.term, o.course_id, c.course_name, c.credit,
               c.course_type, o.teacher_id, t.t_name AS teacher_name, o.classroom, o.schedule,
               o.capacity, o.enrolled_count, e.grade, e.grade_status,
               DATE_FORMAT(e.enroll_time, '%%Y-%%m-%%d %%H:%%i:%%s') AS enroll_time
        FROM t_enrollment e
        JOIN t_course_offering o ON o.offering_id = e.offering_id
        JOIN t_course c ON c.course_id = o.course_id
        JOIN t_teacher t ON t.teacher_id = o.teacher_id
        WHERE e.student_id = %s
    """
    params: List[Any] = [student_id]
    if term:
        sql += " AND o.term = %s"
        params.append(term)
    sql += " ORDER BY o.term DESC, o.course_id"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def list_roster(conn: Connection, offering_id: int) -> List[Dict[str, Any]]:
    """查询某教学班的学生名单与成绩（教师录成绩页面使用）。"""
    sql = """
        SELECT e.enrollment_id, e.student_id, s.s_name AS student_name, s.gender,
               c.class_name, e.grade, e.grade_status,
               DATE_FORMAT(e.enroll_time, '%%Y-%%m-%%d %%H:%%i:%%s') AS enroll_time
        FROM t_enrollment e
        JOIN t_student s ON s.student_id = e.student_id
        JOIN t_class c ON c.class_id = s.class_id
        WHERE e.offering_id = %s
        ORDER BY e.student_id
    """
    with conn.cursor() as cur:
        cur.execute(sql, (offering_id,))
        return list(cur.fetchall())