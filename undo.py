import asyncio
from datetime import UTC, datetime
from sqlalchemy import select
from app.database import SessionFactory
from app.models import Candidate, QueueEntry, AttributionEvent
from app.models.enums import QueueStatus, AttributionOperation

async def main():
    async with SessionFactory() as s:
        c = (await s.execute(select(Candidate).where(Candidate.id == 48))).scalar_one()
        e = (await s.execute(select(QueueEntry).where(QueueEntry.candidate_id == 48))).scalar_one()
        complete = (await s.execute(
            select(AttributionEvent).where(
                AttributionEvent.candidate_id == 48,
                AttributionEvent.operation_type == AttributionOperation.COMPLETE,
            ).order_by(AttributionEvent.id.desc()).limit(1)
        )).scalar_one_or_none()
        if complete is None:
            print("no COMPLETE event for candidate 48")
            return
        now = datetime.now(UTC)
        e.status = QueueStatus.ATTRIBUTED
        e.attributed_at = now
        e.regulator = None
        e.room = None
        e.version = (e.version or 0) + 1
        s.add(AttributionEvent(
            candidate_id=c.id,
            organizer_id=complete.organizer_id,
            operation_type=AttributionOperation.UNDO,
            previous_state=complete.new_state,
            new_state=complete.previous_state,
            previous_filiere=complete.new_filiere,
            new_filiere=complete.previous_filiere,
            previous_queue_position=None,
            new_queue_position=None,
            undo_of=complete.id,
            related_event_id=complete.id,
        ))
        await s.commit()
        print(f"UNDONE: {c.first_name} {c.last_name} ({c.ensam_code}) -> ATTRIBUTED at {now.isoformat()}")

asyncio.run(main())


# docker exec fame-snop-postgres-1 psql -U fame -d fame -c "SELECT c.id, c.ensam_code, c.first_name, c.last_name, e.status, e.attributed_at FROM candidates c JOIN queue_entries e ON e.candidate_id = c.id WHERE c.first_name ILIKE '%chaimae%' OR c.last_name ILIKE '%korchi%';"

# docker exec fame-snop-postgres-1 psql -U fame -d fame -c "SELECT id, candidate_id, operation_type, previous_state, new_state, created_at FROM attribution_events WHERE candidate_id = 48 ORDER BY id;"
