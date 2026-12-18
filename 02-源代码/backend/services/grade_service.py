"""成绩管理服务（教师端）：查看本人教学班、学生名单、调用 sp_input_grade 录入成绩。"""
from __future__ import annotations

from typing import Any, Dict, List

from .. import db
from ..errors import AppError
from ..repositories import enrollment_repo, offering_repo
from ..schemas import GradeIn


def list_my_offerings(user: Dict[str, Any], term: str | None = None) -> List[Dict[str, Any]]:
    """列出当前教师任教的教学班。"""
    with db.transaction() as conn:
        return offering_repo.list_offerings(conn, term=term, teacher_id=user["id"])


def _get_owned_offering(conn, user: Dict[str, Any], offering_id: int) -> Dict[str, Any]:
    """校验教学班存在且属于当前登录教师，防止越权查看/修改他人教学班成绩。"""
    offering = offering_repo.get_offering(conn, offering_id)
    if not offering:
        raise AppError("E_NOT_FOUND", "教学班不存在或已被删除", 404)
    if user.get("role") == "teacher" and offering["teacher_id"] != user["id"]:
        raise AppError("E403", "只能查看或录入本人任教教学班的成绩", 403)
    return offering


def get_roster(user: Dict[str, Any], offering_id: int) -> Dict[str, Any]:
    """返回教学班信息 + 选课学生名单（含已录成绩/状态）。"""
    with db.transaction() as conn:
        offering = _get_owned_offering(conn, user, offering_id)
        roster = enrollment_repo.list_roster(conn, offering_id)
    return {"offering": offering, "roster": roster}


def input_grade(user: Dict[str, Any], payload: GradeIn) -> Dict[str, Any]:
    """录入/修改成绩：调用 sp_input_grade。

    数据库规则：
    - status 只能是 正常/缺考/缓考（否则 E303）；
    - 正常考试必须提供 0~100 的成绩（否则 E301）；缺考强制 0 分；缓考成绩置 NULL；
    - 选课记录必须存在（否则 E302）；重复录入相同成绩幂等成功；
    - 成绩以 DECIMAL(5,1) 存储。
    """
    if user.get("role") != "teacher":
        raise AppError("E403", "只有教师账号可以录入成绩", 403)
    with db.transaction() as conn:
        _get_owned_offering(conn, user, payload.offering_id)
        # 缺考/缓考无需传入成绩，统一传 None，由存储过程按状态处理
        grade_value = payload.grade if payload.status == "正常" else None
        db.call_procedure(
            conn, "sp_input_grade",
            (payload.offering_id, payload.student_id, grade_value, payload.status),
        )
        roster = enrollment_repo.list_roster(conn, payload.offering_id)
    updated = next((row for row in roster if row["student_id"] == payload.student_id), None)
    return {"message": "成绩保存成功", "record": updated}