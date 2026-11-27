from __future__ import annotations

import asyncio
import base64
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field

from backend.database import get_database
from backend.services.dry_run_tracker import create_dry_run_tracking_result
from backend.services.resume_parser import ResumeParserError, parse_resume_bytes
from backend.services.security import build_public_user, get_current_user, sync_usage_if_needed

router = APIRouter(prefix="/api", tags=["apply"])
MAX_RESUME_BYTES = 10 * 1024 * 1024


class TrackApplicationRequest(BaseModel):
    job_id: str = Field(alias="jobId")

    model_config = ConfigDict(populate_by_name=True, extra="ignore")


def _iso(value) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc).isoformat()
    return str(value)


def _serialize_application(document: dict) -> dict:
    return {
        "id": str(document["_id"]),
        "jobId": document.get("jobId"),
        "jobTitle": document.get("jobTitle"),
        "company": document.get("company"),
        "source": document.get("source"),
        "jobLink": document.get("jobLink"),
        "matchScore": document.get("matchScore", 0),
        "status": document.get("status"),
        "message": document.get("message"),
        "coverLetter": document.get("coverLetter", ""),
        "appliedAt": _iso(document.get("appliedAt")),
        "updatedAt": _iso(document.get("updatedAt")),
    }


@router.post("/resume/upload")
async def upload_resume(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
) -> dict:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only PDF resumes are supported.")

    file_bytes = await file.read(MAX_RESUME_BYTES + 1)
    if not file_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(file_bytes) > MAX_RESUME_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Resume PDFs must be 10 MB or smaller.")
    if not file_bytes.startswith(b"%PDF-"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The uploaded file is not a valid PDF.")

    try:
        parsed = await asyncio.to_thread(parse_resume_bytes, file_bytes)
    except ResumeParserError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    encoded_file = base64.b64encode(file_bytes).decode("utf-8")
    resume_document = {
        "filename": file.filename,
        "contentType": file.content_type or "application/pdf",
        "text": parsed["text"],
        "pageCount": parsed["pageCount"],
        "uploadedAt": datetime.utcnow(),
        "originalFileB64": encoded_file,
    }

    db = get_database()
    await db.users.update_one(
        {"_id": current_user["_id"]},
        {"$set": {"resume": resume_document, "updatedAt": datetime.utcnow()}},
    )
    current_user["resume"] = resume_document

    return {
        "message": "Resume uploaded and parsed successfully.",
        "resume": {
            "filename": resume_document["filename"],
            "pageCount": resume_document["pageCount"],
            "uploadedAt": _iso(resume_document["uploadedAt"]),
            "preview": parsed["preview"],
            "sections": parsed["sections"],
        },
        "user": build_public_user(current_user).model_dump(by_alias=True),
    }


@router.get("/applications")
async def list_applications(current_user: dict = Depends(get_current_user)) -> dict:
    db = get_database()
    await sync_usage_if_needed(current_user)
    applications = await db.applications.find({"userId": str(current_user["_id"])}).sort("appliedAt", -1).to_list(length=200)
    return {
        "applications": [_serialize_application(document) for document in applications],
        "user": build_public_user(current_user).model_dump(by_alias=True),
    }


@router.post("/applications/track")
async def track_application_dry_run(
    payload: TrackApplicationRequest,
    current_user: dict = Depends(get_current_user),
) -> dict:
    db = get_database()
    await sync_usage_if_needed(current_user)

    job = await db.jobs.find_one({"_id": payload.job_id, "userId": str(current_user["_id"])})
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    result = create_dry_run_tracking_result(job)
    status_value = result["status"]
    now = datetime.utcnow()
    application_updates = {
        "jobId": str(job["_id"]),
        "jobTitle": job["title"],
        "company": job["company"],
        "source": job["source"],
        "jobLink": job["link"],
        "matchScore": job.get("matchScore", 0),
        "status": status_value,
        "message": result.get("message", ""),
        "coverLetter": job.get("coverLetter", ""),
        "updatedAt": now,
    }

    application_document = await db.applications.find_one_and_update(
        {"userId": str(current_user["_id"]), "jobLink": job["link"]},
        {
            "$set": application_updates,
            "$setOnInsert": {"userId": str(current_user["_id"]), "appliedAt": now},
        },
        upsert=True,
    )

    if application_document is None:
        application_document = await db.applications.find_one({"userId": str(current_user["_id"]), "jobLink": job["link"]})

    await db.jobs.update_one(
        {"_id": job["_id"]},
        {"$set": {"applicationStatus": status_value, "updatedAt": now}},
    )

    return {
        "application": _serialize_application(application_document),
        "usage": current_user["usage"],
    }
