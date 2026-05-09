from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.util import get_remote_address

from ..auth import (
    create_access_token,
    get_current_user_id_from_token,
    hash_password,
    verify_password,
)
from ..database import execute, fetch_one
from ..errors import bad_request, conflict, unauthorized

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
limiter = Limiter(key_func=get_remote_address)

_PHONE_RE = re.compile(r"^1[3-9]\d{9}$")


class RegisterRequest(BaseModel):
    phone: str = Field(description="11位手机号")
    password: str = Field(min_length=6, max_length=128, description="密码，至少6位")
    nickname: str | None = Field(default=None, max_length=100, description="昵称")


class LoginRequest(BaseModel):
    phone: str = Field(description="手机号")
    password: str = Field(description="密码")


class AuthResponse(BaseModel):
    userId: int
    phone: str
    nickname: str
    token: str


class MeResponse(BaseModel):
    userId: int
    phone: str
    nickname: str
    statusCode: str


@router.post("/register", response_model=AuthResponse, status_code=201)
@limiter.limit("10/minute")
def register(request: Request, body: RegisterRequest):
    if not _PHONE_RE.match(body.phone):
        raise bad_request("手机号格式不正确")

    existing = fetch_one("SELECT id FROM users WHERE phone = %s", (body.phone,))
    if existing is not None:
        raise conflict("该手机号已注册")

    nickname = body.nickname or f"用户{body.phone[-4:]}"
    pw_hash = hash_password(body.password)

    area = fetch_one("SELECT id FROM areas WHERE status_code = 'active' LIMIT 1")
    area_id = area["id"] if area else 1

    user_id = execute(
        """INSERT INTO users (phone, password_hash, nickname, email, gender_code, register_area_id, status_code)
           VALUES (%s, %s, %s, %s, 'unknown', %s, 'normal')""",
        (body.phone, pw_hash, nickname, body.phone, area_id),
    )

    execute(
        """INSERT INTO member_accounts (user_id, member_level_code, points_balance, total_points, growth_value)
           VALUES (%s, 'regular', 0, 0, 0)""",
        (user_id,),
    )

    token = create_access_token(user_id)
    return AuthResponse(userId=user_id, phone=body.phone, nickname=nickname, token=token)


@router.post("/login", response_model=AuthResponse)
@limiter.limit("10/minute")
def login(request: Request, body: LoginRequest):
    user = fetch_one(
        "SELECT id, phone, nickname, password_hash, status_code FROM users WHERE phone = %s",
        (body.phone,),
    )
    if user is None:
        raise unauthorized("手机号或密码错误")
    if user["status_code"] == "inactive":
        raise unauthorized("当前用户状态不可用")
    if not user["password_hash"] or not verify_password(body.password, user["password_hash"]):
        raise unauthorized("手机号或密码错误")

    token = create_access_token(user["id"])
    return AuthResponse(
        userId=user["id"],
        phone=user["phone"],
        nickname=user["nickname"],
        token=token,
    )


@router.get("/me", response_model=MeResponse)
def me(user_id: int = Depends(get_current_user_id_from_token)):
    user = fetch_one(
        "SELECT id, phone, nickname, status_code FROM users WHERE id = %s",
        (user_id,),
    )
    if user is None:
        raise unauthorized("用户不存在")
    return MeResponse(
        userId=user["id"],
        phone=user["phone"],
        nickname=user["nickname"],
        statusCode=user["status_code"],
    )
