"""Candidate-facing schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class CandidateProfile(BaseModel):
    id: int
    ensam_code: str
    first_name: str
    last_name: str
    year: str | None
    email: str | None
    phone: str | None
    filiere_code: str | None


class ContactUpdateRequest(BaseModel):
    email: str | None = None
    phone: str | None = None


class QueueStatusResponse(BaseModel):
    status: str
    position: int | None
    attributed_rank: int | None
    filiere_code: str | None
    filiere_name: str | None
    company_name: str
    joined_at: datetime | None
    attributed_at: datetime | None
    regulator: str | None
    room: str | None
    message: str


class CandidateMeResponse(BaseModel):
    candidate: CandidateProfile
    queue: QueueStatusResponse


class PushSubscriptionRequest(BaseModel):
    endpoint: str
    p256dh: str
    auth: str
    expiration_time: datetime | None = None


class PushSubscriptionResponse(BaseModel):
    id: int
    endpoint: str
    created_at: datetime
