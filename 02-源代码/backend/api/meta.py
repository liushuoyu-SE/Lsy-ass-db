"""元数据接口：学期列表与枚举值（所有已登录用户可用）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ..dependencies import get_current_user
from ..services import report_service
from .common import ok

router = APIRouter(prefix="/meta", tags=["元数据"], dependencies=[Depends(get_current_user)])


@router.get("", summary="获取学期与枚举元数据")
def get_meta():
    return ok(report_service.get_meta())