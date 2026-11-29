"""
Academic Level Service
======================
Business operations and domain validation for academic progression cohorts (Levels 1 to 4).
"""

from typing import List, Optional
from sqlalchemy.orm import Session

from app.models.academic_level import AcademicLevel
from app.repositories.academic_level_repo import AcademicLevelRepository
from app.repositories.exam_repo import ExamRepository
from app.services.exceptions import (
    DependencyConflictError,
    EntityConflictError,
    EntityNotFoundError,
    ValidationError,
)


class AcademicLevelService:
    """Service orchestrating AcademicLevel domain operations and business validation."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = AcademicLevelRepository(session)
        self.exam_repo = ExamRepository(session)

    def list_all(self) -> List[AcademicLevel]:
        """Returns all academic progression cohorts."""
        return self.repo.list_all()

    def list_academic_levels(self) -> List[AcademicLevel]:
        """Returns all academic progression cohorts (alias for list_all)."""
        return self.list_all()

    def get_by_id(self, level_id: int) -> Optional[AcademicLevel]:
        """Finds an academic level by primary key."""
        return self.repo.get_by_id(level_id)

    def get_by_code(self, code: str) -> Optional[AcademicLevel]:
        """Finds an academic level by code (e.g. 'LVL-1')."""
        return self.repo.get_by_code(code.strip())

    def create_level(
        self,
        code: str,
        name: str,
        year_number: int,
        level_id: Optional[int] = None,
    ) -> AcademicLevel:
        """
        Creates and persists a new academic level with validation.

        Validations:
            - code must be non-empty and unique
            - name must be non-empty
            - year_number must be between 1 and 4
        """
        cleaned_code = code.strip() if code else ""
        cleaned_name = name.strip() if name else ""

        if not cleaned_code:
            raise ValidationError("Academic level code cannot be empty.", field="code")
        if not cleaned_name:
            raise ValidationError("Academic level name cannot be empty.", field="name")
        if not (1 <= year_number <= 4):
            raise ValidationError(
                f"Year number must be between 1 and 4, got {year_number}.", field="year_number"
            )

        if self.repo.get_by_code(cleaned_code):
            raise EntityConflictError(f"Academic level with code '{cleaned_code}' already exists.")

        level = AcademicLevel(
            id=level_id,
            code=cleaned_code,
            name=cleaned_name,
            year_number=year_number,
        )
        self.repo.add(level)
        self.session.flush()
        return level

    def update_level(
        self,
        level_id: int,
        code: Optional[str] = None,
        name: Optional[str] = None,
        year_number: Optional[int] = None,
    ) -> AcademicLevel:
        """
        Updates an existing academic level cohort with validation.
        """
        level = self.get_by_id(level_id)
        if level is None:
            raise EntityNotFoundError("AcademicLevel", level_id)

        if code is not None:
            cleaned_code = code.strip()
            if not cleaned_code:
                raise ValidationError("Academic level code cannot be empty.", field="code")
            existing = self.repo.get_by_code(cleaned_code)
            if existing and existing.id != level_id:
                raise EntityConflictError(f"Academic level code '{cleaned_code}' is already in use.")
            level.code = cleaned_code

        if name is not None:
            cleaned_name = name.strip()
            if not cleaned_name:
                raise ValidationError("Academic level name cannot be empty.", field="name")
            level.name = cleaned_name

        if year_number is not None:
            if not (1 <= year_number <= 4):
                raise ValidationError(
                    f"Year number must be between 1 and 4, got {year_number}.", field="year_number"
                )
            level.year_number = year_number

        self.session.flush()
        return level

    def delete_level(self, level_id: int) -> bool:
        """
        Deletes an academic level if no exams are associated with it.
        """
        level = self.get_by_id(level_id)
        if level is None:
            raise EntityNotFoundError("AcademicLevel", level_id)

        # Check for associated exams
        if len(level.exams) > 0:
            raise DependencyConflictError(
                f"Cannot delete AcademicLevel '{level.code}' because it has {len(level.exams)} associated exams."
            )

        self.repo.delete(level)
        self.session.flush()
        return True
