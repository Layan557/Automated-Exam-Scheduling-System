"""
Schedule and Assignment Models
==============================
Represents solved timetable sessions (ExamSchedule) and granular slot-room-proctor assignments (ScheduleAssignment).
"""

from datetime import datetime
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.exam import Exam
    from app.models.proctor import Proctor
    from app.models.room import Room
    from app.models.time_slot import TimeSlot


class ExamSchedule(Base):
    """Timetable generation session metadata."""

    __tablename__ = "exam_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(16), default="2025-2026", nullable=False)
    term: Mapped[str] = mapped_column(String(16), default="Term 1", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="NOT_SOLVED", nullable=False)
    objective_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    wall_time_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    conflict_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    optimization_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    # Relationships
    assignments: Mapped[List["ScheduleAssignment"]] = relationship(
        "ScheduleAssignment", back_populates="schedule", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<ExamSchedule(id={self.id}, name='{self.name}', status='{self.status}', score={self.objective_score})>"


class ScheduleAssignment(Base):
    """Specific exam assignment binding an exam to a room, period, and proctor."""

    __tablename__ = "schedule_assignments"
    __table_args__ = (
        UniqueConstraint("schedule_id", "exam_id", name="uq_schedule_exam_once"),
        Index("idx_assign_room_slot", "schedule_id", "room_id", "time_slot_id"),
        Index("idx_assign_proctor_slot", "schedule_id", "proctor_id", "time_slot_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    schedule_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("exam_schedules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exam_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("exams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    room_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("rooms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    time_slot_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("time_slots.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    proctor_id: Mapped[Optional[str]] = mapped_column(
        String(16), ForeignKey("proctors.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Relationships
    schedule: Mapped["ExamSchedule"] = relationship("ExamSchedule", back_populates="assignments")
    exam: Mapped["Exam"] = relationship("Exam", back_populates="assignments")
    room: Mapped["Room"] = relationship("Room", back_populates="assignments")
    time_slot: Mapped["TimeSlot"] = relationship("TimeSlot", back_populates="assignments")
    proctor: Mapped[Optional["Proctor"]] = relationship("Proctor", back_populates="assignments")

    def __repr__(self) -> str:
        return (
            f"<ScheduleAssignment(id={self.id}, schedule={self.schedule_id}, "
            f"exam={self.exam_id}, room={self.room_id}, slot={self.time_slot_id}, proctor='{self.proctor_id}')>"
        )
