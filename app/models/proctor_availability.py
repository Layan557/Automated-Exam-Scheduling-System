"""
Proctor Availability Model
==========================
Represents slot-by-slot faculty proctoring availability for Hard Constraint HC6.
"""

from typing import TYPE_CHECKING
from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.proctor import Proctor
    from app.models.time_slot import TimeSlot


class ProctorAvailability(Base):
    """Proctor availability declaration per time slot."""

    __tablename__ = "proctor_availabilities"
    __table_args__ = (
        UniqueConstraint("proctor_id", "time_slot_id", name="uq_proctor_timeslot_avail"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    proctor_id: Mapped[str] = mapped_column(
        String(16), ForeignKey("proctors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    time_slot_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("time_slots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    proctor: Mapped["Proctor"] = relationship("Proctor", back_populates="availabilities")
    time_slot: Mapped["TimeSlot"] = relationship("TimeSlot", back_populates="proctor_availabilities")

    def __repr__(self) -> str:
        return f"<ProctorAvailability(id={self.id}, proctor='{self.proctor_id}', slot={self.time_slot_id}, avail={self.available})>"
