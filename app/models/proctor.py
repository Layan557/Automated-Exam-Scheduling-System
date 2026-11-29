"""
Proctor Model
=============
Represents faculty members and invigilators supervising examination halls.
Enforces canonical domain terminology ('Proctor').
"""

from typing import List, TYPE_CHECKING
from sqlalchemy import Boolean, CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.proctor_availability import ProctorAvailability
    from app.models.schedule import ScheduleAssignment


class Proctor(Base):
    """Faculty examination proctor entity."""

    __tablename__ = "proctors"
    __table_args__ = (
        CheckConstraint("max_exams > 0", name="chk_proctor_max_exams_positive"),
    )

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    proctor_name: Mapped[str] = mapped_column(String(128), nullable=False)
    max_exams: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    availabilities: Mapped[List["ProctorAvailability"]] = relationship(
        "ProctorAvailability", back_populates="proctor", cascade="all, delete-orphan"
    )
    assignments: Mapped[List["ScheduleAssignment"]] = relationship("ScheduleAssignment", back_populates="proctor")

    def __repr__(self) -> str:
        return f"<Proctor(id='{self.id}', name='{self.proctor_name}', max_exams={self.max_exams})>"
