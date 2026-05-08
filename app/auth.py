from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Header

from .database import fetch_one
from .errors import unauthorized

JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-secret-change-me")
JWT_EXPIRE_HOURS = int(os.environ.get("JWT_EXPIRE_HOURS", "24"))


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_access_token(user_id: int) -> str:
    payload = {
        "sub": str(user_id),
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRE_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm="HS256")


def decode_access_token(token: str) -> int:
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
        return int(payload["sub"])
    except jwt.ExpiredSignatureError:
        raise unauthorized("登录已过期，请重新登录")
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise unauthorized("无效的认证凭据")


def get_current_user_id_from_token(
    authorization: str | None = Header(None, alias="Authorization"),
) -> int:
    if not authorization or not authorization.startswith("Bearer "):
        raise unauthorized("缺少认证凭据")
    token = authorization[7:]
    user_id = decode_access_token(token)
    user = fetch_one(
        "SELECT id, status_code FROM users WHERE id = %s",
        (user_id,),
    )
    if user is None:
        raise unauthorized("用户不存在")
    if user["status_code"] == "inactive":
        raise unauthorized("当前用户状态不可用")
    return user_id
