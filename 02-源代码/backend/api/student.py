"""学生接口：选课/退选、我的选课、个人成绩单与导出、本人排名、本人预警状态。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ..dependencies import student_required
from ..schemas import EnrollIn
from ..services import enrollment_service, report_service
from .common import csv_response, ok

router = APIRouter(prefix="/student", tags=["学生"])


@router.get("/offerings", summary="本学期可选教学班（含容量/剩余名额）")
def list_offerings(term: str | None = None, keyword: str | None = None,
                   user=Depends(student_required)):
    return ok(enrollment_service.list_available_offerings(term, keyword))


@router.get("/enrollments", summary="我的选课记录")
def list_enrollments(term: str | None = None, user=Depends(student_required)):
    return ok(enrollment_service.list_my_enrollments(user, term))


@router.post("/enroll", summary="选课（调用 sp_enroll）")
def enroll(payload: EnrollIn, user=Depends(student_required)):
    data = enrollment_service.enroll(user, payload)
    return ok(None, data["message"])


@router.post("/drop", summary="退选（调用 sp_drop_course）")
def drop(payload: EnrollIn, user=Depends(student_required)):
    data = enrollment_service.drop_course(user, payload)
    return ok(None, data["message"])


@router.get("/transcript", summary="我的个人成绩单")
def transcript(term: str | None = None, user=Depends(student_required)):
    return ok(report_service.get_transcripts(user, term=term))


@router.get("/transcript/export", summary="导出个人成绩单 CSV")
def export_transcript(term: str | None = None, user=Depends(student_required)):
    filename, content = report_service.export_transcripts(user, term)
    return csv_response(filename, content)


@router.get("/ranking", summary="我的课程排名")
def ranking(term: str | None = None, user=Depends(student_required)):
    return ok(report_service.get_ranking(user, term=term, student_id=user["id"]))


@router.get("/warning", summary="我的学业预警状态")
def my_warning(user=Depends(student_required)):
    return ok(report_service.get_my_warning(user))