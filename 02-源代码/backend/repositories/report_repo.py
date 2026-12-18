"""统计与报表数据访问层：全部基于甲创建的数据库视图查询，保证口径与数据库一致。

涉及视图：
- v_student_transcript   个人成绩单
- v_class_score_summary  班级成绩汇总
- v_course_ranking       课程班内排名
- v_academic_warning     学业预警名单
- v_offering_quota       教学班容量/剩余名额
"""
from __future__ import annotations

from typing import Any, Dict, List

from pymysql.connections import Connection


def transcripts(conn: Connection, student_id: str | None = None, term: str | None = None) -> List[Dict[str, Any]]:
    sql = """
        SELECT 学号 AS student_id, 姓名 AS student_name, 班级 AS class_name, 学期 AS term,
               课程编号 AS course_id, 课程名称 AS course_name, 学分 AS credit,
               课程性质 AS course_type, 任课教师 AS teacher_name, 成绩 AS grade,
               成绩状态 AS grade_status, 绩点 AS gpa
        FROM v_student_transcript
        WHERE 1 = 1
    """
    params: List[Any] = []
    if student_id:
        sql += " AND 学号 = %s"
        params.append(student_id)
    if term:
        sql += " AND 学期 = %s"
        params.append(term)
    sql += " ORDER BY 学号, 学期 DESC, 课程编号"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def class_summary(conn: Connection, term: str | None = None, class_id: int | None = None,
                  course_id: str | None = None, keyword: str | None = None) -> List[Dict[str, Any]]:
    sql = """
        SELECT 班级编号 AS class_id, 班级 AS class_name, 学期 AS term,
               课程编号 AS course_id, 课程名称 AS course_name,
               已出分人数 AS graded_count, 平均分 AS avg_score,
               最高分 AS max_score, 最低分 AS min_score, 及格率 AS pass_rate
        FROM v_class_score_summary
        WHERE 1 = 1
    """
    params: List[Any] = []
    if term:
        sql += " AND 学期 = %s"
        params.append(term)
    if class_id is not None:
        sql += " AND 班级编号 = %s"
        params.append(class_id)
    if course_id:
        sql += " AND 课程编号 = %s"
        params.append(course_id)
    if keyword:
        sql += " AND (课程名称 LIKE %s OR 课程编号 LIKE %s OR 班级 LIKE %s)"
        like = f"%{keyword.strip()}%"
        params.extend([like, like, like])
    sql += " ORDER BY 学期 DESC, 班级编号, 课程编号"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def ranking(conn: Connection, offering_id: int | None = None, term: str | None = None,
            course_id: str | None = None, course_name: str | None = None,
            student_id: str | None = None) -> List[Dict[str, Any]]:
    sql = """
        SELECT 教学班编号 AS offering_id, 课程名称 AS course_name, 学期 AS term,
               学号 AS student_id, 姓名 AS student_name, 成绩 AS grade, 班内排名 AS rank_no
        FROM v_course_ranking
        WHERE 1 = 1
    """
    params: List[Any] = []
    if offering_id is not None:
        sql += " AND 教学班编号 = %s"
        params.append(offering_id)
    if term:
        sql += " AND 学期 = %s"
        params.append(term)
    if course_id:
        # v_course_ranking 未直接暴露课程编号，通过课程名称子查询过滤
        sql += " AND 课程名称 = (SELECT course_name FROM t_course WHERE course_id = %s)"
        params.append(course_id)
    if course_name:
        sql += " AND 课程名称 LIKE %s"
        params.append(f"%{course_name.strip()}%")
    if student_id:
        sql += " AND 学号 = %s"
        params.append(student_id)
    sql += " ORDER BY 学期 DESC, 教学班编号, 班内排名, 学号"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def warnings(conn: Connection, student_id: str | None = None) -> List[Dict[str, Any]]:
    sql = """
        SELECT 学号 AS student_id, 姓名 AS student_name, 班级 AS class_name,
               不及格门数 AS failed_courses, 不及格学分 AS failed_credits,
               加权平均绩点 AS weighted_gpa
        FROM v_academic_warning
        WHERE 1 = 1
    """
    params: List[Any] = []
    if student_id:
        sql += " AND 学号 = %s"
        params.append(student_id)
    sql += " ORDER BY 不及格学分 DESC, 学号"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def quota(conn: Connection, term: str | None = None, keyword: str | None = None) -> List[Dict[str, Any]]:
    sql = """
        SELECT 教学班编号 AS offering_id, 课程编号 AS course_id, 课程名称 AS course_name,
               学分 AS credit, 任课教师 AS teacher_name, 学期 AS term,
               地点 AS classroom, 时间 AS schedule, 容量 AS capacity,
               已选人数 AS enrolled_count, 剩余名额 AS remaining,
               是否可选 AS selectable
        FROM v_offering_quota
        WHERE 1 = 1
    """
    params: List[Any] = []
    if term:
        sql += " AND 学期 = %s"
        params.append(term)
    if keyword:
        sql += " AND (课程名称 LIKE %s OR 课程编号 LIKE %s OR 任课教师 LIKE %s)"
        like = f"%{keyword.strip()}%"
        params.extend([like, like, like])
    sql += " ORDER BY 学期 DESC, 课程编号, 教学班编号"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def overview_counts(conn: Connection) -> Dict[str, Any]:
    """管理员首页统计卡片数据（来自基表/视图的数量汇总）。"""
    sql = """
        SELECT
          (SELECT COUNT(*) FROM t_student) AS student_count,
          (SELECT COUNT(*) FROM t_teacher) AS teacher_count,
          (SELECT COUNT(*) FROM t_course) AS course_count,
          (SELECT COUNT(*) FROM t_class) AS class_count,
          (SELECT COUNT(*) FROM t_course_offering) AS offering_count,
          (SELECT COUNT(*) FROM t_enrollment) AS enrollment_count,
          (SELECT COUNT(*) FROM v_academic_warning) AS warning_count
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone() or {}


def distinct_terms(conn: Connection) -> List[str]:
    """查询数据库中出现过的所有学期（含教学班表与成绩视图涉及的学期）。"""
    with conn.cursor() as cur:
        cur.execute("SELECT DISTINCT term FROM t_course_offering ORDER BY term DESC")
        return [row["term"] for row in cur.fetchall()]