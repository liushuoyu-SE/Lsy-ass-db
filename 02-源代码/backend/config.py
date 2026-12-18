"""应用配置模块。

所有可变配置均支持通过环境变量覆盖，便于在本地开发、测试和部署环境之间切换。
敏感信息（数据库口令、Token 密钥）仅用于课程设计演示，生产环境请务必修改。
"""
from __future__ import annotations

import os


class Settings:
    """全局配置对象（从环境变量读取，未设置时使用适合课程演示的默认值）。"""

    def __init__(self) -> None:
        self.app_name: str = "学生学业与选课管理系统"
        self.app_version: str = "1.0.0"

        # ---------------- 数据库连接配置 ----------------
        self.db_host: str = os.getenv("DB_HOST", "127.0.0.1")
        self.db_port: int = int(os.getenv("DB_PORT", "3306"))
        self.db_user: str = os.getenv("DB_USER", "app_service")
        self.db_password: str = os.getenv("DB_PASSWORD", "AppService@2026")
        self.db_name: str = os.getenv("DB_NAME", "student_course_db")

        # ---------------- 认证与安全配置 ----------------
        # 口令哈希规则：SHA-256(盐 + 明文口令)，与 scripts/init_demo_passwords.py 保持一致
        self.password_salt: str = os.getenv("PASSWORD_SALT", "course-design-2026::salt")
        self.token_secret: str = os.getenv("TOKEN_SECRET", "dev-secret-change-me-in-production-2026")
        self.token_expire_seconds: int = int(os.getenv("TOKEN_EXPIRE_SECONDS", str(8 * 3600)))
        # 演示账号统一初始密码（管理员/教师/学生首次登录前由初始化脚本写入数据库）
        self.demo_password: str = os.getenv("DEMO_PASSWORD", "Demo@1234")

        # ---------------- 业务配置 ----------------
        # 默认展示的选课学期（与数据库 06_initial_data.sql 中的 2026春 演示数据对应）
        self.current_term: str = os.getenv("CURRENT_TERM", "2026春")


settings = Settings()