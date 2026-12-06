"""
Lightweight HMAC-SHA256 stateless token auth + FastAPI dependency helpers.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any

from fastapi import Depends, HTTPException, Header

from .db import get_connection

SECRET_KEY = os.environ.get("ORBIT_HUB_SECRET", "orbit-cv-uav-local-hub-secret-2026").encode("utf-8")
TOKEN_TTL_SECONDS = 60 * 60 * 24 * 14  # 14 days for local dev convenience


def create_token(user_id: int, role: str) -> str:
    payload = {
        "uid": user_id,
        "role": role,
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(SECRET_KEY, b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def decode_token(token: str) -> dict[str, Any]:
    try:
        b64, sig = token.split(".", 1)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid authentication token")

    expected_sig = hmac.new(SECRET_KEY, b64.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        raise HTTPException(status_code=401, detail="Invalid token signature")

    padding = "=" * (-len(b64) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(b64 + padding).decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=401, detail="Malformed token payload")

    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=401, detail="Token expired")
    return payload


def sanitize_user(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "arabic_name": row["arabic_name"],
        "email": row["email"],
        "role": row["role"],
        "squad_id": row["squad_id"],
        "squad_name": row["squad_name"],
        "individual_role_title": row["individual_role_title"],
        "individual_role_ar": row["individual_role_ar"],
        "avatar_color": row["avatar_color"],
    }


def get_current_user(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_token(token)

    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (payload["uid"],)).fetchone()
    finally:
        conn.close()

    if not row:
        raise HTTPException(status_code=401, detail="User not found")
    return sanitize_user(row)
