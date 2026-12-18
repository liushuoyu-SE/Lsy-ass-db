"""基础数据维护服务：班级、学生、教师、课程、先修关系、教学班。

业务规则说明：
- 输入合法性由 Pydantic 校验（格式、长度、范围），数据库约束再兜底；
- 删除操作受外键 RESTRICT 保护：有学生的班级、有选课记录的学生/教学班、被引用课程
  不允许直接删除，数据库错误会被统一翻译为友好提示；
- 先修关系在服务层额外做“自环/环路”校验，避免形成 A→B→A 的死循环；
- 教学班容量由数据库 CHECK 约束和触发器 E402 兜底，已选人数 enrolled_count 只读。
"""
from __future__ import annotations

from typing import Any, Dict, List

from .. import db
from ..config import settings
from ..errors import AppError
from ..repositories import class_repo, course_repo, offering_repo, student_repo, teacher_repo
from ..schemas import (
    ClassCreate, ClassUpdate, CourseCreate, CourseUpdate, OfferingCreate, OfferingUpdate,
    PrerequisiteCreate, StudentCreate, StudentUpdate, TeacherCreate, TeacherUpdate,
)
from ..security import hash_password


# ============================ 班级 ============================
def list_classes(keyword: str | None = None, major: str | None = None, grade: int | None = None) -> List[Dict[str, Any]]:
    with db.transaction() as conn:
        return class_repo.list_classes(conn, keyword, major, grade)


def create_class(payload: ClassCreate) -> Dict[str, Any]:
    data = payload.model_dump()
    with db.transaction() as conn:
        existing = class_repo.find_class_by_name(conn, data["class_name"])
        if existing:
            raise AppError("E_CLASS_DUPLICATE", "班级名称已存在，请勿重复创建")
        class_id = class_repo.create_class(conn, data)
        return class_repo.get_class(conn, class_id)


def update_class(class_id: int, payload: ClassUpdate) -> Dict[str, Any]:
    data = payload.model_dump()
    with db.transaction() as conn:
        current = class_repo.get_class(conn, class_id)
        if not current:
            raise AppError("E_NOT_FOUND", "班级不存在或已被删除", 404)
        same_name = class_repo.find_class_by_name(conn, data["class_name"])
        if same_name and int(same_name["class_id"]) != class_id:
            raise AppError("E_CLASS_DUPLICATE", "班级名称已被其他班级使用")
        class_repo.update_class(conn, class_id, data)
        return class_repo.get_class(conn, class_id)


def delete_class(class_id: int) -> Dict[str, Any]:
    with db.transaction() as conn:
        if not class_repo.get_class(conn, class_id):
            raise AppError("E_NOT_FOUND", "班级不存在或已被删除", 404)
        # 若班级下仍有学生，外键 RESTRICT 会抛出 1451 → 翻译为“存在关联数据，无法删除”
        class_repo.delete_class(conn, class_id)
    return {"message": "班级已删除"}


# ============================ 学生 ============================
def list_students(keyword: str | None = None, class_id: int | None = None,
                  s_status: str | None = None) -> List[Dict[str, Any]]:
    with db.transaction() as conn:
        return student_repo.list_students(conn, keyword, class_id, s_status)


def create_student(payload: StudentCreate) -> Dict[str, Any]:
    data = payload.model_dump()
    raw_password = data.pop("password", None) or settings.demo_password
    with db.transaction() as conn:
        if student_repo.get_student(conn, data["student_id"]):
            raise AppError("E_STUDENT_DUPLICATE", "该学号已存在，请勿重复创建")
        student_repo.create_student(conn, data, hash_password(raw_password))
        return student_repo.get_student(conn, data["student_id"])


def update_student(student_id: str, payload: StudentUpdate) -> Dict[str, Any]:
    data = payload.model_dump()
    with db.transaction() as conn:
        if not student_repo.get_student(conn, student_id):
            raise AppError("E_NOT_FOUND", "学生不存在或已被删除", 404)
        student_repo.update_student(conn, student_id, data)
        return student_repo.get_student(conn, student_id)


def delete_student(student_id: str) -> Dict[str, Any]:
    with db.transaction() as conn:
        if not student_repo.get_student(conn, student_id):
            raise AppError("E_NOT_FOUND", "学生不存在或已被删除", 404)
        # 有选课记录时被 fk_enroll_student RESTRICT 拦截（1451），避免历史成绩丢失
        student_repo.delete_student(conn, student_id)
    return {"message": "学生已删除"}


def reset_student_password(student_id: str) -> Dict[str, Any]:
    with db.transaction() as conn:
        if not student_repo.get_student(conn, student_id):
            raise AppError("E_NOT_FOUND", "学生不存在或已被删除", 404)
        student_repo.update_student_password(conn, student_id, hash_password(settings.demo_password))
    return {"message": f"密码已重置为演示初始密码 {settings.demo_password}"}


# ============================ 教师 ============================
def list_teachers(keyword: str | None = None, title: str | None = None,
                  dept: str | None = None) -> List[Dict[str, Any]]:
    with db.transaction() as conn:
        return teacher_repo.list_teachers(conn, keyword, title, dept)


def create_teacher(payload: TeacherCreate) -> Dict[str, Any]:
    data = payload.model_dump()
    raw_password = data.pop("password", None) or settings.demo_password
    with db.transaction() as conn:
        if teacher_repo.get_teacher(conn, data["teacher_id"]):
            raise AppError("E_TEACHER_DUPLICATE", "该教师工号已存在，请勿重复创建")
        teacher_repo.create_teacher(conn, data, hash_password(raw_password))
        return teacher_repo.get_teacher(conn, data["teacher_id"])


def update_teacher(teacher_id: str, payload: TeacherUpdate) -> Dict[str, Any]:
    data = payload.model_dump()
    with db.transaction() as conn:
        if not teacher_repo.get_teacher(conn, teacher_id):
            raise AppError("E_NOT_FOUND", "教师不存在或已被删除", 404)
        teacher_repo.update_teacher(conn, teacher_id, data)
        return teacher_repo.get_teacher(conn, teacher_id)


def delete_teacher(teacher_id: str) -> Dict[str, Any]:
    with db.transaction() as conn:
        if not teacher_repo.get_teacher(conn, teacher_id):
            raise AppError("E_NOT_FOUND", "教师不存在或已被删除", 404)
        # 教师已开课时被 fk_offering_teacher RESTRICT 拦截（1451）
        teacher_repo.delete_teacher(conn, teacher_id)
    return {"message": "教师已删除"}


def reset_teacher_password(teacher_id: str) -> Dict[str, Any]:
    with db.transaction() as conn:
        if not teacher_repo.get_teacher(conn, teacher_id):
            raise AppError("E_NOT_FOUND", "教师不存在或已被删除", 404)
        teacher_repo.update_teacher_password(conn, teacher_id, hash_password(settings.demo_password))
    return {"message": f"密码已重置为演示初始密码 {settings.demo_password}"}


# ============================ 课程 ============================
def list_courses(keyword: str | None = None, course_type: str | None = None) -> List[Dict[str, Any]]:
    with db.transaction() as conn:
        return course_repo.list_courses(conn, keyword, course_type)


def create_course(payload: CourseCreate) -> Dict[str, Any]:
    data = payload.model_dump()
    with db.transaction() as conn:
        if course_repo.get_course(conn, data["course_id"]):
            raise AppError("E_COURSE_DUPLICATE", "课程编号已存在，请勿重复创建")
        course_repo.create_course(conn, data)
        return course_repo.get_course(conn, data["course_id"])


def update_course(course_id: str, payload: CourseUpdate) -> Dict[str, Any]:
    data = payload.model_dump()
    with db.transaction() as conn:
        if not course_repo.get_course(conn, course_id):
            raise AppError("E_NOT_FOUND", "课程不存在或已被删除", 404)
        course_repo.update_course(conn, course_id, data)
        return course_repo.get_course(conn, course_id)


def delete_course(course_id: str) -> Dict[str, Any]:
    with db.transaction() as conn:
        if not course_repo.get_course(conn, course_id):
            raise AppError("E_NOT_FOUND", "课程不存在或已被删除", 404)
        # 课程被教学班或先修关系引用时由外键 RESTRICT 拦截
        course_repo.delete_course(conn, course_id)
    return {"message": "课程已删除"}


# ======================== 课程先修关系 ========================
def list_prerequisites(course_id: str | None = None) -> List[Dict[str, Any]]:
    with db.transaction() as conn:
        return course_repo.list_prerequisites(conn, course_id)


def _would_create_cycle(edges: List[Dict[str, Any]], course_id: str, prereq_course_id: str) -> bool:
    """判断新增“课程 course 的先修课是 prereq”是否会形成先修环路。

    图的方向为：课程 -> 其先修课。新增边 course -> prereq 后若存在环，
    说明从 prereq 出发沿“先修课”方向可以走回 course。
    """
    graph: Dict[str, List[str]] = {}
    for edge in edges:
        graph.setdefault(edge["course_id"], []).append(edge["prereq_course_id"])
    stack = [prereq_course_id]
    visited = set()
    while stack:
        node = stack.pop()
        if node == course_id:
            return True
        if node in visited:
            continue
        visited.add(node)
        stack.extend(graph.get(node, []))
    return False


def add_prerequisite(payload: PrerequisiteCreate) -> Dict[str, Any]:
    course_id = payload.course_id.strip()
    prereq_id = payload.prereq_course_id.strip()
    if course_id == prereq_id:
        raise AppError("E_PREREQ_SELF", "一门课程不能以自己作为先修课")
    with db.transaction() as conn:
        course = course_repo.get_course(conn, course_id)
        prereq = course_repo.get_course(conn, prereq_id)
        if not course:
            raise AppError("E_NOT_FOUND", f"课程 {course_id} 不存在", 404)
        if not prereq:
            raise AppError("E_NOT_FOUND", f"先修课程 {prereq_id} 不存在", 404)
        edges = course_repo.list_prerequisites(conn)
        if any(e["course_id"] == course_id and e["prereq_course_id"] == prereq_id for e in edges):
            raise AppError("E_PREREQ_DUPLICATE", "该先修关系已存在")
        if _would_create_cycle(edges, course_id, prereq_id):
            raise AppError("E_PREREQ_CYCLE", "新增后会出现先修课程循环依赖，已拒绝")
        course_repo.add_prerequisite(conn, course_id, prereq_id)
    return {"message": "先修关系已添加"}


def delete_prerequisite(course_id: str, prereq_course_id: str) -> Dict[str, Any]:
    with db.transaction() as conn:
        affected = course_repo.delete_prerequisite(conn, course_id, prereq_course_id)
        if affected == 0:
            raise AppError("E_NOT_FOUND", "先修关系不存在", 404)
    return {"message": "先修关系已删除"}


# ============================ 教学班 ============================
def list_offerings(term: str | None = None, course_id: str | None = None,
                   teacher_id: str | None = None, keyword: str | None = None) -> List[Dict[str, Any]]:
    with db.transaction() as conn:
        return offering_repo.list_offerings(conn, term, course_id, teacher_id, keyword)


def create_offering(payload: OfferingCreate) -> Dict[str, Any]:
    data = payload.model_dump()
    with db.transaction() as conn:
        if not course_repo.get_course(conn, data["course_id"]):
            raise AppError("E_NOT_FOUND", f"课程 {data['course_id']} 不存在", 404)
        if not teacher_repo.get_teacher(conn, data["teacher_id"]):
            raise AppError("E_NOT_FOUND", f"教师 {data['teacher_id']} 不存在", 404)
        offering_id = offering_repo.create_offering(conn, data)
        return offering_repo.get_offering(conn, offering_id)


def update_offering(offering_id: int, payload: OfferingUpdate) -> Dict[str, Any]:
    data = payload.model_dump()
    with db.transaction() as conn:
        current = offering_repo.get_offering(conn, offering_id)
        if not current:
            raise AppError("E_NOT_FOUND", "教学班不存在或已被删除", 404)
        if not course_repo.get_course(conn, data["course_id"]):
            raise AppError("E_NOT_FOUND", f"课程 {data['course_id']} 不存在", 404)
        if not teacher_repo.get_teacher(conn, data["teacher_id"]):
            raise AppError("E_NOT_FOUND", f"教师 {data['teacher_id']} 不存在", 404)
        # 若容量低于已选人数，触发器 tr_offering_quota_check 会 SIGNAL E402
        offering_repo.update_offering(conn, offering_id, data)
        return offering_repo.get_offering(conn, offering_id)


def delete_offering(offering_id: int) -> Dict[str, Any]:
    with db.transaction() as conn:
        if not offering_repo.get_offering(conn, offering_id):
            raise AppError("E_NOT_FOUND", "教学班不存在或已被删除", 404)
        # 已有选课记录时被 fk_enroll_offering RESTRICT 拦截（1451）
        offering_repo.delete_offering(conn, offering_id)
    return {"message": "教学班已删除"}