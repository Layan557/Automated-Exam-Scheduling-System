"""
Room / Venue Service
====================
Business operations and domain validation for examination venues, halls, and classrooms.
Enforces capacity constraints, penalty validation, and referential integrity protection.
"""

from typing import List, Optional
from sqlalchemy.orm import Session

from app.models.room import Room
from app.repositories.room_repo import RoomRepository
from app.services.exceptions import (
    DependencyConflictError,
    EntityConflictError,
    EntityNotFoundError,
    ValidationError,
)


class RoomService:
    """Service orchestrating examination Room / Venue operations and business validation."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = RoomRepository(session)

    def list_rooms(self, min_capacity: Optional[int] = None) -> List[Room]:
        """
        Lists rooms, optionally filtered by minimum seating capacity.
        """
        if min_capacity is not None:
            return self.repo.list_by_minimum_capacity(min_capacity)
        return self.repo.list_all()

    def get_room(self, room_id: int) -> Optional[Room]:
        """Retrieves a room by primary key."""
        return self.repo.get_by_id(room_id)

    def get_by_room_code(self, room_code: str) -> Optional[Room]:
        """Retrieves a room by venue code (e.g. 'HALL-00')."""
        return self.repo.get_by_room_code(room_code.strip())

    def create_room(
        self,
        room_code: str,
        capacity: int,
        penalty: int = 0,
        room_id: Optional[int] = None,
    ) -> Room:
        """
        Creates a new examination room.

        Validations:
            - room_code must be non-empty and unique
            - capacity must be > 0
            - penalty must be >= 0
        """
        cleaned_code = room_code.strip() if room_code else ""

        if not cleaned_code:
            raise ValidationError("Room code cannot be empty.", field="room_code")
        if capacity <= 0:
            raise ValidationError(
                f"Room capacity must be strictly positive (> 0), got {capacity}.",
                field="capacity",
            )
        if penalty < 0:
            raise ValidationError(
                f"Room penalty must be non-negative (>= 0), got {penalty}.",
                field="penalty",
            )

        if self.repo.get_by_room_code(cleaned_code):
            raise EntityConflictError(f"Room with venue code '{cleaned_code}' already exists.")

        room = Room(
            id=room_id,
            room_code=cleaned_code,
            capacity=capacity,
            penalty=penalty,
        )
        self.repo.add(room)
        self.session.flush()
        return room

    def update_room(
        self,
        room_id: int,
        room_code: Optional[str] = None,
        capacity: Optional[int] = None,
        penalty: Optional[int] = None,
    ) -> Room:
        """
        Updates an existing room with validation.
        """
        room = self.get_room(room_id)
        if room is None:
            raise EntityNotFoundError("Room", room_id)

        if room_code is not None:
            cleaned_code = room_code.strip()
            if not cleaned_code:
                raise ValidationError("Room code cannot be empty.", field="room_code")
            existing = self.repo.get_by_room_code(cleaned_code)
            if existing and existing.id != room_id:
                raise EntityConflictError(f"Room code '{cleaned_code}' is already in use.")
            room.room_code = cleaned_code

        if capacity is not None:
            if capacity <= 0:
                raise ValidationError(
                    f"Room capacity must be strictly positive (> 0), got {capacity}.",
                    field="capacity",
                )
            room.capacity = capacity

        if penalty is not None:
            if penalty < 0:
                raise ValidationError(
                    f"Room penalty must be non-negative (>= 0), got {penalty}.",
                    field="penalty",
                )
            room.penalty = penalty

        self.session.flush()
        return room

    def delete_room(self, room_id: int) -> bool:
        """
        Deletes a room if no schedule assignments reference it.
        """
        room = self.get_room(room_id)
        if room is None:
            raise EntityNotFoundError("Room", room_id)

        if len(room.assignments) > 0:
            raise DependencyConflictError(
                f"Cannot delete Room '{room.room_code}' because it has {len(room.assignments)} active schedule assignment(s)."
            )

        self.repo.delete(room)
        self.session.flush()
        return True
