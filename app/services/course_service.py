"""
Course / Exam Service
=====================
Business operations and domain validation for examinations and academic courses.
Supports CRUD, duration validation, academic level binding, and student count synchronization.
"""

from typing import List, Optional
from sqlalchemy.orm import Session

from app.models.academic_level import AcademicLevel
from app.models.exam import Exam
from app.repositories.academic_level_repo import AcademicLevelRepository
from app.repositories.enrollment_repo import EnrollmentRepository
from app.repositories.exam_repo import ExamRepository
from app.services.exceptions import (
    DependencyConflictError,
    EntityConflictError,
    EntityNotFoundError,
    ValidationError,
)


class CourseService:
    """Service orchestrating Course / Exam operations and business validation."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = ExamRepository(session)
        self.level_repo = AcademicLevelRepository(session)
        self.enrollment_repo = EnrollmentRepository(session)

    def list_exams(self, academic_level_id: Optional[int] = None) -> List[Exam]:
        """
        Lists exams, optionally filtered by academic progression cohort.
        """
        if academic_level_id is not None:
            all_exams = self.repo.list_all_with_level()
            return [e for e in all_exams if e.academic_level_id == academic_level_id]
        return self.repo.list_all_with_level()

    def get_exam(self, exam_id: int) -> Optional[Exam]:
        """Retrieves an exam by primary key."""
        return self.repo.get_by_id(exam_id)

    def get_by_course_code(self, course_code: str) -> Optional[Exam]:
        """Retrieves an exam by course code."""
        return self.repo.get_by_course_code(course_code.strip())

    def create_exam(
        self,
        course_code: str,
        title: str,
        duration_minutes: int,
        academic_level_id: int,
        student_count: Optional[int] = None,
        exam_id: Optional[int] = None,
    ) -> Exam:
        """
        Creates a new course examination entity.

        Validations:
            - course_code must be non-empty and unique
            - title must be non-empty
            - duration_minutes must be > 0
            - academic_level_id must reference an existing AcademicLevel
            - student_count must be >= 0 if supplied
        """
        cleaned_code = course_code.strip() if course_code else ""
        cleaned_title = title.strip() if title else ""

        if not cleaned_code:
            raise ValidationError("Course code cannot be empty.", field="course_code")
        if not cleaned_title:
            raise ValidationError("Exam title cannot be empty.", field="title")
        if duration_minutes <= 0:
            raise ValidationError(
                f"Exam duration must be positive (> 0 minutes), got {duration_minutes}.",
                field="duration_minutes",
            )

        # Check unique course code
        if self.repo.get_by_course_code(cleaned_code):
            raise EntityConflictError(f"Exam with course code '{cleaned_code}' already exists.")

        # Check foreign reference to academic level
        level = self.level_repo.get_by_id(academic_level_id)
        if level is None:
            raise ValidationError(
                f"Referenced academic_level_id {academic_level_id} does not exist.",
                field="academic_level_id",
            )

        initial_count = 0 if student_count is None else student_count
        if initial_count < 0:
            raise ValidationError("Student count cannot be negative.", field="student_count")

        exam = Exam(
            id=exam_id,
            course_code=cleaned_code,
            title=cleaned_title,
            duration_minutes=duration_minutes,
            student_count=initial_count,
            academic_level_id=academic_level_id,
        )
        self.repo.add(exam)
        self.session.flush()
        return exam

    def update_exam(
        self,
        exam_id: int,
        course_code: Optional[str] = None,
        title: Optional[str] = None,
        duration_minutes: Optional[int] = None,
        academic_level_id: Optional[int] = None,
        student_count: Optional[int] = None,
    ) -> Exam:
        """
        Updates an existing course examination entity with validation.
        """
        exam = self.get_exam(exam_id)
        if exam is None:
            raise EntityNotFoundError("Exam", exam_id)

        if course_code is not None:
            cleaned_code = course_code.strip()
            if not cleaned_code:
                raise ValidationError("Course code cannot be empty.", field="course_code")
            existing = self.repo.get_by_course_code(cleaned_code)
            if existing and existing.id != exam_id:
                raise EntityConflictError(f"Course code '{cleaned_code}' is already in use.")
            exam.course_code = cleaned_code

        if title is not None:
            cleaned_title = title.strip()
            if not cleaned_title:
                raise ValidationError("Exam title cannot be empty.", field="title")
            exam.title = cleaned_title

        if duration_minutes is not None:
            if duration_minutes <= 0:
                raise ValidationError(
                    f"Exam duration must be positive (> 0 minutes), got {duration_minutes}.",
                    field="duration_minutes",
                )
            exam.duration_minutes = duration_minutes

        if academic_level_id is not None:
            level = self.level_repo.get_by_id(academic_level_id)
            if level is None:
                raise ValidationError(
                    f"Referenced academic_level_id {academic_level_id} does not exist.",
                    field="academic_level_id",
                )
            exam.academic_level_id = academic_level_id

        if student_count is not None:
            if student_count < 0:
                raise ValidationError("Student count cannot be negative.", field="student_count")
            exam.student_count = student_count

        self.session.flush()
        return exam

    def delete_exam(self, exam_id: int, allow_cascade: bool = False) -> bool:
        """
        Deletes an exam.
        If allow_cascade is False and assignments exist in solved schedules, deletion is blocked.
        """
        exam = self.get_exam(exam_id)
        if exam is None:
            raise EntityNotFoundError("Exam", exam_id)

        if not allow_cascade and len(exam.assignments) > 0:
            raise DependencyConflictError(
                f"Cannot delete Exam '{exam.course_code}' because it is assigned in {len(exam.assignments)} schedule assignment(s)."
            )

        self.repo.delete(exam)
        self.session.flush()
        return True

    def derive_student_count(self, exam_id: int) -> int:
        """
        Derives the exact number of enrolled students from the enrollments bridge table.
        """
        exam = self.get_exam(exam_id)
        if exam is None:
            raise EntityNotFoundError("Exam", exam_id)
        return self.enrollment_repo.count_by_exam(exam_id)

    def sync_student_count(self, exam_id: int) -> int:
        """
        Synchronizes the cached student_count on Exam from actual enrollments.
        Returns the updated count.
        """
        exam = self.get_exam(exam_id)
        if exam is None:
            raise EntityNotFoundError("Exam", exam_id)
        actual_count = self.enrollment_repo.count_by_exam(exam_id)
        exam.student_count = actual_count
        self.session.flush()
        return actual_count


# Canonical domain alias
ExamService = CourseService
