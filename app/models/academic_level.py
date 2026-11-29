"""
Academic Level Model
====================
Represents undergraduate academic progression cohorts (Level 1 to 4)
for enforcing Hard Constraint HC3 (no simultaneous exams within the same level).
"""

from typing import List, TYPE_CHECKING
from sqlalchemy import CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.exam import Exam


class AcademicLevel(Base):
    """Academic level cohort entity."""

    __tablename__ = "academic_levels"
    __table_args__ = (
        CheckConstraint("year_number >= 1 AND year_number <= 4", name="chk_academic_level_year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    year_number: Mapped[int] = mapped_column(Integer, nullable=False)

    # Relationships
    exams: Mapped[List["Exam"]] = relationship("Exam", back_populates="academic_level", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<AcademicLevel(id={self.id}, code='{self.code}', name='{self.name}')>"
