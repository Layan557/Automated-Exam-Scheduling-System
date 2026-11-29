"""
Repositories Layer (Data Access Layer)
======================================
Provides repository interfaces and implementations for database persistence.
Isolates SQLAlchemy queries and transactions from UI and Scheduling domains.
"""

from app.repositories.base import BaseRepository
from app.repositories.academic_level_repo import AcademicLevelRepository
from app.repositories.exam_repo import ExamRepository
from app.repositories.student_repo import StudentRepository
from app.repositories.enrollment_repo import EnrollmentRepository
from app.repositories.room_repo import RoomRepository
from app.repositories.time_slot_repo import TimeSlotRepository
from app.repositories.proctor_repo import ProctorRepository
from app.repositories.benchmark_constraint_repo import BenchmarkConstraintRepository
from app.repositories.schedule_repo import ScheduleRepository
from app.repositories.user_repo import UserRepository

__all__ = [
    "BaseRepository",
    "AcademicLevelRepository",
    "ExamRepository",
    "StudentRepository",
    "EnrollmentRepository",
    "RoomRepository",
    "TimeSlotRepository",
    "ProctorRepository",
    "BenchmarkConstraintRepository",
    "ScheduleRepository",
    "UserRepository",
]
