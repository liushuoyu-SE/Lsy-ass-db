"""教师接口：本人教学班、学生名单、成绩录入。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ..dependencies import teacher_required
from ..schemas import GradeIn
from ..services import grade_service
from .common import ok

router = APIRouter(prefix="/teacher", tags=["教师"])


@router.get("/offerings", summary="我的教学班")
def list_offerings(term: str | None = None, user=Depends(teacher_required)):
    return ok(grade_service.list_my_offerings(user, term))


@router.get("/offerings/{offering_id}/roster", summary="教学班名单与成绩")
def roster(offering_id: int, user=Depends(teacher_required)):
    return ok(grade_service.get_roster(user, offering_id))


@router.post("/grades", summary="录入/修改成绩（调用 sp_input_grade）")
def input_grade(payload: GradeIn, user=Depends(teacher_required)):
    return ok(grade_service.input_grade(user, payload), "成绩保存成功")