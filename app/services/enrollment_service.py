"""
Enrollment Service
==================
Business operations and domain validation for Student-Exam enrollments.
Manages the many-to-many relationship, enforces unique enrollments,
and keeps exam student counts synchronized.
"""

from typing import List, Optional
from sqlalchemy.orm import Session

from app.models.enrollment import Enrollment
from app.models.exam import Exam
from app.models.student import Student
from app.repositories.enrollment_repo import EnrollmentRepository
from app.repositories.exam_repo import ExamRepository
from app.repositories.student_repo import StudentRepository
from app.services.exceptions import (
    EntityConflictError,
    EntityNotFoundError,
    ValidationError,
)


class EnrollmentService:
    """Service orchestrating student exam enrollment business logic."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = EnrollmentRepository(session)
        self.exam_repo = ExamRepository(session)
        self.student_repo = StudentRepository(session)

    def add_enrollment(
        self,
        exam_id: int,
        student_id: int,
        enrollment_id: Optional[int] = None,
    ) -> Enrollment:
        """
        Enrolls a student in an examination.

        Validations:
            - Exam must exist
            - Student must exist
            - (exam_id, student_id) must not already exist (unique enrollment)
        Automatically increments / updates the cached student_count on Exam.
        """
        exam = self.exam_repo.get_by_id(exam_id)
        if exam is None:
            raise ValidationError(f"Referenced exam {exam_id} does not exist.", field="exam_id")

        student = self.student_repo.get_by_id(student_id)
        if student is None:
            raise ValidationError(
                f"Referenced student {student_id} does not exist.", field="student_id"
            )

        existing = self.repo.get_enrollment(exam_id, student_id)
        if existing is not None:
            raise EntityConflictError(
                f"Student {student_id} is already enrolled in Exam {exam_id}."
            )

        enrollment = Enrollment(
            id=enrollment_id,
            exam_id=exam_id,
            student_id=student_id,
        )
        self.repo.add(enrollment)

        # Update cached student count
        exam.student_count = (exam.student_count or 0) + 1

        self.session.flush()
        return enrollment

    def remove_enrollment(self, exam_id: int, student_id: int) -> bool:
        """
        Removes a student's enrollment in an examination.
        Updates the cached student_count on Exam.
        """
        exam = self.exam_repo.get_by_id(exam_id)
        if exam is None:
            raise EntityNotFoundError("Exam", exam_id)

        enrollment = self.repo.get_enrollment(exam_id, student_id)
        if enrollment is None:
            raise EntityNotFoundError(
                "Enrollment", f"exam_id={exam_id}, student_id={student_id}"
            )

        self.repo.delete(enrollment)

        # Update cached student count
        if exam.student_count > 0:
            exam.student_count -= 1

        self.session.flush()
        return True

    def list_students_for_exam(self, exam_id: int) -> List[Student]:
        """Retrieves all students taking a particular examination."""
        if not self.exam_repo.get_by_id(exam_id):
            raise EntityNotFoundError("Exam", exam_id)
        return self.repo.list_students_for_exam(exam_id)

    def list_exams_for_student(self, student_id: int) -> List[Exam]:
        """Retrieves all examinations registered for a particular student."""
        if not self.student_repo.get_by_id(student_id):
            raise EntityNotFoundError("Student", student_id)
        return self.repo.list_exams_for_student(student_id)

    def is_enrolled(self, exam_id: int, student_id: int) -> bool:
        """Returns True if the student is enrolled in the exam."""
        return self.repo.get_enrollment(exam_id, student_id) is not None

    def count_students_for_exam(self, exam_id: int) -> int:
        """Counts enrollments for an exam."""
        return self.repo.count_by_exam(exam_id)

    def count_exams_for_student(self, student_id: int) -> int:
        """Counts enrollments for a student."""
        return self.repo.count_by_student(student_id)
