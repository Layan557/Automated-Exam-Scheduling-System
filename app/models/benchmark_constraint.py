"""
Benchmark Constraint Model
==========================
Stores native ITC-2007 institutional constraints (AFTER, EXAM_COINCIDENCE, EXCLUSION, ROOM_EXCLUSIVE).
"""

from typing import TYPE_CHECKING
from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.exam import Exam


class BenchmarkConstraint(Base):
    """Institutional constraint extracted from benchmark instances."""

    __tablename__ = "benchmark_constraints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    constraint_type: Mapped[str] = mapped_column(String(32), nullable=False)
    exam_a_id: Mapped[int] = mapped_column(Integer, ForeignKey("exams.id", ondelete="CASCADE"), nullable=False, index=True)
    exam_b_id: Mapped[int] = mapped_column(Integer, ForeignKey("exams.id", ondelete="CASCADE"), nullable=False, index=True)
    raw_line: Mapped[str] = mapped_column(String(128), nullable=False)

    # Relationships
    exam_a: Mapped["Exam"] = relationship("Exam", foreign_keys=[exam_a_id])
    exam_b: Mapped["Exam"] = relationship("Exam", foreign_keys=[exam_b_id])

    def __repr__(self) -> str:
        return f"<BenchmarkConstraint(id={self.id}, type='{self.constraint_type}', a={self.exam_a_id}, b={self.exam_b_id})>"
