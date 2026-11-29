"""
Services Layer (Application Workflow)
=====================================
Orchestrates business workflows, domain validations, solver data assembly,
schedule generation, retrieval, and tabular export.
Coordinates between:
- Repositories (data persistence)
- Scheduling Engine (OR-Tools CP-SAT execution)
- Pre-scheduling Data Readiness Validation & Diagnostics
- Schedule History & Reporting
- Streamlit Administrative UI
"""

from app.services.academic_level_service import AcademicLevelService
from app.services.course_service import CourseService, ExamService
from app.services.room_service import RoomService
from app.services.time_slot_service import TimeSlotService
from app.services.proctor_service import ProctorService
from app.services.student_service import StudentService
from app.services.enrollment_service import EnrollmentService
from app.services.scheduling_data_service import SchedulingDataService
from app.services.readiness_service import DataReadinessService, DataReadinessResult
from app.scheduling.diagnostics import (
    IssueCategory,
    IssueSeverity,
    PreSolveDiagnostics,
    SchedulingIssue,
)
from app.scheduling.presentation import (
    ScheduleAssignmentPresentationDTO,
    ScheduleGrouper,
    ScheduleRunSummaryDTO,
)
from app.services.schedule_generation_service import (
    ScheduleGenerationConfig,
    ScheduleGenerationResult,
    ScheduleGenerationService,
    SchedulingService,
)
from app.services.schedule_retrieval_service import ScheduleRetrievalService
from app.services.schedule_export_service import ScheduleExportService
from app.services.auth_service import AuthService, UserDTO, UserRole
from app.services.exceptions import (
    AppError,
    AuthenticationError,
    ConfigurationError,
    DatabaseError,
    DatasetError,
    DependencyConflictError,
    EntityConflictError,
    EntityNotFoundError,
    SchedulingError,
    ServiceError,
    ValidationError,
)

__all__ = [
    "AcademicLevelService",
    "CourseService",
    "ExamService",
    "RoomService",
    "TimeSlotService",
    "ProctorService",
    "StudentService",
    "EnrollmentService",
    "SchedulingDataService",
    "DataReadinessService",
    "DataReadinessResult",
    "SchedulingIssue",
    "IssueCategory",
    "IssueSeverity",
    "PreSolveDiagnostics",
    "ScheduleAssignmentPresentationDTO",
    "ScheduleRunSummaryDTO",
    "ScheduleGrouper",
    "ScheduleGenerationConfig",
    "ScheduleGenerationResult",
    "ScheduleGenerationService",
    "SchedulingService",
    "ScheduleRetrievalService",
    "ScheduleExportService",
    "AuthService",
    "UserDTO",
    "UserRole",
    "AppError",
    "AuthenticationError",
    "ConfigurationError",
    "DatabaseError",
    "DatasetError",
    "DependencyConflictError",
    "EntityConflictError",
    "EntityNotFoundError",
    "SchedulingError",
    "ServiceError",
    "ValidationError",
]
