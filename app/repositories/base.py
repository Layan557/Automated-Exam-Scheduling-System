"""
Base Repository
===============
Generic repository providing common data access, transactional helpers, and record counting.
"""

from typing import Generic, List, Optional, Type, TypeVar
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.base import Base

T = TypeVar("T", bound=Base)


class BaseRepository(Generic[T]):
    """Base repository with common CRUD and querying operations."""

    def __init__(self, session: Session, model_cls: Type[T]) -> None:
        self.session = session
        self.model_cls = model_cls

    def add(self, entity: T) -> T:
        """Adds a single entity to the current session."""
        self.session.add(entity)
        return entity

    def add_all(self, entities: List[T]) -> List[T]:
        """Adds multiple entities to the current session."""
        self.session.add_all(entities)
        return entities

    def get_by_id(self, entity_id: any) -> Optional[T]:
        """Retrieves an entity by its primary key."""
        return self.session.get(self.model_cls, entity_id)

    def list_all(self) -> List[T]:
        """Returns all records for this entity."""
        stmt = select(self.model_cls)
        return list(self.session.scalars(stmt).all())

    def count(self) -> int:
        """Returns the total number of records in the table."""
        stmt = select(func.count()).select_from(self.model_cls)
        return int(self.session.scalar(stmt) or 0)

    def delete(self, entity: T) -> None:
        """Deletes a specific entity instance from the session."""
        self.session.delete(entity)

    def delete_by_id(self, entity_id: any) -> bool:
        """Finds and deletes an entity by its primary key. Returns True if deleted."""
        entity = self.get_by_id(entity_id)
        if entity is not None:
            self.session.delete(entity)
            return True
        return False
