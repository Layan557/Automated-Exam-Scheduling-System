"""
Student Service
===============
Business operations and domain validation for university students.
"""

from typing import List, Optional
from sqlalchemy.orm import Session

from app.models.student import Student
from app.repositories.student_repo import StudentRepository
from app.services.exceptions import (
    EntityConflictError,
    EntityNotFoundError,
    ValidationError,
)


class StudentService:
    """Service orchestrating Student entity operations and business validation."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = StudentRepository(session)

    def list_students(self) -> List[Student]:
        """Lists all registered students."""
        return self.repo.list_all()

    def get_student(self, student_id: int) -> Optional[Student]:
        """Retrieves a student by primary key."""
        return self.repo.get_by_id(student_id)

    def get_by_student_number(self, student_number: str) -> Optional[Student]:
        """Retrieves a student by university student number."""
        return self.repo.get_by_student_number(student_number.strip() if student_number else "")

    def create_student(
        self,
        student_number: str,
        student_name: str,
        student_id: Optional[int] = None,
    ) -> Student:
        """
        Creates a new student entity.

        Validations:
            - student_number must be non-empty and unique
            - student_name must be non-empty
        """
        cleaned_num = student_number.strip() if student_number else ""
        cleaned_name = student_name.strip() if student_name else ""

        if not cleaned_num:
            raise ValidationError("Student number cannot be empty.", field="student_number")
        if not cleaned_name:
            raise ValidationError("Student name cannot be empty.", field="student_name")

        if self.repo.get_by_student_number(cleaned_num):
            raise EntityConflictError(f"Student with number '{cleaned_num}' already exists.")

        student = Student(
            id=student_id,
            student_number=cleaned_num,
            student_name=cleaned_name,
        )
        self.repo.add(student)
        self.session.flush()
        return student

    def update_student(
        self,
        student_id: int,
        student_number: Optional[str] = None,
        student_name: Optional[str] = None,
    ) -> Student:
        """
        Updates an existing student entity with validation.
        """
        student = self.get_student(student_id)
        if student is None:
            raise EntityNotFoundError("Student", student_id)

        if student_number is not None:
            cleaned_num = student_number.strip()
            if not cleaned_num:
                raise ValidationError("Student number cannot be empty.", field="student_number")
            existing = self.repo.get_by_student_number(cleaned_num)
            if existing and existing.id != student_id:
                raise EntityConflictError(f"Student number '{cleaned_num}' is already in use.")
            student.student_number = cleaned_num

        if student_name is not None:
            cleaned_name = student_name.strip()
            if not cleaned_name:
                raise ValidationError("Student name cannot be empty.", field="student_name")
            student.student_name = cleaned_name

        self.session.flush()
        return student

    def delete_student(self, student_id: int) -> bool:
        """
        Deletes a student. Associated enrollments cascade by database foreign key.
        """
        student = self.get_student(student_id)
        if student is None:
            raise EntityNotFoundError("Student", student_id)

        self.repo.delete(student)
        self.session.flush()
        return True
