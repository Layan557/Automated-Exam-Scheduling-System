"""
Schedule Repository
===================
Data access methods for ExamSchedule sessions and ScheduleAssignment allocations.
"""

from typing import List, Optional
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.exam import Exam
from app.models.schedule import ExamSchedule, ScheduleAssignment
from app.repositories.base import BaseRepository


class ScheduleRepository(BaseRepository[ExamSchedule]):
    """Repository handling ExamSchedule and ScheduleAssignment operations."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, ExamSchedule)

    def get_latest_schedule(self) -> Optional[ExamSchedule]:
        """Retrieves the most recently generated exam schedule session."""
        stmt = select(ExamSchedule).order_by(ExamSchedule.created_at.desc(), ExamSchedule.id.desc())
        return self.session.scalars(stmt).first()

    def get_schedule_with_assignments(self, schedule_id: int) -> Optional[ExamSchedule]:
        """Retrieves a schedule with all assignment lines eagerly loaded."""
        stmt = (
            select(ExamSchedule)
            .options(
                joinedload(ExamSchedule.assignments)
                .joinedload(ScheduleAssignment.exam)
                .joinedload(Exam.academic_level),
                joinedload(ExamSchedule.assignments).joinedload(ScheduleAssignment.room),
                joinedload(ExamSchedule.assignments).joinedload(ScheduleAssignment.time_slot),
                joinedload(ExamSchedule.assignments).joinedload(ScheduleAssignment.proctor),
            )
            .where(ExamSchedule.id == schedule_id)
        )
        return self.session.scalars(stmt).unique().first()

    def count_assignments(self, schedule_id: Optional[int] = None) -> int:
        """Returns assignment count for a specific schedule, or total assignments across all schedules."""
        stmt = select(func.count()).select_from(ScheduleAssignment)
        if schedule_id is not None:
            stmt = stmt.where(ScheduleAssignment.schedule_id == schedule_id)
        return int(self.session.scalar(stmt) or 0)

    def list_recent(self, limit: int = 50) -> List[ExamSchedule]:
        """Lists recent schedule generation runs, ordered chronologically descending."""
        stmt = (
            select(ExamSchedule)
            .order_by(ExamSchedule.created_at.desc(), ExamSchedule.id.desc())
            .limit(limit)
        )
        return list(self.session.scalars(stmt).all())

    def save_schedule_with_assignments(
        self, schedule: ExamSchedule, assignments: List[ScheduleAssignment]
    ) -> ExamSchedule:
        """
        Persists a schedule header and all associated assignment lines atomically.
        """
        self.session.add(schedule)
        self.session.flush()  # Populates schedule.id

        for assignment in assignments:
            assignment.schedule_id = schedule.id
            self.session.add(assignment)

        self.session.flush()
        return schedule

    def delete_schedule(self, schedule_id: int) -> bool:
        """Deletes a schedule and cascades deletion to all assignments."""
        schedule = self.get_by_id(schedule_id)
        if schedule is not None:
            self.session.delete(schedule)
            self.session.flush()
            return True
        return False
