"""选课服务：选课、退选（调用存储过程）与我的选课/可选教学班查询。"""
from __future__ import annotations

from typing import Any, Dict, List

from .. import db
from ..errors import AppError
from ..repositories import enrollment_repo, report_repo
from ..schemas import EnrollIn


def list_available_offerings(term: str | None = None, keyword: str | None = None) -> List[Dict[str, Any]]:
    """查询 v_offering_quota 视图：包含容量、已选、剩余名额与是否可选。"""
    with db.transaction() as conn:
        return report_repo.quota(conn, term, keyword)


def list_my_enrollments(user: Dict[str, Any], term: str | None = None) -> List[Dict[str, Any]]:
    with db.transaction() as conn:
        return enrollment_repo.list_student_enrollments(conn, user["id"], term)


def enroll(user: Dict[str, Any], payload: EnrollIn) -> Dict[str, Any]:
    """学生选课：直接调用 sp_enroll，由数据库保证并发安全与全部业务规则。

    可能返回的错误码（来自存储过程 SIGNAL）：
    E101 学生不存在；E102 非在读学生；E103 教学班不存在；E104 同 sem 重复选课；
    E105 未通过先修课；E106 超过 25 学分上限；E107 教学班容量已满。
    """
    if user.get("role") != "student":
        raise AppError("E403", "只有学生账号可以选课", 403)
    with db.transaction() as conn:
        enrollment_repo.call_sp_enroll(conn, user["id"], payload.offering_id)
    return {"message": "选课成功"}


def drop_course(user: Dict[str, Any], payload: EnrollIn) -> Dict[str, Any]:
    """学生退选：调用 sp_drop_course，已录成绩的课程不允许退选（E202）。"""
    if user.get("role") != "student":
        raise AppError("E403", "只有学生账号可以退选", 403)
    with db.transaction() as conn:
        enrollment_repo.call_sp_drop_course(conn, user["id"], payload.offering_id)
    return {"message": "退选成功，名额已释放"}