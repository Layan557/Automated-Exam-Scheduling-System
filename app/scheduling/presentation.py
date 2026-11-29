"""
Schedule Presentation and Timetable Grouping DTOs
=================================================
University of Hail — Automated Exam Scheduling System
Week 9 Implementation

Provides presentation-tier data transfer objects (DTOs) for structured timetable inspection,
administrative viewing, CSV exporting, and multi-dimensional grouping (by date, time slot,
academic cohort, room venue, and invigilating proctor).
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, time
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class ScheduleAssignmentPresentationDTO:
    """
    Export-ready and display-ready presentation model representing an exam assignment.
    
    Contains all joined metadata (course titles, venue codes, faculty names) ready for
    UI rendering or CSV export without additional database lookups.
    """
    schedule_id: int
    exam_id: int
    course_code: str
    course_title: str
    academic_level_code: str
    academic_level_name: str
    exam_date: date
    start_time: time
    duration_minutes: int
    room_id: int
    room_code: str
    room_capacity: int
    student_count: int
    proctor_id: Optional[str] = None
    proctor_name: Optional[str] = None

    @property
    def date_str(self) -> str:
        """Formatted ISO-8601 date string (YYYY-MM-DD)."""
        return self.exam_date.strftime("%Y-%m-%d")

    @property
    def start_time_str(self) -> str:
        """Formatted start time string (HH:MM)."""
        return self.start_time.strftime("%H:%M")

    @property
    def proctor_display(self) -> str:
        """Human-readable proctor label."""
        if self.proctor_name and self.proctor_id:
            return f"{self.proctor_name} ({self.proctor_id})"
        return self.proctor_name or self.proctor_id or "Unassigned"

    def to_dict(self) -> Dict[str, Any]:
        """Converts to dictionary for tabular/DataFrame display or serialization."""
        return {
            "schedule_id": self.schedule_id,
            "exam_id": self.exam_id,
            "course_code": self.course_code,
            "course_title": self.course_title,
            "academic_level": self.academic_level_code,
            "exam_date": self.date_str,
            "start_time": self.start_time_str,
            "duration": self.duration_minutes,
            "room": self.room_code,
            "room_capacity": self.room_capacity,
            "student_count": self.student_count,
            "proctor": self.proctor_display,
        }


@dataclass
class ScheduleRunSummaryDTO:
    """High-level summary of a historical or active schedule generation run."""
    id: int
    name: str
    academic_year: str
    term: str
    status: str
    objective_score: Optional[float]
    wall_time_seconds: float
    conflict_count: int
    assignment_count: int
    created_at: str
    is_valid: bool = True
    optimization_enabled: bool = True
    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "academic_year": self.academic_year,
            "term": self.term,
            "status": self.status,
            "objective_score": self.objective_score,
            "wall_time_seconds": self.wall_time_seconds,
            "conflict_count": self.conflict_count,
            "assignment_count": self.assignment_count,
            "created_at": self.created_at,
            "is_valid": self.is_valid,
            "optimization_enabled": self.optimization_enabled,
            "notes": self.notes,
        }


class ScheduleGrouper:
    """
    Utility providing multi-dimensional grouping and sorting operations on schedule assignments.
    Facilitates calendar grids, venue timetables, cohort views, and proctor duty sheets.
    """

    @staticmethod
    def group_by_date(
        assignments: List[ScheduleAssignmentPresentationDTO],
    ) -> Dict[date, List[ScheduleAssignmentPresentationDTO]]:
        """Groups assignments by examination calendar date."""
        grouped: Dict[date, List[ScheduleAssignmentPresentationDTO]] = defaultdict(list)
        for a in sorted(assignments, key=lambda x: (x.exam_date, x.start_time, x.room_code)):
            grouped[a.exam_date].append(a)
        return dict(grouped)

    @staticmethod
    def group_by_time_slot(
        assignments: List[ScheduleAssignmentPresentationDTO],
    ) -> Dict[Tuple[date, time], List[ScheduleAssignmentPresentationDTO]]:
        """Groups assignments by (exam_date, start_time) period tuples."""
        grouped: Dict[Tuple[date, time], List[ScheduleAssignmentPresentationDTO]] = defaultdict(list)
        for a in sorted(assignments, key=lambda x: (x.exam_date, x.start_time, x.room_code)):
            grouped[(a.exam_date, a.start_time)].append(a)
        return dict(grouped)

    @staticmethod
    def group_by_academic_level(
        assignments: List[ScheduleAssignmentPresentationDTO],
    ) -> Dict[str, List[ScheduleAssignmentPresentationDTO]]:
        """Groups assignments by academic cohort code (e.g., 'LVL-1')."""
        grouped: Dict[str, List[ScheduleAssignmentPresentationDTO]] = defaultdict(list)
        for a in sorted(assignments, key=lambda x: (x.academic_level_code, x.exam_date, x.start_time)):
            grouped[a.academic_level_code].append(a)
        return dict(grouped)

    @staticmethod
    def group_by_room(
        assignments: List[ScheduleAssignmentPresentationDTO],
    ) -> Dict[str, List[ScheduleAssignmentPresentationDTO]]:
        """Groups assignments by examination venue / room code."""
        grouped: Dict[str, List[ScheduleAssignmentPresentationDTO]] = defaultdict(list)
        for a in sorted(assignments, key=lambda x: (x.room_code, x.exam_date, x.start_time)):
            grouped[a.room_code].append(a)
        return dict(grouped)

    @staticmethod
    def group_by_proctor(
        assignments: List[ScheduleAssignmentPresentationDTO],
    ) -> Dict[str, List[ScheduleAssignmentPresentationDTO]]:
        """Groups assignments by proctor ID (or 'UNASSIGNED')."""
        grouped: Dict[str, List[ScheduleAssignmentPresentationDTO]] = defaultdict(list)
        for a in sorted(assignments, key=lambda x: (x.proctor_id or "UNASSIGNED", x.exam_date, x.start_time)):
            grouped[a.proctor_id or "UNASSIGNED"].append(a)
        return dict(grouped)

    @staticmethod
    def sort_assignments(
        assignments: List[ScheduleAssignmentPresentationDTO],
        by: str = "date_time",
    ) -> List[ScheduleAssignmentPresentationDTO]:
        """
        Sorts assignments by the chosen criterion:
          - 'date_time': (exam_date, start_time, room_code)
          - 'course': (course_code, exam_date)
          - 'academic_level': (academic_level_code, exam_date, start_time)
          - 'room': (room_code, exam_date, start_time)
          - 'proctor': (proctor_name or '', exam_date, start_time)
        """
        if by == "course":
            return sorted(assignments, key=lambda x: (x.course_code, x.exam_date, x.start_time))
        elif by == "academic_level":
            return sorted(assignments, key=lambda x: (x.academic_level_code, x.exam_date, x.start_time))
        elif by == "room":
            return sorted(assignments, key=lambda x: (x.room_code, x.exam_date, x.start_time))
        elif by == "proctor":
            return sorted(assignments, key=lambda x: (x.proctor_name or "", x.exam_date, x.start_time))
        else:  # default 'date_time'
            return sorted(assignments, key=lambda x: (x.exam_date, x.start_time, x.room_code))

