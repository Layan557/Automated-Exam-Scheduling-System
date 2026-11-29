"""
Proctor & Proctor Availability Service
======================================
Business operations and domain validation for examination proctors and their time-slot availability.
Manages supplemental faculty proctor records (not part of original ITC 2007 benchmark)
and enforces slot-specific availability matrices for Hard Constraint HC6.
"""

from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models.proctor import Proctor
from app.models.proctor_availability import ProctorAvailability
from app.models.time_slot import TimeSlot
from app.repositories.proctor_repo import ProctorRepository
from app.repositories.time_slot_repo import TimeSlotRepository
from app.services.exceptions import (
    EntityConflictError,
    EntityNotFoundError,
    ValidationError,
)


class ProctorService:
    """Service orchestrating Proctor and ProctorAvailability business operations."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = ProctorRepository(session)
        self.time_slot_repo = TimeSlotRepository(session)

    # -------------------------------------------------------------------------
    # Proctor Management (Task 6)
    # -------------------------------------------------------------------------

    def list_proctors(self, only_active: bool = False) -> List[Proctor]:
        """Lists all proctors, optionally filtered by active status."""
        if only_active:
            return self.repo.list_active()
        return self.repo.list_all()

    def get_proctor(self, proctor_id: Any) -> Optional[Proctor]:
        """Retrieves a proctor by unique string identifier."""
        pid = str(proctor_id).strip() if proctor_id is not None else ""
        return self.repo.get_by_id(pid)

    def create_proctor(
        self,
        proctor_id: str,
        proctor_name: str,
        max_exams: int = 10,
        is_active: bool = True,
    ) -> Proctor:
        """
        Creates a new proctor record.

        Validations:
            - proctor_id must be non-empty and unique
            - proctor_name must be non-empty
            - max_exams must be strictly positive (> 0)
        """
        cleaned_id = proctor_id.strip() if proctor_id else ""
        cleaned_name = proctor_name.strip() if proctor_name else ""

        if not cleaned_id:
            raise ValidationError("Proctor ID cannot be empty.", field="id")
        if not cleaned_name:
            raise ValidationError("Proctor name cannot be empty.", field="proctor_name")
        if max_exams <= 0:
            raise ValidationError(
                f"Maximum workload must be strictly positive (> 0), got {max_exams}.",
                field="max_exams",
            )

        if self.repo.get_by_id(cleaned_id):
            raise EntityConflictError(f"Proctor with ID '{cleaned_id}' already exists.")

        proctor = Proctor(
            id=cleaned_id,
            proctor_name=cleaned_name,
            max_exams=max_exams,
            is_active=is_active,
        )
        self.repo.add(proctor)
        self.session.flush()
        return proctor

    def update_proctor(
        self,
        proctor_id: str,
        proctor_name: Optional[str] = None,
        max_exams: Optional[int] = None,
        is_active: Optional[bool] = None,
    ) -> Proctor:
        """
        Updates an existing proctor's profile and workload limits.
        """
        proctor = self.get_proctor(proctor_id)
        if proctor is None:
            raise EntityNotFoundError("Proctor", proctor_id)

        if proctor_name is not None:
            cleaned_name = proctor_name.strip()
            if not cleaned_name:
                raise ValidationError("Proctor name cannot be empty.", field="proctor_name")
            proctor.proctor_name = cleaned_name

        if max_exams is not None:
            if max_exams <= 0:
                raise ValidationError(
                    f"Maximum workload must be strictly positive (> 0), got {max_exams}.",
                    field="max_exams",
                )
            proctor.max_exams = max_exams

        if is_active is not None:
            proctor.is_active = is_active

        self.session.flush()
        return proctor

    def delete_proctor(self, proctor_id: str) -> bool:
        """
        Deletes a proctor. Associated availabilities are cascaded by foreign key.
        """
        proctor = self.get_proctor(proctor_id)
        if proctor is None:
            raise EntityNotFoundError("Proctor", proctor_id)

        self.repo.delete(proctor)
        self.session.flush()
        return True

    # -------------------------------------------------------------------------
    # Proctor Availability Management (Task 7)
    # -------------------------------------------------------------------------

    def set_availability(
        self,
        proctor_id: Any,
        time_slot_id: int,
        available: bool = True,
    ) -> ProctorAvailability:
        """
        Sets or updates proctor availability for a specific time slot.

        Validations:
            - Proctor must exist
            - TimeSlot must exist
            - Enforces unique(proctor_id, time_slot_id) via upsert logic
        """
        cleaned_id = str(proctor_id).strip() if proctor_id is not None else ""
        proctor = self.get_proctor(cleaned_id)
        if proctor is None:
            raise ValidationError(
                f"Referenced proctor '{cleaned_id}' does not exist.", field="proctor_id"
            )

        slot = self.time_slot_repo.get_by_id(time_slot_id)
        if slot is None:
            raise ValidationError(
                f"Referenced time slot {time_slot_id} does not exist.", field="time_slot_id"
            )

        avail = self.repo.set_availability(cleaned_id, time_slot_id, available)
        self.session.flush()
        return avail

    def mark_available(self, proctor_id: Any, time_slot_id: int) -> ProctorAvailability:
        """Convenience method marking a proctor as available for a slot."""
        return self.set_availability(proctor_id, time_slot_id, available=True)

    def mark_unavailable(self, proctor_id: Any, time_slot_id: int) -> ProctorAvailability:
        """Convenience method marking a proctor as unavailable for a slot."""
        return self.set_availability(proctor_id, time_slot_id, available=False)

    def get_availability(self, proctor_id: Any, time_slot_id: int) -> Optional[bool]:
        """
        Returns boolean availability status for a proctor and slot, or None if unrecorded.
        """
        cleaned_id = str(proctor_id).strip() if proctor_id is not None else ""
        record = self.repo.get_availability(cleaned_id, time_slot_id)
        return record.available if record else None

    def list_availabilities_for_proctor(self, proctor_id: Any) -> List[ProctorAvailability]:
        """Lists all slot availability records for a single proctor."""
        cleaned_id = str(proctor_id).strip() if proctor_id is not None else ""
        if not self.get_proctor(cleaned_id):
            raise EntityNotFoundError("Proctor", cleaned_id)
        return self.repo.list_availabilities_for_proctor(cleaned_id)

    def list_available_proctors_for_slot(self, time_slot_id: int) -> List[Proctor]:
        """Retrieves all active proctors who are marked available for a specific time slot."""
        slot = self.time_slot_repo.get_by_id(time_slot_id)
        if slot is None:
            raise EntityNotFoundError("TimeSlot", time_slot_id)
        return self.repo.list_available_for_slot(time_slot_id)

    def list_available_slots_for_proctor(self, proctor_id: Any) -> List[TimeSlot]:
        """Retrieves all time slots where the proctor has declared availability."""
        cleaned_id = str(proctor_id).strip() if proctor_id is not None else ""
        if not self.get_proctor(cleaned_id):
            raise EntityNotFoundError("Proctor", cleaned_id)
        return self.repo.list_available_slots_for_proctor(cleaned_id)

    def batch_set_availability(
        self,
        proctor_id: Any,
        slot_availability_map: Dict[int, bool],
    ) -> int:
        """
        Sets availability status across multiple time slots in a single batch.
        Returns count of updated slots.
        """
        cleaned_id = str(proctor_id).strip() if proctor_id is not None else ""
        if not self.get_proctor(cleaned_id):
            raise EntityNotFoundError("Proctor", cleaned_id)

        count = 0
        for slot_id, is_avail in slot_availability_map.items():
            self.set_availability(cleaned_id, slot_id, is_avail)
            count += 1
        return count
