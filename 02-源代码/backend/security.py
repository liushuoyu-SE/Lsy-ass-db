"""安全工具：口令哈希、HMAC 签名令牌。

口令：数据库中 t_admin/t_teacher/t_student 的 password_hash 字段存储
      SHA-256(盐 + 明文口令) 的十六进制摘要（64 位），数据库不保存明文。
      盐值从应用配置（环境变量 PASSWORD_SALT）读取，符合任务书“盐值存应用配置”的要求。
令牌：采用轻量 HMAC-SHA256 签名的 Bearer Token，无需额外 JWT 依赖，
      载荷包含 role、id、name、exp，服务端只验签不查库。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any, Dict

from .config import settings
from .errors import AppError


def hash_password(plain_password: str) -> str:
    """按项目约定计算口令哈希：SHA-256(盐 + 明文)。"""
    return hashlib.sha256((settings.password_salt + plain_password).encode("utf-8")).hexdigest()


def verify_password(plain_password: str, stored_hash: str | None) -> bool:
    """校验明文口令与数据库中哈希是否一致（常量时间比较防时序攻击）。"""
    if not stored_hash:
        return False
    expected = hash_password(plain_password)
    # 兼容历史占位符（如 DEMO_HASH_...）不会匹配任何真实口令
    return hmac.compare_digest(expected, stored_hash.strip().lower())


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def create_token(payload: Dict[str, Any]) -> str:
    """生成带过期时间的签名令牌：base64(payload).base64(signature)。"""
    body = dict(payload)
    body["exp"] = int(time.time()) + settings.token_expire_seconds
    raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    body_b64 = _b64encode(raw)
    signature = hmac.new(settings.token_secret.encode("utf-8"), body_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{body_b64}.{_b64encode(signature)}"


def verify_token(token: str) -> Dict[str, Any]:
    """校验令牌签名与过期时间，失败抛出 401 AppError。"""
    invalid = AppError("E401", "登录状态无效或已过期，请重新登录", 401)
    if not token or "." not in token:
        raise invalid
    body_b64, sig_b64 = token.rsplit(".", 1)
    expected_sig = hmac.new(
        settings.token_secret.encode("utf-8"), body_b64.encode("ascii"), hashlib.sha256
    ).digest()
    try:
        if not hmac.compare_digest(_b64encode(expected_sig), sig_b64):
            raise invalid
        payload = json.loads(_b64decode(body_b64).decode("utf-8"))
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise invalid from exc
    if int(payload.get("exp", 0)) < int(time.time()):
        raise AppError("E401", "登录已过期，请重新登录", 401)
    if not payload.get("role") or not payload.get("id"):
        raise invalid
    return payload