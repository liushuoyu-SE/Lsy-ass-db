"""统一业务异常与数据库错误翻译。

设计目的：
1. 业务层抛出 AppError，由 FastAPI 全局异常处理器转换为统一 JSON 响应；
2. 数据库层（存储过程 SIGNAL、约束、唯一键、外键）的错误统一翻译为带错误码的
   AppError，避免把底层 SQL 报错直接暴露给前端。
"""
from __future__ import annotations

import re
from typing import Optional

import pymysql


class AppError(Exception):
    """应用级可预期异常。code 用于前端/测试识别，message 面向用户可读。"""

    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def translate_db_error(exc: Exception) -> AppError:
    """把 PyMySQL 异常转换为 AppError。

    重点处理：
    - 1644：存储过程 SIGNAL SQLSTATE '45000'，消息形如 "[E107] 教学班容量已满"
    - 1062：唯一键重复
    - 1451/1452：被引用/引用不存在（外键约束）
    - 3819：CHECK 约束不满足
    - 1406/1264/1048：字段长度/范围/非空约束
    """
    if isinstance(exc, AppError):
        return exc

    args = getattr(exc, "args", ())
    errno: Optional[int] = args[0] if args and isinstance(args[0], int) else None
    raw_msg: str = str(args[1]) if len(args) > 1 else str(exc)

    # 1) 存储过程自定义 SIGNAL：[E1xx]/[E2xx]/[E3xx]/[E4xx] 业务错误码
    if errno == 1644 or "1644" in raw_msg:
        match = re.search(r"\[(E\d{3})\]\s*(.*)", raw_msg)
        if match:
            code = match.group(1)
            message = match.group(2).strip() or "业务规则校验未通过"
            return AppError(code, message, 409)
        return AppError("E_DB_SIGNAL", raw_msg.strip() or "数据库业务规则校验未通过", 400)

    # 2) 常见完整性约束错误映射
    mapping = {
        1062: ("E_DB_DUPLICATE", "数据重复：相同主键或唯一约束的记录已存在"),
        1451: ("E_DB_REFERENCED", "存在关联数据，无法删除该记录（外键约束）"),
        1217: ("E_DB_REFERENCED", "存在关联数据，无法删除该记录（外键约束）"),
        1452: ("E_DB_FK_MISSING", "关联的数据不存在（如班级、教师、课程或学生不存在）"),
        1216: ("E_DB_FK_MISSING", "关联的数据不存在（如班级、教师、课程或学生不存在）"),
        3819: ("E_DB_CHECK", "数据不满足数据库 CHECK 约束"),
        1406: ("E_DB_TOO_LONG", "输入内容超出字段长度限制"),
        1264: ("E_DB_OUT_OF_RANGE", "数值超出数据库字段允许范围"),
        1048: ("E_DB_REQUIRED", "必填字段不能为空"),
        1292: ("E_DB_DATE", "日期格式不正确"),
        1366: ("E_DB_TYPE", "字段类型或字符集不正确"),
    }
    if errno in mapping:
        code, message = mapping[errno]
        return AppError(code, message, 409 if errno in (1451, 1217) else 400)

    return AppError("E_DB_ERROR", f"数据库操作失败：{raw_msg}", 500)


def is_mysql_error(exc: Exception) -> bool:
    """判断是否为 PyMySQL 抛出的数据库异常。"""
    return isinstance(exc, pymysql.MySQLError)