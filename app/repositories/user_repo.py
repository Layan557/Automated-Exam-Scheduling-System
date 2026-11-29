"""
User Repository
===============
Data access operations for User accounts, authentication lookups, and administrative roles.
"""

from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """Repository handling User persistence and authentication queries."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, User)

    def get_by_username(self, username: str) -> Optional[User]:
        """Retrieves a user by unique username (case-insensitive lookup)."""
        cleaned = username.strip().lower()
        stmt = select(User).where(User.username.ilike(cleaned))
        return self.session.scalars(stmt).first()

    def get_by_email(self, email: str) -> Optional[User]:
        """Retrieves a user by unique email (case-insensitive lookup)."""
        cleaned = email.strip().lower()
        stmt = select(User).where(User.email.ilike(cleaned))
        return self.session.scalars(stmt).first()

    def list_active(self) -> List[User]:
        """Returns all active user accounts."""
        stmt = select(User).where(User.is_active.is_(True)).order_by(User.username.asc())
        return list(self.session.scalars(stmt).all())

    def list_by_role(self, role: str) -> List[User]:
        """Returns all users assigned to a specific role."""
        stmt = select(User).where(User.role == role.strip().upper()).order_by(User.username.asc())
        return list(self.session.scalars(stmt).all())

