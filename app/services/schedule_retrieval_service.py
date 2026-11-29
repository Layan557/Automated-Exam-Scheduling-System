"""
Schedule Retrieval Service
==========================
University of Hail — Automated Exam Scheduling System
Week 9 Implementation

Provides high-level retrieval and query operations for generated examination schedules,
eagerly hydrating assignment presentation DTOs with course, venue, period, and proctor metadata.
Supports historical run listing, latest schedule fetching, and timetable grouping.
"""

from datetime import date, time
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.models.schedule import ExamSchedule
from app.repositories.schedule_repo import ScheduleRepository
from app.scheduling.presentation import (
    ScheduleAssignmentPresentationDTO,
    ScheduleGrouper,
    ScheduleRunSummaryDTO,
)
from app.utils.logger import get_logger

logger = get_logger("app.services.schedule_retrieval_service")


class ScheduleRetrievalService:
    """Service providing query, retrieval, and grouping operations for exam schedules."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.schedule_repo = ScheduleRepository(session)

    def _to_summary_dto(self, schedule: ExamSchedule) -> ScheduleRunSummaryDTO:
        """Converts an ExamSchedule ORM entity to a clean ScheduleRunSummaryDTO."""
        created_str = (
            schedule.created_at.strftime("%Y-%m-%d %H:%M:%S")
            if schedule.created_at
            else ""
        )
        return ScheduleRunSummaryDTO(
            id=schedule.id,
            name=schedule.name,
            academic_year=schedule.academic_year,
            term=schedule.term,
            status=schedule.status,
            objective_score=schedule.objective_score,
            wall_time_seconds=schedule.wall_time_seconds,
            conflict_count=schedule.conflict_count,
            assignment_count=len(schedule.assignments) if schedule.assignments else 0,
            created_at=created_str,
            is_valid=schedule.is_valid,
            optimization_enabled=schedule.optimization_enabled,
            notes=schedule.notes,
        )

    def _to_presentation_dtos(
        self, schedule: ExamSchedule
    ) -> List[ScheduleAssignmentPresentationDTO]:
        """Converts eagerly-loaded ScheduleAssignment entities to presentation DTOs."""
        dtos: List[ScheduleAssignmentPresentationDTO] = []
        for a in schedule.assignments:
            exam = a.exam
            room = a.room
            slot = a.time_slot
            proctor = a.proctor

            level_code = "UNKNOWN"
            level_name = "Unknown"
            if exam and exam.academic_level:
                level_code = exam.academic_level.code
                level_name = exam.academic_level.name
            elif exam:
                level_code = f"LVL-{exam.academic_level_id}"
                level_name = f"Level {exam.academic_level_id}"

            dto = ScheduleAssignmentPresentationDTO(
                schedule_id=schedule.id,
                exam_id=a.exam_id,
                course_code=exam.course_code if exam else f"EXAM-{a.exam_id}",
                course_title=exam.title if exam else "",
                academic_level_code=level_code,
                academic_level_name=level_name,
                exam_date=slot.exam_date if slot else date.min,
                start_time=slot.start_time if slot else time.min,
                duration_minutes=slot.duration_minutes if slot else 0,
                room_id=a.room_id,
                room_code=room.room_code if room else f"ROOM-{a.room_id}",
                room_capacity=room.capacity if room else 0,
                student_count=exam.student_count if exam else 0,
                proctor_id=a.proctor_id,
                proctor_name=proctor.proctor_name if proctor else None,
            )
            dtos.append(dto)

        # Default chronological sort
        return ScheduleGrouper.sort_assignments(dtos, by="date_time")

    def get_schedule(self, schedule_id: int) -> Optional[ScheduleRunSummaryDTO]:
        """Retrieves summary metadata for a specific schedule run by ID."""
        schedule = self.schedule_repo.get_by_id(schedule_id)
        if schedule is None:
            return None
        return self._to_summary_dto(schedule)

    def get_schedule_with_assignments(
        self, schedule_id: int
    ) -> Optional[Tuple[ScheduleRunSummaryDTO, List[ScheduleAssignmentPresentationDTO]]]:
        """
        Retrieves a schedule run and all its assignments fully populated as presentation DTOs.
        """
        schedule = self.schedule_repo.get_schedule_with_assignments(schedule_id)
        if schedule is None:
            return None
        summary = self._to_summary_dto(schedule)
        assignments = self._to_presentation_dtos(schedule)
        return summary, assignments

    def get_latest_schedule(
        self,
    ) -> Optional[Tuple[ScheduleRunSummaryDTO, List[ScheduleAssignmentPresentationDTO]]]:
        """
        Retrieves the most recent schedule generation run and its assignments.
        """
        latest_header = self.schedule_repo.get_latest_schedule()
        if latest_header is None:
            return None
        return self.get_schedule_with_assignments(latest_header.id)

    def list_schedule_runs(self, limit: int = 50) -> List[ScheduleRunSummaryDTO]:
        """
        Lists recent schedule generation runs ordered chronologically descending.
        """
        records = self.schedule_repo.list_recent(limit=limit)
        return [self._to_summary_dto(r) for r in records]

    # Alias for API compatibility across UI and test modules
    list_recent_schedules = list_schedule_runs

    def delete_schedule(self, schedule_id: int) -> bool:
        """Deletes a schedule and cascades deletion to all assignments."""
        return self.schedule_repo.delete_schedule(schedule_id)

    # Convenience grouping pass-throughs
    @staticmethod
    def group_by_date(
        assignments: List[ScheduleAssignmentPresentationDTO],
    ) -> Dict[date, List[ScheduleAssignmentPresentationDTO]]:
        return ScheduleGrouper.group_by_date(assignments)

    @staticmethod
    def group_by_time_slot(
        assignments: List[ScheduleAssignmentPresentationDTO],
    ) -> Dict[Tuple[date, time], List[ScheduleAssignmentPresentationDTO]]:
        return ScheduleGrouper.group_by_time_slot(assignments)

    @staticmethod
    def group_by_academic_level(
        assignments: List[ScheduleAssignmentPresentationDTO],
    ) -> Dict[str, List[ScheduleAssignmentPresentationDTO]]:
        return ScheduleGrouper.group_by_academic_level(assignments)

    @staticmethod
    def group_by_room(
        assignments: List[ScheduleAssignmentPresentationDTO],
    ) -> Dict[str, List[ScheduleAssignmentPresentationDTO]]:
        return ScheduleGrouper.group_by_room(assignments)

    @staticmethod
    def group_by_proctor(
        assignments: List[ScheduleAssignmentPresentationDTO],
    ) -> Dict[str, List[ScheduleAssignmentPresentationDTO]]:
        return ScheduleGrouper.group_by_proctor(assignments)

    @staticmethod
    def sort_assignments(
        assignments: List[ScheduleAssignmentPresentationDTO],
        by: str = "date_time",
    ) -> List[ScheduleAssignmentPresentationDTO]:
        return ScheduleGrouper.sort_assignments(assignments, by=by)

