"""
Enrollment Repository
=====================
Data access methods for Student-Exam enrollment mappings.
Critical for building student conflict matrices and hard constraint validation.
"""

from typing import List, Optional
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.enrollment import Enrollment
from app.models.exam import Exam
from app.models.student import Student
from app.repositories.base import BaseRepository


class EnrollmentRepository(BaseRepository[Enrollment]):
    """Repository handling Student-Exam Enrollment operations."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, Enrollment)

    def get_enrollment(self, exam_id: int, student_id: int) -> Optional[Enrollment]:
        """Retrieves a specific enrollment record by exam and student composite identity."""
        stmt = select(Enrollment).where(
            Enrollment.exam_id == exam_id,
            Enrollment.student_id == student_id,
        )
        return self.session.scalars(stmt).first()

    def list_by_exam(self, exam_id: int) -> List[Enrollment]:
        """Lists all enrollment records for a given exam."""
        stmt = (
            select(Enrollment)
            .options(joinedload(Enrollment.student))
            .where(Enrollment.exam_id == exam_id)
            .order_by(Enrollment.student_id.asc())
        )
        return list(self.session.scalars(stmt).all())

    def list_by_student(self, student_id: int) -> List[Enrollment]:
        """Lists all enrollment records for a given student."""
        stmt = (
            select(Enrollment)
            .options(joinedload(Enrollment.exam))
            .where(Enrollment.student_id == student_id)
            .order_by(Enrollment.exam_id.asc())
        )
        return list(self.session.scalars(stmt).all())

    def list_students_for_exam(self, exam_id: int) -> List[Student]:
        """Retrieves all student entities registered for an exam."""
        stmt = (
            select(Student)
            .join(Enrollment, Student.id == Enrollment.student_id)
            .where(Enrollment.exam_id == exam_id)
            .order_by(Student.id.asc())
        )
        return list(self.session.scalars(stmt).all())

    def list_exams_for_student(self, student_id: int) -> List[Exam]:
        """Retrieves all exam entities registered for a student."""
        stmt = (
            select(Exam)
            .join(Enrollment, Exam.id == Enrollment.exam_id)
            .where(Enrollment.student_id == student_id)
            .order_by(Exam.id.asc())
        )
        return list(self.session.scalars(stmt).all())

    def count_by_exam(self, exam_id: int) -> int:
        """Returns the number of enrolled students for a specific exam."""
        stmt = select(func.count()).select_from(Enrollment).where(Enrollment.exam_id == exam_id)
        return int(self.session.scalar(stmt) or 0)

    def count_by_student(self, student_id: int) -> int:
        """Returns the number of exams enrolled by a specific student."""
        stmt = select(func.count()).select_from(Enrollment).where(Enrollment.student_id == student_id)
        return int(self.session.scalar(stmt) or 0)

    def delete_enrollment(self, exam_id: int, student_id: int) -> bool:
        """Deletes an enrollment by exam and student IDs."""
        enrollment = self.get_enrollment(exam_id, student_id)
        if enrollment is not None:
            self.session.delete(enrollment)
            return True
        return False
