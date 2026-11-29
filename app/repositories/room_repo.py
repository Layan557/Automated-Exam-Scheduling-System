"""
Room Repository
===============
Data access methods for Room / Venue entities.
"""

from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.room import Room
from app.repositories.base import BaseRepository


class RoomRepository(BaseRepository[Room]):
    """Repository handling Room database operations."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, Room)

    def list_all(self) -> List[Room]:
        """Retrieves all rooms ordered by room_code."""
        stmt = select(Room).order_by(Room.room_code.asc())
        return list(self.session.scalars(stmt).all())

    def get_by_room_code(self, room_code: str) -> Optional[Room]:
        """Retrieves a room by its venue code (e.g. 'HALL-00')."""
        stmt = select(Room).where(Room.room_code == room_code)
        return self.session.scalars(stmt).first()

    def list_by_minimum_capacity(self, min_capacity: int) -> List[Room]:
        """Retrieves rooms meeting a minimum seating capacity."""
        stmt = select(Room).where(Room.capacity >= min_capacity).order_by(Room.capacity.asc())
        return list(self.session.scalars(stmt).all())
