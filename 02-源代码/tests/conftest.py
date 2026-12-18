"""pytest 公共夹具：构造 TestClient 与各类角色令牌。

运行前提：MySQL 已启动，数据库已按甲的 01~07 脚本初始化，且已执行
scripts/init_app_account.sql 与 scripts/init_demo_passwords.py。
测试面向真实 MySQL 数据库（不使用 Mock），测试结束会清理自己创建的临时数据。
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# 降低 httpx 每请求一条 INFO 日志的噪音
logging.getLogger("httpx").setLevel(logging.WARNING)

from backend.main import app  # noqa: E402

DEMO_PASSWORD = "Demo@1234"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def login(client: TestClient, account: str, password: str = DEMO_PASSWORD) -> str:
    resp = client.post("/api/auth/login", json={"account": account, "password": password})
    assert resp.status_code == 200, f"登录失败 {account}: {resp.text}"
    payload = resp.json()
    assert payload["code"] == 0, payload
    return payload["data"]["token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def admin_token(client):
    return login(client, "admin")


@pytest.fixture(scope="session")
def teacher1_token(client):
    """T0000001 郗老师：教学班 2,4,6,7。"""
    return login(client, "T0000001")


@pytest.fixture(scope="session")
def teacher2_token(client):
    """T0000002 李老师：教学班 1,10。"""
    return login(client, "T0000002")


@pytest.fixture(scope="session")
def student_sun_token(client):
    """20241104005 孙磊（在读，已通过 CS1001 61 / CS1002 65）。"""
    return login(client, "20241104005")


@pytest.fixture(scope="session")
def student_lina_token(client):
    """20241104002 李娜（2026春已选 CS1002 教学班 5）。"""
    return login(client, "20241104002")


@pytest.fixture(scope="session")
def student_wangwu_token(client):
    """20241104003 王五（学业预警样例：4 门不及格 14 学分）。"""
    return login(client, "20241104003")


@pytest.fixture(scope="session")
def student_chenchen_token(client):
    """20241104501 陈晨（2025秋已通过 CS1001 75，可用来演示 CS1002 容量已满 E107）。"""
    return login(client, "20241104501")