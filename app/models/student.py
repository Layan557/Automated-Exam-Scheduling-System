"""
Student Model
=============
Represents individual university students sitting for examinations.
"""

from typing import List, TYPE_CHECKING
from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.enrollment import Enrollment


class Student(Base):
    """University student entity."""

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    student_name: Mapped[str] = mapped_column(String(128), nullable=False)

    # Relationships
    enrollments: Mapped[List["Enrollment"]] = relationship(
        "Enrollment", back_populates="student", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Student(id={self.id}, number='{self.student_number}', name='{self.student_name}')>"
