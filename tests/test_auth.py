from __future__ import annotations

import time

import jwt
import pytest

from app.auth import (
    JWT_SECRET_KEY,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


class TestPasswordHashing:
    def test_hash_verify_round_trip(self):
        h = hash_password("test123")
        assert verify_password("test123", h)
        assert not verify_password("wrong", h)

    def test_different_hashes_for_same_password(self):
        h1 = hash_password("test123")
        h2 = hash_password("test123")
        assert h1 != h2  # bcrypt uses random salt

    def test_empty_password(self):
        h = hash_password("")
        assert verify_password("", h)


class TestJWTToken:
    def test_create_decode_round_trip(self):
        token = create_access_token(42)
        assert decode_access_token(token) == 42

    def test_decode_expired_token(self):
        payload = {"sub": "1", "exp": int(time.time()) - 3600}
        token = jwt.encode(payload, JWT_SECRET_KEY, algorithm="HS256")
        with pytest.raises(Exception):
            decode_access_token(token)

    def test_decode_tampered_token(self):
        token = create_access_token(1) + "x"
        with pytest.raises(Exception):
            decode_access_token(token)

    def test_decode_missing_sub(self):
        payload = {"exp": int(time.time()) + 3600}
        token = jwt.encode(payload, JWT_SECRET_KEY, algorithm="HS256")
        with pytest.raises(Exception):
            decode_access_token(token)

    def test_token_contains_user_id(self):
        token = create_access_token(999)
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
        assert payload["sub"] == "999"


class TestAuthRouter:
    def test_register_success(self, client, now_stamp):
        phone = f"138{now_stamp[-8:]}"
        resp = client.post("/api/v1/auth/register", json={"phone": phone, "password": "test123456"})
        assert resp.status_code == 201
        data = resp.json()
        assert "token" in data
        assert data["phone"] == phone
        assert data["userId"] > 0

    def test_register_duplicate_phone(self, client, now_stamp):
        phone = f"137{now_stamp[-8:]}"
        client.post("/api/v1/auth/register", json={"phone": phone, "password": "test123456"})
        resp = client.post("/api/v1/auth/register", json={"phone": phone, "password": "test123456"})
        assert resp.status_code == 409

    def test_register_invalid_phone(self, client):
        resp = client.post("/api/v1/auth/register", json={"phone": "1234", "password": "test123456"})
        assert resp.status_code == 400

    def test_register_short_password(self, client, now_stamp):
        resp = client.post("/api/v1/auth/register", json={"phone": f"136{now_stamp[-8:]}", "password": "123"})
        assert resp.status_code == 422

    def test_login_success(self, client, now_stamp):
        phone = f"135{now_stamp[-8:]}"
        client.post("/api/v1/auth/register", json={"phone": phone, "password": "test123456"})
        resp = client.post("/api/v1/auth/login", json={"phone": phone, "password": "test123456"})
        assert resp.status_code == 200
        assert "token" in resp.json()

    def test_login_wrong_password(self, client, now_stamp):
        phone = f"134{now_stamp[-8:]}"
        client.post("/api/v1/auth/register", json={"phone": phone, "password": "test123456"})
        resp = client.post("/api/v1/auth/login", json={"phone": phone, "password": "wrong"})
        assert resp.status_code == 401

    def test_login_nonexistent_phone(self, client):
        resp = client.post("/api/v1/auth/login", json={"phone": "13999999999", "password": "test123456"})
        assert resp.status_code == 401

    def test_me_with_valid_token(self, client, now_stamp):
        phone = f"133{now_stamp[-8:]}"
        reg = client.post("/api/v1/auth/register", json={"phone": phone, "password": "test123456"})
        token = reg.json()["token"]
        resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        assert resp.json()["phone"] == phone

    def test_me_without_token(self, client):
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code == 401

    def test_me_with_invalid_token(self, client):
        resp = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid"})
        assert resp.status_code == 401
