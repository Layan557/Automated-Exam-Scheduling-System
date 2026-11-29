"""
Centralized Application Error Hierarchy
=======================================
University of Hail — Automated Exam Scheduling System
Week 12 Implementation

Defines a clean, unified domain exception hierarchy decoupling caller code (UI and CLI)
from low-level database, solver, or library-specific exceptions.
Supports separate human-readable presentation messages and technical diagnostic details.
"""

from typing import Any, Optional


class AppError(Exception):
    """
    Base exception for all domain and service operations in the exam scheduler.
    
    Attributes:
        message: Human-readable message suitable for UI display.
        technical_details: Low-level diagnostic details for logs and error traces.
    """
    def __init__(self, message: str, technical_details: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.technical_details = technical_details

    def __str__(self) -> str:
        if self.technical_details:
            return f"{self.message} (Details: {self.technical_details})"
        return self.message


# Backward-compatible alias for existing service layer calls
ServiceError = AppError


class ValidationError(AppError):
    """Raised when domain business rules or input constraints fail validation."""
    def __init__(self, message: str, field: str = "", technical_details: str = "") -> None:
        super().__init__(message, technical_details)
        self.field = field


class DatabaseError(AppError):
    """Raised when database connectivity, queries, or transactions fail."""
    def __init__(self, message: str, technical_details: str = "") -> None:
        super().__init__(message, technical_details)


class AuthenticationError(AppError):
    """Raised when authentication, credential verification, or session state fails."""
    def __init__(self, message: str, technical_details: str = "") -> None:
        super().__init__(message, technical_details)


class DatasetError(AppError):
    """Raised when dataset loading, parsing, reconciliation, or transformation fails."""
    def __init__(self, message: str, technical_details: str = "") -> None:
        super().__init__(message, technical_details)


class SchedulingError(AppError):
    """Raised when scheduling generation, solver execution, or model construction fails."""
    def __init__(self, message: str, technical_details: str = "") -> None:
        super().__init__(message, technical_details)


class ConfigurationError(AppError):
    """Raised when application configuration or environment settings are missing or invalid."""
    def __init__(self, message: str, technical_details: str = "") -> None:
        super().__init__(message, technical_details)


class EntityNotFoundError(AppError):
    """Raised when a requested entity does not exist in the database."""
    def __init__(self, entity_name: str, identifier: Any, technical_details: str = "") -> None:
        msg = f"{entity_name} with identifier '{identifier}' was not found."
        super().__init__(msg, technical_details)
        self.entity_name = entity_name
        self.identifier = identifier


class EntityConflictError(AppError):
    """Raised when an operation conflicts with existing entity unique constraints."""
    def __init__(self, message: str, technical_details: str = "") -> None:
        super().__init__(message, technical_details)


class DependencyConflictError(AppError):
    """Raised when deleting or modifying an entity that has active foreign key dependencies."""
    def __init__(self, message: str, technical_details: str = "") -> None:
        super().__init__(message, technical_details)
