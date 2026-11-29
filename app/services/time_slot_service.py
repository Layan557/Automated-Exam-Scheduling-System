"""
TimeSlot / Period Service
=========================
Business operations and domain validation for examination schedule periods.
Supports date, time, duration parsing, derived end-time calculations, and penalty validation.
"""

from datetime import date, datetime, time, timedelta
from typing import List, Optional, Union
from sqlalchemy.orm import Session

from app.models.time_slot import TimeSlot
from app.repositories.time_slot_repo import TimeSlotRepository
from app.services.exceptions import (
    DependencyConflictError,
    EntityNotFoundError,
    ValidationError,
)


class TimeSlotService:
    """Service orchestrating TimeSlot / examination period operations and business validation."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = TimeSlotRepository(session)

    @staticmethod
    def parse_date(date_val: Union[date, str]) -> date:
        """Parses a date object or ISO string (YYYY-MM-DD)."""
        if isinstance(date_val, date):
            return date_val
        if isinstance(date_val, str):
            try:
                return datetime.strptime(date_val.strip(), "%Y-%m-%d").date()
            except ValueError:
                raise ValidationError(
                    f"Invalid date format '{date_val}', expected YYYY-MM-DD.", field="exam_date"
                )
        raise ValidationError(f"Invalid date type '{type(date_val)}'.", field="exam_date")

    @staticmethod
    def parse_time(time_val: Union[time, str]) -> time:
        """Parses a time object or string (HH:MM or HH:MM:SS)."""
        if isinstance(time_val, time):
            return time_val
        if isinstance(time_val, str):
            raw = time_val.strip()
            for fmt in ("%H:%M:%S", "%H:%M"):
                try:
                    return datetime.strptime(raw, fmt).time()
                except ValueError:
                    pass
            raise ValidationError(
                f"Invalid time format '{time_val}', expected HH:MM or HH:MM:SS.", field="start_time"
            )
        raise ValidationError(f"Invalid time type '{type(time_val)}'.", field="start_time")

    @staticmethod
    def calculate_end_time(start_t: time, duration_minutes: int, exam_d: Optional[date] = None) -> time:
        """
        Derives the end time dynamically from start_time and duration.
        Eliminates duplicate stored values in the database.
        """
        base_d = exam_d or date(2000, 1, 1)
        dt = datetime.combine(base_d, start_t) + timedelta(minutes=duration_minutes)
        return dt.time()

    def list_time_slots(self, target_date: Optional[Union[date, str]] = None) -> List[TimeSlot]:
        """
        Lists time slots, optionally filtered by examination date.
        """
        if target_date is not None:
            parsed_d = self.parse_date(target_date)
            return self.repo.list_by_date(parsed_d)
        return self.repo.list_all()

    def get_time_slot(self, slot_id: int) -> Optional[TimeSlot]:
        """Retrieves a time slot by primary key."""
        return self.repo.get_by_id(slot_id)

    def create_time_slot(
        self,
        exam_date: Union[date, str],
        start_time: Union[time, str],
        duration_minutes: int,
        penalty: int = 0,
        slot_id: Optional[int] = None,
    ) -> TimeSlot:
        """
        Creates a new examination period.

        Validations:
            - exam_date must be a valid date
            - start_time must be a valid time
            - duration_minutes must be > 0
            - penalty must be >= 0
        """
        parsed_d = self.parse_date(exam_date)
        parsed_t = self.parse_time(start_time)

        if duration_minutes <= 0:
            raise ValidationError(
                f"TimeSlot duration must be strictly positive (> 0), got {duration_minutes}.",
                field="duration_minutes",
            )
        if penalty < 0:
            raise ValidationError(
                f"TimeSlot penalty must be non-negative (>= 0), got {penalty}.",
                field="penalty",
            )

        slot = TimeSlot(
            id=slot_id,
            exam_date=parsed_d,
            start_time=parsed_t,
            duration_minutes=duration_minutes,
            penalty=penalty,
        )
        self.repo.add(slot)
        self.session.flush()
        return slot

    def update_time_slot(
        self,
        slot_id: int,
        exam_date: Optional[Union[date, str]] = None,
        start_time: Optional[Union[time, str]] = None,
        duration_minutes: Optional[int] = None,
        penalty: Optional[int] = None,
    ) -> TimeSlot:
        """
        Updates an existing time slot with validation.
        """
        slot = self.get_time_slot(slot_id)
        if slot is None:
            raise EntityNotFoundError("TimeSlot", slot_id)

        if exam_date is not None:
            slot.exam_date = self.parse_date(exam_date)

        if start_time is not None:
            slot.start_time = self.parse_time(start_time)

        if duration_minutes is not None:
            if duration_minutes <= 0:
                raise ValidationError(
                    f"TimeSlot duration must be strictly positive (> 0), got {duration_minutes}.",
                    field="duration_minutes",
                )
            slot.duration_minutes = duration_minutes

        if penalty is not None:
            if penalty < 0:
                raise ValidationError(
                    f"TimeSlot penalty must be non-negative (>= 0), got {penalty}.",
                    field="penalty",
                )
            slot.penalty = penalty

        self.session.flush()
        return slot

    def delete_time_slot(self, slot_id: int) -> bool:
        """
        Deletes a time slot if no schedule assignments reference it.
        """
        slot = self.get_time_slot(slot_id)
        if slot is None:
            raise EntityNotFoundError("TimeSlot", slot_id)

        if len(slot.assignments) > 0:
            raise DependencyConflictError(
                f"Cannot delete TimeSlot {slot_id} because it has {len(slot.assignments)} active schedule assignment(s)."
            )

        self.repo.delete(slot)
        self.session.flush()
        return True
