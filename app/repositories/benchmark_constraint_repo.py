"""
Benchmark Constraint Repository
==============================
Data access methods for native ITC-2007 benchmark constraints.
"""

from typing import List
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.benchmark_constraint import BenchmarkConstraint
from app.repositories.base import BaseRepository


class BenchmarkConstraintRepository(BaseRepository[BenchmarkConstraint]):
    """Repository handling BenchmarkConstraint database operations."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, BenchmarkConstraint)

    def list_by_type(self, constraint_type: str) -> List[BenchmarkConstraint]:
        """Retrieves constraints matching a specific type (e.g. 'AFTER', 'EXCLUSION')."""
        stmt = select(BenchmarkConstraint).where(BenchmarkConstraint.constraint_type == constraint_type)
        return list(self.session.scalars(stmt).all())
