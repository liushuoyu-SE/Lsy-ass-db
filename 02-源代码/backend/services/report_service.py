"""成绩单、班级汇总、课程排名、学业预警、导出与首页统计服务。

权限约定（与数据库 07_security.sql 的角色授权保持一致）：
- 学生：只能查看/导出自己的成绩单与本人排名；不能查看班级汇总与预警名单；
- 教师：可查看班级成绩汇总、排名与预警名单（用于教学分析）；
- 管理员：可查看所有统计报表与导出文件。
"""
from __future__ import annotations

import csv
import io
from typing import Any, Dict, List

from .. import db
from ..config import settings
from ..errors import AppError
from ..repositories import class_repo, course_repo, report_repo


def _to_csv_bytes(headers: List[str], rows: List[List[Any]]) -> bytes:
    """生成带 UTF-8 BOM 的 CSV，保证 Excel 直接打开中文不乱码。"""
    buffer = io.StringIO(newline="")
    buffer.write("\ufeff")
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if value is None else value for value in row])
    return buffer.getvalue().encode("utf-8")


def get_overview() -> Dict[str, Any]:
    with db.transaction() as conn:
        counts = report_repo.overview_counts(conn)
    return {"counts": counts, "current_term": settings.current_term}


def get_meta() -> Dict[str, Any]:
    """下拉框元数据：当前学期、数据库已有学期、班级/课程列表与各类枚举。"""
    with db.transaction() as conn:
        terms = report_repo.distinct_terms(conn)
        classes = class_repo.list_classes(conn)
        courses = course_repo.list_courses(conn)
    if settings.current_term not in terms:
        terms.insert(0, settings.current_term)
    return {
        "current_term": settings.current_term,
        "terms": terms,
        "classes": [{"class_id": c["class_id"], "class_name": c["class_name"]} for c in classes],
        "courses": [
            {"course_id": c["course_id"], "course_name": c["course_name"],
             "credit": c["credit"], "course_type": c["course_type"]}
            for c in courses
        ],
        "student_statuses": ["在读", "休学", "退学", "毕业"],
        "course_types": ["必修", "选修"],
        "teacher_titles": ["助教", "讲师", "副教授", "教授"],
    }

# ============================ 查询 ============================
def get_transcripts(user: Dict[str, Any], student_id: str | None = None,
                    term: str | None = None) -> List[Dict[str, Any]]:
    if user.get("role") == "student":
        # 学生角色强制使用令牌中的学号，禁止通过参数查看他人成绩单
        student_id = user["id"]
    with db.transaction() as conn:
        return report_repo.transcripts(conn, student_id, term)


def get_class_summary(user: Dict[str, Any], term: str | None = None, class_id: int | None = None,
                      course_id: str | None = None, keyword: str | None = None) -> List[Dict[str, Any]]:
    if user.get("role") not in ("admin", "teacher"):
        raise AppError("E403", "当前账号无权查看班级成绩汇总", 403)
    with db.transaction() as conn:
        return report_repo.class_summary(conn, term, class_id, course_id, keyword)


def get_ranking(user: Dict[str, Any], offering_id: int | None = None, term: str | None = None,
                course_id: str | None = None, course_name: str | None = None,
                student_id: str | None = None) -> List[Dict[str, Any]]:
    if user.get("role") == "student":
        if student_id and student_id != user["id"]:
            raise AppError("E403", "学生只能查看本人的课程排名", 403)
        student_id = user["id"]
    with db.transaction() as conn:
        return report_repo.ranking(conn, offering_id, term, course_id, course_name, student_id)


def get_warnings(user: Dict[str, Any]) -> List[Dict[str, Any]]:
    if user.get("role") not in ("admin", "teacher"):
        raise AppError("E403", "当前账号无权查看学业预警名单", 403)
    with db.transaction() as conn:
        return report_repo.warnings(conn)


def get_my_warning(user: Dict[str, Any]) -> Dict[str, Any]:
    """学生查看本人是否进入学业预警名单（仅返回本人记录，不泄露他人信息）。"""
    if user.get("role") != "student":
        raise AppError("E403", "仅学生账号可查看本人预警状态", 403)
    with db.transaction() as conn:
        rows = report_repo.warnings(conn, student_id=user["id"])
    return {"warning": bool(rows), "record": rows[0] if rows else None}

# ============================ 导出 CSV ============================
def export_transcripts(user: Dict[str, Any], term: str | None = None) -> tuple[str, bytes]:
    data = get_transcripts(user, term=term)
    headers = ["学号", "姓名", "班级", "学期", "课程编号", "课程名称", "学分", "课程性质", "任课教师", "成绩", "成绩状态", "绩点"]
    rows = [[r["student_id"], r["student_name"], r["class_name"], r["term"], r["course_id"],
             r["course_name"], r["credit"], r["course_type"], r["teacher_name"],
             r["grade"], r["grade_status"], r["gpa"]] for r in data]
    return "个人成绩单.csv", _to_csv_bytes(headers, rows)


def export_class_summary(user: Dict[str, Any], term: str | None = None, class_id: int | None = None,
                         course_id: str | None = None, keyword: str | None = None) -> tuple[str, bytes]:
    data = get_class_summary(user, term, class_id, course_id, keyword)
    headers = ["班级编号", "班级", "学期", "课程编号", "课程名称", "已出分人数", "平均分", "最高分", "最低分", "及格率(%)"]
    rows = [[r["class_id"], r["class_name"], r["term"], r["course_id"], r["course_name"],
             r["graded_count"], r["avg_score"], r["max_score"], r["min_score"], r["pass_rate"]] for r in data]
    return "班级成绩汇总.csv", _to_csv_bytes(headers, rows)


def export_warnings(user: Dict[str, Any]) -> tuple[str, bytes]:
    data = get_warnings(user)
    headers = ["学号", "姓名", "班级", "不及格门数", "不及格学分", "加权平均绩点"]
    rows = [[r["student_id"], r["student_name"], r["class_name"], r["failed_courses"],
             r["failed_credits"], r["weighted_gpa"]] for r in data]
    return "学业预警名单.csv", _to_csv_bytes(headers, rows)