"""
Domain Models Package
=====================
Exports all persistent SQLAlchemy 2.0 ORM models for the Automated Exam Scheduling System.
"""

from app.models.base import Base
from app.models.user import User
from app.models.academic_level import AcademicLevel
from app.models.exam import Exam
from app.models.student import Student
from app.models.enrollment import Enrollment
from app.models.room import Room
from app.models.time_slot import TimeSlot
from app.models.proctor import Proctor
from app.models.proctor_availability import ProctorAvailability
from app.models.benchmark_constraint import BenchmarkConstraint
from app.models.schedule import ExamSchedule, ScheduleAssignment

__all__ = [
    "Base",
    "User",
    "AcademicLevel",
    "Exam",
    "Student",
    "Enrollment",
    "Room",
    "TimeSlot",
    "Proctor",
    "ProctorAvailability",
    "BenchmarkConstraint",
    "ExamSchedule",
    "ScheduleAssignment",
]
