"""
Enrollment Bridge Model
=======================
Many-to-many relationship linking Students to their enrolled Exams.
Forms the fundamental data structure for calculating student conflict graphs (HC9).
"""

from typing import TYPE_CHECKING
from sqlalchemy import ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.exam import Exam
    from app.models.student import Student


class Enrollment(Base):
    """Student course enrollment bridge entity."""

    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("exam_id", "student_id", name="uq_enrollment_exam_student"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_id: Mapped[int] = mapped_column(Integer, ForeignKey("exams.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)

    # Relationships
    exam: Mapped["Exam"] = relationship("Exam", back_populates="enrollments")
    student: Mapped["Student"] = relationship("Student", back_populates="enrollments")

    def __repr__(self) -> str:
        return f"<Enrollment(id={self.id}, exam_id={self.exam_id}, student_id={self.student_id})>"
