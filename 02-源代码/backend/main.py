"""FastAPI 应用入口：注册路由、统一异常处理、静态前端资源与健康检查。

启动方式（在 01-源代码 目录下）：
    uvicorn backend.main:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import logging
from pathlib import Path

import pymysql
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import db
from .api import admin, auth, meta, reports, student, teacher
from .config import settings
from .errors import AppError

logger = logging.getLogger("student_course")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="课题四：学生学业与选课管理系统 —— 后端分层架构（API → Service → Repository → MySQL）",
)

# 允许跨域（便于用 Postman/前端开发服务器单独调试；同源部署时无影响）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ======================== 全局异常处理 ========================
@app.exception_handler(AppError)
async def app_error_handler(_request: Request, exc: AppError):
    """业务异常统一响应：保留业务错误码（如 E107、E202）与中文说明。"""
    return JSONResponse(
        status_code=exc.status,
        content={"code": exc.code, "message": exc.message, "data": None},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError):
    """Pydantic 参数校验失败：取第一条错误生成易读提示。"""
    errors = exc.errors()
    first = errors[0] if errors else {}
    location = ".".join(str(part) for part in first.get("loc", []) if part != "body")
    detail = first.get("msg", "参数不合法")
    message = f"参数校验失败：{location} {detail}".strip()
    return JSONResponse(status_code=422, content={"code": "E_PARAM", "message": message, "data": None})


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(_request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": f"E_HTTP_{exc.status_code}", "message": str(exc.detail), "data": None},
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(_request: Request, exc: Exception):
    logger.exception("未处理异常: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"code": "E_INTERNAL", "message": "服务器内部错误，请稍后重试或查看服务端日志", "data": None},
    )


# ======================== 路由注册 ========================
app.include_router(auth.router, prefix="/api")
app.include_router(meta.router, prefix="/api")
app.include_router(admin.router, prefix="/api")
app.include_router(student.router, prefix="/api")
app.include_router(teacher.router, prefix="/api")
app.include_router(reports.router, prefix="/api")


@app.get("/api/health", tags=["系统"], summary="健康检查（含数据库连通性）")
def health():
    """部署验证用：确认应用进程与 MySQL 连接均正常。"""
    try:
        with db.transaction() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT VERSION() AS version, DATABASE() AS db_name")
                row = cur.fetchone()
        return {"code": 0, "message": "ok", "data": {"status": "up", "database": row}}
    except pymysql.MySQLError as exc:  # 数据库不可用时返回 503 而不是 500
        logger.error("健康检查数据库连接失败: %s", exc)
        return JSONResponse(
            status_code=503,
            content={"code": "E_DB_UNAVAILABLE", "message": "数据库连接失败，请检查 MySQL 服务与配置", "data": None},
        )


# ======================== 前端静态资源 ========================
if (FRONTEND_DIR / "static").exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR / "static")), name="static")


@app.get("/", include_in_schema=False)
def index():
    """返回单页应用入口 HTML。"""
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        return JSONResponse(status_code=404, content={"code": "E_NO_FRONTEND", "message": "前端文件不存在"})
    return FileResponse(str(index_file), media_type="text/html; charset=utf-8")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return JSONResponse(status_code=204, content=None)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=False)