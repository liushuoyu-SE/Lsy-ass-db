"""教师/管理员共用报表接口：班级成绩汇总、排名、学业预警及 CSV 导出。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ..dependencies import get_current_user, staff_required
from ..services import report_service
from .common import csv_response, ok

router = APIRouter(prefix="/reports", tags=["报表"])


@router.get("/transcripts", summary="查询成绩单（学生仅本人，教师/管理员可按学号）")
def transcripts(student_id: str | None = None, term: str | None = None,
                user=Depends(get_current_user)):
    return ok(report_service.get_transcripts(user, student_id, term))


@router.get("/class-summary", summary="班级成绩汇总（按学期/班级/课程筛选）")
def class_summary(term: str | None = None, class_id: int | None = None,
                  course_id: str | None = None, keyword: str | None = None,
                  user=Depends(staff_required)):
    return ok(report_service.get_class_summary(user, term, class_id, course_id, keyword))


@router.get("/class-summary/export", summary="导出班级成绩汇总 CSV")
def export_class_summary(term: str | None = None, class_id: int | None = None,
                         course_id: str | None = None, keyword: str | None = None,
                         user=Depends(staff_required)):
    filename, content = report_service.export_class_summary(user, term, class_id, course_id, keyword)
    return csv_response(filename, content)


@router.get("/ranking", summary="课程班内排名（按教学班/学期/课程筛选）")
def ranking(offering_id: int | None = None, term: str | None = None, course_id: str | None = None,
            course_name: str | None = None, student_id: str | None = None,
            user=Depends(staff_required)):
    return ok(report_service.get_ranking(user, offering_id, term, course_id, course_name, student_id))


@router.get("/warnings", summary="学业预警名单")
def warnings(user=Depends(staff_required)):
    return ok(report_service.get_warnings(user))


@router.get("/warnings/export", summary="导出学业预警名单 CSV")
def export_warnings(user=Depends(staff_required)):
    filename, content = report_service.export_warnings(user)
    return csv_response(filename, content)