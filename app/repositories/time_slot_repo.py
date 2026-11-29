"""
TimeSlot Repository
===================
Data access methods for TimeSlot / Period entities.
"""

from datetime import date
from typing import List
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.time_slot import TimeSlot
from app.repositories.base import BaseRepository


class TimeSlotRepository(BaseRepository[TimeSlot]):
    """Repository handling TimeSlot database operations."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, TimeSlot)

    def list_all(self) -> List[TimeSlot]:
        """Retrieves all periods ordered chronologically by date, start time, and ID."""
        stmt = select(TimeSlot).order_by(
            TimeSlot.exam_date.asc(),
            TimeSlot.start_time.asc(),
            TimeSlot.id.asc(),
        )
        return list(self.session.scalars(stmt).all())

    def list_by_date(self, target_date: date) -> List[TimeSlot]:
        """Retrieves all periods scheduled on a specific date."""
        stmt = select(TimeSlot).where(TimeSlot.exam_date == target_date).order_by(TimeSlot.start_time.asc())
        return list(self.session.scalars(stmt).all())
