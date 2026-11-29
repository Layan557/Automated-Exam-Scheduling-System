"""
Exam / Course Model
===================
Represents an academic course examination entity.
"""

from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import CheckConstraint, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.academic_level import AcademicLevel
    from app.models.enrollment import Enrollment
    from app.models.schedule import ScheduleAssignment
    from app.models.benchmark_constraint import BenchmarkConstraint


class Exam(Base):
    """Examination course entity."""

    __tablename__ = "exams"
    __table_args__ = (
        CheckConstraint("duration_minutes > 0", name="chk_exam_duration_positive"),
        CheckConstraint("student_count >= 0", name="chk_exam_student_count_nonnegative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    course_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    student_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    academic_level_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("academic_levels.id", ondelete="RESTRICT"), nullable=True, index=True
    )

    # Relationships
    academic_level: Mapped[Optional["AcademicLevel"]] = relationship("AcademicLevel", back_populates="exams")
    enrollments: Mapped[List["Enrollment"]] = relationship("Enrollment", back_populates="exam", cascade="all, delete-orphan")
    assignments: Mapped[List["ScheduleAssignment"]] = relationship("ScheduleAssignment", back_populates="exam", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Exam(id={self.id}, code='{self.course_code}', duration={self.duration_minutes}m, students={self.student_count})>"
