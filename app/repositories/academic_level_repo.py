"""
Academic Level Repository
=========================
Data access methods for AcademicLevel cohorts.
"""

from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.academic_level import AcademicLevel
from app.repositories.base import BaseRepository


class AcademicLevelRepository(BaseRepository[AcademicLevel]):
    """Repository handling AcademicLevel database operations."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, AcademicLevel)

    def get_by_code(self, code: str) -> Optional[AcademicLevel]:
        """Retrieves an academic level by its unique code (e.g. 'LVL-1')."""
        stmt = select(AcademicLevel).where(AcademicLevel.code == code)
        return self.session.scalars(stmt).first()
