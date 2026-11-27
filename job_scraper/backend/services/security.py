from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import requests

from backend.config import get_settings
from backend.database import DuplicateRecordError, get_database
from backend.models.user import UsageSnapshot, UserPublic

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized_exception() -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")


def ensure_usage_snapshot(user_document: dict) -> dict:
    usage = user_document.get("usage") or UsageSnapshot().model_dump(by_alias=True)
    today = date.today().isoformat()

    if usage.get("lastReset") != today:
        usage = {"dailyCount": 0, "lastReset": today}

    return usage


async def sync_usage_if_needed(user_document: dict) -> dict:
    db = get_database()
    usage = ensure_usage_snapshot(user_document)

    if usage != user_document.get("usage"):
        await db.users.update_one(
            {"_id": user_document["_id"]},
            {"$set": {"usage": usage, "updatedAt": datetime.utcnow()}},
        )
        user_document["usage"] = usage

    return usage


def _iso(value: Optional[datetime]) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc).isoformat()
    return str(value)


def build_public_user(user_document: dict) -> UserPublic:
    usage = ensure_usage_snapshot(user_document)
    resume = user_document.get("resume") or {}
    payload = {
        "id": str(user_document["_id"]),
        "name": user_document["name"],
        "email": user_document["email"],
        "isPaid": True,
        "planName": "All Access",
        "preferences": user_document.get("preferences"),
        "hasResume": bool(resume.get("text")),
        "usage": usage,
        "createdAt": _iso(user_document.get("createdAt")),
    }
    return UserPublic.model_validate(payload)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized_exception()

    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Auth is not configured. Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY.",
        )

    try:
        response = await asyncio.to_thread(
            requests.get,
            f"{settings.supabase_url.rstrip('/')}/auth/v1/user",
            headers={
                "apikey": settings.supabase_publishable_key,
                "Authorization": f"Bearer {credentials.credentials}",
            },
            timeout=10,
        )
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to verify the Supabase session. Please try again.",
        ) from exc

    if response.status_code in {401, 403}:
        raise _unauthorized_exception()
    if not response.ok:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Auth could not verify the session.",
        )

    try:
        auth_user = response.json()
        if not isinstance(auth_user, dict):
            raise _unauthorized_exception()
        subject = auth_user.get("id")
        raw_email = auth_user.get("email")
        if not isinstance(subject, str) or not subject or not isinstance(raw_email, str) or not raw_email.strip():
            raise _unauthorized_exception()
        email = raw_email.strip().lower()
    except (KeyError, TypeError, ValueError):
        raise _unauthorized_exception()

    db = get_database()
    user_document = await db.users.find_one({"_id": subject})
    if not user_document:
        existing_email = await db.users.find_one({"email": email})
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This email has existing Opportunities data linked to another account. Contact support to migrate it.",
            )

        metadata = auth_user.get("user_metadata")
        if not isinstance(metadata, dict):
            metadata = {}
        name = metadata.get("name") or metadata.get("full_name") or email.partition("@")[0]
        now = datetime.now(timezone.utc)
        user_document = {
            "_id": subject,
            "name": str(name).strip() or email.partition("@")[0],
            "email": email,
            "isPaid": True,
            "preferences": None,
            "resume": None,
            "usage": {"dailyCount": 0, "lastReset": date.today().isoformat()},
            "createdAt": now,
            "updatedAt": now,
        }
        try:
            await db.users.insert_one(user_document)
        except DuplicateRecordError as exc:
            user_document = await db.users.find_one({"_id": subject})
            if not user_document:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Could not initialize the Opportunities profile for this Supabase account.",
                ) from exc

    return user_document
