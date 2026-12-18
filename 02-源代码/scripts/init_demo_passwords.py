"""初始化演示账号口令哈希（丙）。

背景：甲提供的 06_initial_data.sql 中 password_hash 是占位符 `DEMO_HASH_...`，
数据库不保存明文口令。本脚本使用与应用一致的规则 SHA-256(盐 + 明文口令)，
把所有管理员、教师、学生的 password_hash 更新为演示初始密码的哈希。

用法（在 01-源代码 目录下，确保 MySQL 已启动且数据库已按 02 脚本初始化）：
    python3 scripts/init_demo_passwords.py
可选环境变量：
    DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME、PASSWORD_SALT、DEMO_PASSWORD
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# 允许直接以 `python3 scripts/init_demo_passwords.py` 运行
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from backend import db  # noqa: E402
from backend.config import settings  # noqa: E402
from backend.repositories import user_repo  # noqa: E402
from backend.security import hash_password  # noqa: E402


def main() -> None:
    password_hash = hash_password(settings.demo_password)
    with db.transaction() as conn:
        accounts = user_repo.list_all_login_accounts(conn)
        for account in accounts:
            user_repo.update_password_hash(conn, account["table"], account["id"], password_hash)
    print(f"已初始化 {len(accounts)} 个演示账号，统一演示密码：{settings.demo_password}")
    print("账号说明：管理员 admin；教师 T0000001~T0000004；学生 20241104001~20241104502 等。")


if __name__ == "__main__":
    main()