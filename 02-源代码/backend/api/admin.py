"""管理员接口：基础信息（班级/学生/教师/课程/先修关系/教学班）维护与多条件查询。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ..dependencies import admin_required
from ..schemas import (
    ClassCreate, ClassUpdate, CourseCreate, CourseUpdate, OfferingCreate, OfferingUpdate,
    PrerequisiteCreate, StudentCreate, StudentUpdate, TeacherCreate, TeacherUpdate,
)
from ..services import base_data_service, report_service
from .common import ok

router = APIRouter(prefix="/admin", tags=["管理员"], dependencies=[Depends(admin_required)])


@router.get("/overview", summary="管理首页统计")
def overview():
    return ok(report_service.get_overview())


# ------------------------------ 班级 ------------------------------
@router.get("/classes", summary="多条件查询班级")
def list_classes(keyword: str | None = None, major: str | None = None, grade: int | None = None):
    return ok(base_data_service.list_classes(keyword, major, grade))


@router.post("/classes", summary="新增班级")
def create_class(payload: ClassCreate):
    return ok(base_data_service.create_class(payload), "班级创建成功")


@router.put("/classes/{class_id}", summary="修改班级")
def update_class(class_id: int, payload: ClassUpdate):
    return ok(base_data_service.update_class(class_id, payload), "班级修改成功")


@router.delete("/classes/{class_id}", summary="删除班级")
def delete_class(class_id: int):
    data = base_data_service.delete_class(class_id)
    return ok(None, data["message"])


# ------------------------------ 学生 ------------------------------
@router.get("/students", summary="多条件查询学生")
def list_students(keyword: str | None = None, class_id: int | None = None,
                  s_status: str | None = None):
    return ok(base_data_service.list_students(keyword, class_id, s_status))


@router.post("/students", summary="新增学生")
def create_student(payload: StudentCreate):
    return ok(base_data_service.create_student(payload), "学生创建成功")


@router.put("/students/{student_id}", summary="修改学生")
def update_student(student_id: str, payload: StudentUpdate):
    return ok(base_data_service.update_student(student_id, payload), "学生修改成功")


@router.delete("/students/{student_id}", summary="删除学生")
def delete_student(student_id: str):
    data = base_data_service.delete_student(student_id)
    return ok(None, data["message"])


@router.post("/students/{student_id}/reset-password", summary="重置学生密码为演示初始密码")
def reset_student_password(student_id: str):
    data = base_data_service.reset_student_password(student_id)
    return ok(None, data["message"])


# ------------------------------ 教师 ------------------------------
@router.get("/teachers", summary="多条件查询教师")
def list_teachers(keyword: str | None = None, title: str | None = None, dept: str | None = None):
    return ok(base_data_service.list_teachers(keyword, title, dept))


@router.post("/teachers", summary="新增教师")
def create_teacher(payload: TeacherCreate):
    return ok(base_data_service.create_teacher(payload), "教师创建成功")


@router.put("/teachers/{teacher_id}", summary="修改教师")
def update_teacher(teacher_id: str, payload: TeacherUpdate):
    return ok(base_data_service.update_teacher(teacher_id, payload), "教师修改成功")


@router.delete("/teachers/{teacher_id}", summary="删除教师")
def delete_teacher(teacher_id: str):
    data = base_data_service.delete_teacher(teacher_id)
    return ok(None, data["message"])


@router.post("/teachers/{teacher_id}/reset-password", summary="重置教师密码为演示初始密码")
def reset_teacher_password(teacher_id: str):
    data = base_data_service.reset_teacher_password(teacher_id)
    return ok(None, data["message"])


# ------------------------------ 课程 ------------------------------
@router.get("/courses", summary="多条件查询课程")
def list_courses(keyword: str | None = None, course_type: str | None = None):
    return ok(base_data_service.list_courses(keyword, course_type))


@router.post("/courses", summary="新增课程")
def create_course(payload: CourseCreate):
    return ok(base_data_service.create_course(payload), "课程创建成功")


@router.put("/courses/{course_id}", summary="修改课程")
def update_course(course_id: str, payload: CourseUpdate):
    return ok(base_data_service.update_course(course_id, payload), "课程修改成功")


@router.delete("/courses/{course_id}", summary="删除课程")
def delete_course(course_id: str):
    data = base_data_service.delete_course(course_id)
    return ok(None, data["message"])


# ------------------------------ 先修关系 ------------------------------
@router.get("/prerequisites", summary="查询先修关系")
def list_prerequisites(course_id: str | None = None):
    return ok(base_data_service.list_prerequisites(course_id))


@router.post("/prerequisites", summary="新增先修关系")
def add_prerequisite(payload: PrerequisiteCreate):
    data = base_data_service.add_prerequisite(payload)
    return ok(None, data["message"])


@router.delete("/prerequisites", summary="删除先修关系")
def delete_prerequisite(course_id: str = Query(...), prereq_course_id: str = Query(...)):
    data = base_data_service.delete_prerequisite(course_id, prereq_course_id)
    return ok(None, data["message"])


# ------------------------------ 教学班 ------------------------------
@router.get("/offerings", summary="多条件查询教学班")
def list_offerings(term: str | None = None, course_id: str | None = None,
                   teacher_id: str | None = None, keyword: str | None = None):
    return ok(base_data_service.list_offerings(term, course_id, teacher_id, keyword))


@router.post("/offerings", summary="新增教学班")
def create_offering(payload: OfferingCreate):
    return ok(base_data_service.create_offering(payload), "教学班创建成功")


@router.put("/offerings/{offering_id}", summary="修改教学班")
def update_offering(offering_id: int, payload: OfferingUpdate):
    return ok(base_data_service.update_offering(offering_id, payload), "教学班修改成功")


@router.delete("/offerings/{offering_id}", summary="删除教学班")
def delete_offering(offering_id: int):
    data = base_data_service.delete_offering(offering_id)
    return ok(None, data["message"])