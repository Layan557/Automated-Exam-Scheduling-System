"""
Proctor Repository
==================
Data access methods for Proctors and Proctor Availabilities.
"""

from typing import List, Optional
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.proctor import Proctor
from app.models.proctor_availability import ProctorAvailability
from app.models.time_slot import TimeSlot
from app.repositories.base import BaseRepository


class ProctorRepository(BaseRepository[Proctor]):
    """Repository handling Proctor and availability database operations."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, Proctor)

    def list_active(self) -> List[Proctor]:
        """Retrieves all active proctors."""
        stmt = select(Proctor).where(Proctor.is_active.is_(True)).order_by(Proctor.id.asc())
        return list(self.session.scalars(stmt).all())

    def count_availabilities(self) -> int:
        """Returns the total number of proctor availability records."""
        stmt = select(func.count()).select_from(ProctorAvailability)
        return int(self.session.scalar(stmt) or 0)

    def get_availability(self, proctor_id: str, time_slot_id: int) -> Optional[ProctorAvailability]:
        """Retrieves availability entry for a specific proctor and time slot."""
        stmt = select(ProctorAvailability).where(
            ProctorAvailability.proctor_id == proctor_id,
            ProctorAvailability.time_slot_id == time_slot_id,
        )
        return self.session.scalars(stmt).first()

    def set_availability(self, proctor_id: str, time_slot_id: int, available: bool) -> ProctorAvailability:
        """Upserts proctor availability status for a time slot."""
        existing = self.get_availability(proctor_id, time_slot_id)
        if existing is not None:
            existing.available = available
            return existing
        new_avail = ProctorAvailability(proctor_id=proctor_id, time_slot_id=time_slot_id, available=available)
        self.session.add(new_avail)
        return new_avail

    def list_availabilities_for_proctor(self, proctor_id: str) -> List[ProctorAvailability]:
        """Retrieves all availability records for a given proctor."""
        stmt = (
            select(ProctorAvailability)
            .where(ProctorAvailability.proctor_id == proctor_id)
            .order_by(ProctorAvailability.time_slot_id.asc())
        )
        return list(self.session.scalars(stmt).all())

    def list_available_for_slot(self, time_slot_id: int) -> List[Proctor]:
        """Retrieves proctors marked available for a specific time slot."""
        stmt = (
            select(Proctor)
            .join(ProctorAvailability, Proctor.id == ProctorAvailability.proctor_id)
            .where(
                ProctorAvailability.time_slot_id == time_slot_id,
                ProctorAvailability.available.is_(True),
                Proctor.is_active.is_(True),
            )
            .order_by(Proctor.id.asc())
        )
        return list(self.session.scalars(stmt).all())

    def list_available_slots_for_proctor(self, proctor_id: str) -> List[TimeSlot]:
        """Retrieves all time slots where the proctor is available."""
        stmt = (
            select(TimeSlot)
            .join(ProctorAvailability, TimeSlot.id == ProctorAvailability.time_slot_id)
            .where(
                ProctorAvailability.proctor_id == proctor_id,
                ProctorAvailability.available.is_(True),
            )
            .order_by(TimeSlot.exam_date.asc(), TimeSlot.start_time.asc())
        )
        return list(self.session.scalars(stmt).all())

    def delete_availability(self, proctor_id: str, time_slot_id: int) -> bool:
        """Deletes an availability record."""
        existing = self.get_availability(proctor_id, time_slot_id)
        if existing is not None:
            self.session.delete(existing)
            return True
        return False

