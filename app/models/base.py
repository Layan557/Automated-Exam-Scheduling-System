"""
Declarative Base for SQLAlchemy Models
======================================
Provides the unified declarative base class for all persistent domain entities.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy 2.0 ORM domain models."""
    pass
