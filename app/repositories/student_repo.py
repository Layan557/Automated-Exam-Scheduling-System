"""
Student Repository
==================
Data access methods for Student entities.
"""

from typing import Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.student import Student
from app.repositories.base import BaseRepository


class StudentRepository(BaseRepository[Student]):
    """Repository handling Student database operations."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, Student)

    def get_by_student_number(self, student_number: str) -> Optional[Student]:
        """Retrieves a student by their unique student number (e.g. 'STU-0')."""
        stmt = select(Student).where(Student.student_number == student_number)
        return self.session.scalars(stmt).first()
