"""
TimeSlot / Period Model
=======================
Represents discrete time periods in the examination calendar.
"""

from datetime import date, datetime, time, timedelta
from typing import List, TYPE_CHECKING
from sqlalchemy import CheckConstraint, Date, Integer, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.proctor_availability import ProctorAvailability
    from app.models.schedule import ScheduleAssignment


class TimeSlot(Base):
    """Examination period / time slot entity."""

    __tablename__ = "time_slots"
    __table_args__ = (
        CheckConstraint("duration_minutes > 0", name="chk_timeslot_duration_positive"),
        CheckConstraint("penalty >= 0", name="chk_timeslot_penalty_nonnegative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exam_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    penalty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    proctor_availabilities: Mapped[List["ProctorAvailability"]] = relationship(
        "ProctorAvailability", back_populates="time_slot", cascade="all, delete-orphan"
    )
    assignments: Mapped[List["ScheduleAssignment"]] = relationship("ScheduleAssignment", back_populates="time_slot")

    @property
    def end_time(self) -> time:
        """Derives the completion time from start_time and duration_minutes."""
        base_d = self.exam_date if self.exam_date else date(2000, 1, 1)
        dt = datetime.combine(base_d, self.start_time) + timedelta(minutes=self.duration_minutes)
        return dt.time()

    def __repr__(self) -> str:
        return f"<TimeSlot(id={self.id}, date={self.exam_date}, start={self.start_time}, duration={self.duration_minutes}m)>"

