"""认证服务：账号登录（管理员/教师/学生三角色自动识别）与当前用户信息。"""
from __future__ import annotations

from typing import Any, Dict

from .. import db
from ..errors import AppError
from ..repositories import user_repo
from ..schemas import LoginIn
from ..security import create_token, verify_password

ROLE_LABELS = {"admin": "教务管理员", "teacher": "教师", "student": "学生"}


def login(payload: LoginIn) -> Dict[str, Any]:
    """校验账号与口令，成功返回签名令牌和用户基础信息。

    账号规则：
    - 管理员：t_admin.account（如 admin）
    - 教师：t_teacher.teacher_id（如 T0000002）
    - 学生：t_student.student_id（如 20241104005）
    三类账号格式互不重叠，因此可按账号自动识别角色；口令统一做 SHA-256(盐+明文) 校验。
    """
    account = payload.account.strip()
    password = payload.password
    with db.transaction() as conn:
        admin = user_repo.find_admin(conn, account)
        if admin and verify_password(password, admin.get("password_hash")):
            user = {"role": "admin", "id": str(admin["admin_id"]), "account": admin["account"],
                    "name": admin["a_name"], "role_label": ROLE_LABELS["admin"]}
            return {"token": create_token({"role": "admin", "id": user["id"], "name": user["name"],
                                           "account": user["account"]}), "user": user}

        teacher = user_repo.find_teacher(conn, account)
        if teacher and verify_password(password, teacher.get("password_hash")):
            user = {"role": "teacher", "id": teacher["teacher_id"], "account": teacher["teacher_id"],
                    "name": teacher["t_name"], "title": teacher.get("title"), "dept": teacher.get("dept"),
                    "role_label": ROLE_LABELS["teacher"]}
            return {"token": create_token({"role": "teacher", "id": user["id"], "name": user["name"],
                                           "account": user["account"]}), "user": user}

        student = user_repo.find_student(conn, account)
        if student and verify_password(password, student.get("password_hash")):
            user = {"role": "student", "id": student["student_id"], "account": student["student_id"],
                    "name": student["s_name"], "class_id": student["class_id"],
                    "s_status": student["s_status"], "role_label": ROLE_LABELS["student"]}
            return {"token": create_token({"role": "student", "id": user["id"], "name": user["name"],
                                           "account": user["account"]}), "user": user}

    # 无论是账号不存在还是口令错误，统一返回模糊提示，避免账号枚举
    raise AppError("E401", "账号或密码错误（演示环境初始密码为 Demo@1234，请确认已执行口令初始化脚本）", 401)