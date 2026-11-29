"""
Authentication and User Management Service
==========================================
University of Hail — Automated Exam Scheduling System
Week 10 Implementation

Provides secure user authentication, salted bcrypt password hashing, session validation,
and role authorization (ADMIN vs ASSISTANT).
"""

from dataclasses import dataclass
import hashlib
import hmac
import os
import re
from typing import List, Optional
from sqlalchemy.orm import Session

try:
    import bcrypt
    _BCRYPT_AVAILABLE = True
except ImportError:
    bcrypt = None
    _BCRYPT_AVAILABLE = False

from app.models.user import User
from app.repositories.user_repo import UserRepository
from app.services.exceptions import (
    EntityConflictError,
    EntityNotFoundError,
    ValidationError,
)
from app.utils.logger import get_logger

logger = get_logger("app.services.auth_service")


class UserRole:
    """Standardized user roles for the Examination Scheduling System."""
    ADMIN = "ADMIN"            # Head of Examination Committee / Full system administrator
    ASSISTANT = "ASSISTANT"    # Examination Committee Assistant / Operator
    ALL_ROLES = (ADMIN, ASSISTANT)


@dataclass(frozen=True)
class UserDTO:
    """Decoupled data transfer object representing an authenticated user account."""
    id: int
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool

    @property
    def is_admin(self) -> bool:
        """Indicates whether this user has administrative authority."""
        return self.role.upper() == UserRole.ADMIN

    @property
    def is_assistant(self) -> bool:
        """Indicates whether this user is an assistant."""
        return self.role.upper() == UserRole.ASSISTANT


class AuthService:
    """Service handling password cryptography, user authentication, and profile administration."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = UserRepository(session)

    # -------------------------------------------------------------------------
    # Cryptographic Password Hashing & Verification
    # -------------------------------------------------------------------------

    @classmethod
    def hash_password(cls, plain_password: str) -> str:
        """
        Hashes a plaintext password using salted bcrypt (or PBKDF2-HMAC-SHA256 fallback).
        Never stores or logs plaintext passwords.
        """
        if not plain_password:
            raise ValidationError("Password cannot be empty.", field="password")

        raw_bytes = plain_password.encode("utf-8")
        if _BCRYPT_AVAILABLE:
            salt = bcrypt.gensalt(rounds=12)
            hashed = bcrypt.hashpw(raw_bytes, salt)
            return hashed.decode("utf-8")
        else:
            # Fallback to standard library PBKDF2-HMAC-SHA256
            salt = os.urandom(16)
            dk = hashlib.pbkdf2_hmac("sha256", raw_bytes, salt, 100_000)
            return f"pbkdf2:sha256:100000${salt.hex()}${dk.hex()}"

    @classmethod
    def verify_password(cls, plain_password: str, hashed_password: str) -> bool:
        """
        Securely verifies a plaintext password against a stored cryptographic hash.
        Resistant to timing attacks.
        """
        if not plain_password or not hashed_password:
            return False

        try:
            raw_bytes = plain_password.encode("utf-8")
            hash_bytes = hashed_password.encode("utf-8")

            if hashed_password.startswith("$2b$") or hashed_password.startswith("$2a$"):
                if _BCRYPT_AVAILABLE:
                    return bcrypt.checkpw(raw_bytes, hash_bytes)
                return False

            if hashed_password.startswith("pbkdf2:sha256:"):
                parts = hashed_password.split("$")
                if len(parts) == 3:
                    salt = bytes.fromhex(parts[1])
                    expected_dk = bytes.fromhex(parts[2])
                    actual_dk = hashlib.pbkdf2_hmac("sha256", raw_bytes, salt, 100_000)
                    return hmac.compare_digest(actual_dk, expected_dk)

            return False
        except Exception as exc:
            logger.warning("Error during password verification: %s", exc)
            return False

    # -------------------------------------------------------------------------
    # Authentication Operations
    # -------------------------------------------------------------------------

    def authenticate(self, username: str, password: str) -> Optional[UserDTO]:
        """
        Authenticates user credentials.
        Returns UserDTO on success, or None on failure (avoids user enumeration).
        """
        if not username or not password:
            return None

        cleaned_username = username.strip().lower()
        user = self.repo.get_by_username(cleaned_username)

        # Constant-time dummy verification if user doesn't exist to prevent timing oracle
        if user is None:
            # Dummy hash to consume equivalent time
            self.verify_password("dummy_password", "$2b$12$e8YkY9vJ5vQ9rC8.w1gCve1hWcE7nJk/3LhU6VvYd5vJ8xG/2wS8G")
            return None

        if not user.is_active:
            logger.warning("Authentication failed: User '%s' is marked inactive.", cleaned_username)
            return None

        if not self.verify_password(password, user.hashed_password):
            logger.warning("Authentication failed: Invalid credentials for user '%s'.", cleaned_username)
            return None

        logger.info("User '%s' (role: %s) authenticated successfully.", user.username, user.role)
        return self._to_dto(user)

    # -------------------------------------------------------------------------
    # User Profile Administration
    # -------------------------------------------------------------------------

    def create_user(
        self,
        username: str,
        email: str,
        password: str,
        full_name: str,
        role: str = UserRole.ADMIN,
        is_active: bool = True,
    ) -> UserDTO:
        """
        Creates a new authorized system user account.
        
        Validations:
            - username: 3-32 alphanumeric characters / underscores / hyphens
            - email: valid email address
            - password: minimum 6 characters
            - full_name: non-empty
            - role: 'ADMIN' or 'ASSISTANT'
            - username and email must be unique
        """
        cleaned_user = username.strip().lower() if username else ""
        cleaned_email = email.strip().lower() if email else ""
        cleaned_name = full_name.strip() if full_name else ""
        norm_role = role.strip().upper() if role else UserRole.ASSISTANT

        if not re.match(r"^[a-zA-Z0-9_\-\.]{3,32}$", cleaned_user):
            raise ValidationError(
                "Username must be 3-32 characters long and contain only letters, numbers, hyphens, or underscores.",
                field="username",
            )

        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", cleaned_email):
            raise ValidationError("A valid email address is required.", field="email")

        if len(password) < 6:
            raise ValidationError("Password must be at least 6 characters long.", field="password")

        if not cleaned_name:
            raise ValidationError("Full name cannot be empty.", field="full_name")

        if norm_role not in UserRole.ALL_ROLES:
            norm_role = UserRole.ADMIN if "ADMIN" in norm_role else UserRole.ASSISTANT

        # Check unique constraints
        if self.repo.get_by_username(cleaned_user):
            raise EntityConflictError(f"Username '{cleaned_user}' is already registered.")

        if self.repo.get_by_email(cleaned_email):
            raise EntityConflictError(f"Email '{cleaned_email}' is already registered.")

        hashed = self.hash_password(password)

        user = User(
            username=cleaned_user,
            email=cleaned_email,
            hashed_password=hashed,
            full_name=cleaned_name,
            role=norm_role,
            is_active=is_active,
        )
        self.repo.add(user)
        self.session.flush()
        logger.info("Created user '%s' with role %s.", user.username, user.role)
        return self._to_dto(user)

    def get_user_by_id(self, user_id: int) -> Optional[UserDTO]:
        """Retrieves user DTO by user ID."""
        user = self.repo.get_by_id(user_id)
        return self._to_dto(user) if user else None

    def get_user_by_username(self, username: str) -> Optional[UserDTO]:
        """Retrieves user DTO by username."""
        user = self.repo.get_by_username(username)
        return self._to_dto(user) if user else None

    def list_users(self) -> List[UserDTO]:
        """Lists all registered system users."""
        users = self.repo.list_all()
        return [self._to_dto(u) for u in sorted(users, key=lambda x: x.username)]

    def update_user(
        self,
        user_id: int,
        full_name: Optional[str] = None,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> UserDTO:
        """Updates user profile attributes."""
        user = self.repo.get_by_id(user_id)
        if user is None:
            raise EntityNotFoundError("User", user_id)

        if full_name is not None:
            cleaned = full_name.strip()
            if not cleaned:
                raise ValidationError("Full name cannot be empty.", field="full_name")
            user.full_name = cleaned

        if role is not None:
            norm_role = role.strip().upper()
            if norm_role not in UserRole.ALL_ROLES:
                raise ValidationError(f"Invalid role '{role}'. Allowed: {UserRole.ALL_ROLES}", field="role")
            user.role = norm_role

        if is_active is not None:
            user.is_active = is_active

        self.session.flush()
        return self._to_dto(user)

    def change_password(self, user_id: int, current_pass: str, new_pass: str) -> bool:
        """Verifies current password and updates to a new hashed password."""
        user = self.repo.get_by_id(user_id)
        if user is None:
            raise EntityNotFoundError("User", user_id)

        if not self.verify_password(current_pass, user.hashed_password):
            raise ValidationError("Current password does not match.", field="current_password")

        if len(new_pass) < 6:
            raise ValidationError("New password must be at least 6 characters long.", field="new_password")

        user.hashed_password = self.hash_password(new_pass)
        self.session.flush()
        return True

    def delete_user(self, user_id: int) -> bool:
        """Deletes a user account."""
        user = self.repo.get_by_id(user_id)
        if user is None:
            raise EntityNotFoundError("User", user_id)

        self.repo.delete(user)
        self.session.flush()
        return True

    @staticmethod
    def _to_dto(user: User) -> UserDTO:
        """Converts an internal User SQLAlchemy entity to a clean UserDTO."""
        return UserDTO(
            id=user.id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
        )

