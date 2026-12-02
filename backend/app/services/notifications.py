"""Notification scheduling and payload construction.

Only the ATTRIBUTED event ("your turn has arrived") is scheduled; threshold
("approaching"/"urgent") and re-entry notifications were removed by design.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Candidate, NotificationEvent
from app.models.enums import NotificationEventType, NotificationStatus

DEDUP_WINDOW_SECONDS = 60


def build_payload(
    event_type: NotificationEventType,
    candidate: Candidate,
    position: int | None,
    filiere_code: str | None,
    regulator: str | None = None,
    room: str | None = None,
) -> dict:
    title = "FAME"
    body = "Your queue status has changed."
    if event_type == NotificationEventType.ATTRIBUTED:
        body = "You have been called. Please present yourself."
    elif event_type == NotificationEventType.IMMEDIATE:
        body = "You are next. Please present yourself."
    elif event_type == NotificationEventType.URGENT:
        body = "Your turn is approaching. Please stay nearby."
    elif event_type == NotificationEventType.APPROACHING:
        body = "Your turn is approaching."
    elif event_type == NotificationEventType.REVERSED:
        body = "You're back in the waiting queue."
    elif event_type == NotificationEventType.RETURNED:
        body = "Your queue status has changed."
    elif event_type == NotificationEventType.CANCELLED:
        body = "Your queue status has changed."

    return {
        "title": title,
        "body": body,
        "url": f"{settings.frontend_url}/",
        "data": {
            "eventType": event_type.value,
            "position": position,
            "filiere": filiere_code,
            "regulator": regulator,
            "room": room,
        },
    }


async def schedule_notification(
    session: AsyncSession,
    candidate_id: int,
    event_type: NotificationEventType,
    payload: dict,
    dedup_key: str,
) -> NotificationEvent | None:
    """Create a notification event if not recently deduplicated. Returns event or None."""
    cutoff = datetime.now(UTC) - timedelta(seconds=DEDUP_WINDOW_SECONDS)
    existing = (
        await session.execute(
            select(NotificationEvent).where(
                NotificationEvent.deduplication_key == dedup_key,
                NotificationEvent.status.in_(
                    [NotificationStatus.PENDING.value, NotificationStatus.SENT.value]
                ),
                NotificationEvent.created_at >= cutoff,
            )
        )
    ).scalars().first()
    if existing is not None:
        return None

    event = NotificationEvent(
        candidate_id=candidate_id,
        event_type=event_type.value,
        payload=json.dumps(payload),
        deduplication_key=dedup_key,
        status=NotificationStatus.PENDING.value,
    )
    session.add(event)
    await session.flush()
    return event

