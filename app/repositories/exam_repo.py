"""
Exam Repository
===============
Data access methods for Exams and Student Enrollments.
"""

from typing import List, Optional
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.exam import Exam
from app.models.enrollment import Enrollment
from app.repositories.base import BaseRepository


class ExamRepository(BaseRepository[Exam]):
    """Repository handling Exam and Enrollment database operations."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, Exam)

    def get_by_course_code(self, course_code: str) -> Optional[Exam]:
        """Retrieves an examination by its unique course code (e.g. 'CRS-000')."""
        stmt = select(Exam).where(Exam.course_code == course_code)
        return self.session.scalars(stmt).first()

    def list_all_with_level(self) -> List[Exam]:
        """Loads all exams eagerly joined with their academic levels."""
        stmt = select(Exam).options(joinedload(Exam.academic_level))
        return list(self.session.scalars(stmt).all())

    def count_enrollments(self) -> int:
        """Returns the total number of student enrollment records."""
        stmt = select(func.count()).select_from(Enrollment)
        return int(self.session.scalar(stmt) or 0)
