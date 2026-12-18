"""API 层公共响应辅助函数。"""
from __future__ import annotations

from typing import Any
from urllib.parse import quote

from fastapi import Response


def ok(data: Any = None, message: str = "操作成功") -> dict:
    """统一成功响应格式：{code: 0, message, data}。"""
    return {"code": 0, "message": message, "data": data}


def csv_response(filename: str, content: bytes) -> Response:
    """构造 CSV 文件下载响应（支持中文文件名）。"""
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )