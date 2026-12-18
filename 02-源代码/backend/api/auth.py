"""认证接口：登录、获取当前登录用户。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ..dependencies import get_current_user
from ..schemas import LoginIn
from ..services import auth_service
from .common import ok

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/login", summary="账号登录（自动识别管理员/教师/学生）")
def login(payload: LoginIn):
    data = auth_service.login(payload)
    return ok(data, "登录成功")


@router.get("/me", summary="获取当前登录用户")
def me(user=Depends(get_current_user)):
    return ok(user)