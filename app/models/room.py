"""
Room / Venue Model
==================
Represents examination halls, venues, and classrooms.
"""

from typing import List, TYPE_CHECKING
from sqlalchemy import CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.schedule import ScheduleAssignment


class Room(Base):
    """Examination venue entity."""

    __tablename__ = "rooms"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="chk_room_capacity_positive"),
        CheckConstraint("penalty >= 0", name="chk_room_penalty_nonnegative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    room_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    penalty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    assignments: Mapped[List["ScheduleAssignment"]] = relationship("ScheduleAssignment", back_populates="room")

    def __repr__(self) -> str:
        return f"<Room(id={self.id}, code='{self.room_code}', capacity={self.capacity}, penalty={self.penalty})>"
