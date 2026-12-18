"""FastAPI 依赖注入：当前登录用户解析、角色权限校验。"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import Depends, Header

from .errors import AppError
from .security import verify_token


def get_current_user(authorization: str | None = Header(default=None)) -> Dict[str, Any]:
    """从 Authorization: Bearer <token> 中解析登录用户载荷。"""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError("E401", "请先登录", 401)
    token = authorization.split(" ", 1)[1].strip()
    return verify_token(token)


def require_roles(*roles: str):
    """生成角色校验依赖：只有角色在 roles 中才允许访问接口。"""

    def _dependency(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        if user.get("role") not in roles:
            raise AppError("E403", "当前账号无权执行该操作", 403)
        return user

    return _dependency


admin_required = require_roles("admin")
teacher_required = require_roles("teacher")
student_required = require_roles("student")
staff_required = require_roles("admin", "teacher")