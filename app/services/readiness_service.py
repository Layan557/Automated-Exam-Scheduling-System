"""
Data Readiness Validation Service
=================================
Performs comprehensive pre-scheduling audit of the scheduling database instance.
Verifies that all entity populations, relational foreign keys, duration boundaries,
and resource capacities meet strict operational prerequisites prior to CP-SAT solver invocation.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from app.scheduling.problem_instance import SchedulingProblemData
from app.services.scheduling_data_service import SchedulingDataService
from app.utils.logger import get_logger

logger = get_logger("app.services.readiness_service")


@dataclass
class DataReadinessResult:
    """Structured report of pre-scheduling data readiness validation."""
    is_ready: bool = False
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    counts: Dict[str, int] = field(default_factory=dict)

    @property
    def error_count(self) -> int:
        return len(self.errors)

    @property
    def warning_count(self) -> int:
        return len(self.warnings)

    def status_label(self) -> str:
        return "READY" if self.is_ready else "NOT READY"


class DataReadinessService:
    """Service auditing problem data readiness for CP-SAT solver execution."""

    def __init__(self, session: Optional[Session] = None) -> None:
        self.session = session

    def validate_database(self, session: Optional[Session] = None) -> DataReadinessResult:
        """Loads scheduling problem data from session and runs full validation."""
        active_session = session or self.session
        if active_session is None:
            raise ValueError("No active database session provided for validation.")
        
        data_svc = SchedulingDataService(active_session)
        problem_data = data_svc.load_problem_data()
        return self.validate_problem_data(problem_data)

    def validate_readiness(self, session: Optional[Session] = None) -> DataReadinessResult:
        """Convenience alias for validate_database."""
        return self.validate_database(session)

    def validate_problem_data(self, data: SchedulingProblemData) -> DataReadinessResult:
        """
        Audits a pure in-memory SchedulingProblemData container.
        Separates critical errors (which block solving) from operational warnings.
        """
        errors: List[str] = []
        warnings: List[str] = []

        counts = {
            "academic_levels": len(data.academic_levels),
            "exams": len(data.exams),
            "students": len(data.students),
            "enrollments": len(data.enrollments),
            "rooms": len(data.rooms),
            "time_slots": len(data.time_slots),
            "proctors": len(data.proctors),
            "proctor_availabilities": len(data.proctor_availabilities),
            "benchmark_constraints": len(data.benchmark_constraints),
        }

        # ---------------------------------------------------------------------
        # 1. Minimum Population Checks (Critical Errors)
        # ---------------------------------------------------------------------
        if len(data.exams) == 0:
            errors.append("No exams found in dataset. At least 1 exam is required.")
        if len(data.rooms) == 0:
            errors.append("No examination rooms found. At least 1 room is required.")
        if len(data.time_slots) == 0:
            errors.append("No time slots found. At least 1 time slot is required.")
        if len(data.proctors) == 0:
            errors.append("No proctors found in dataset. At least 1 proctor is required.")

        # ---------------------------------------------------------------------
        # 2. Time Slot & Duration Invariants
        # ---------------------------------------------------------------------
        max_slot_duration = 0
        for slot_id, slot in data.time_slots.items():
            if slot.duration_minutes <= 0:
                errors.append(f"TimeSlot {slot_id} has invalid duration {slot.duration_minutes}m (must be > 0).")
            if slot.duration_minutes > max_slot_duration:
                max_slot_duration = slot.duration_minutes

        # ---------------------------------------------------------------------
        # 3. Exam Invariants & Foreign Key Integrity
        # ---------------------------------------------------------------------
        max_room_capacity = max((r.capacity for r in data.rooms.values()), default=0)

        for exam_id, exam in data.exams.items():
            if exam.duration_minutes <= 0:
                errors.append(f"Exam {exam_id} ('{exam.course_code}') has non-positive duration ({exam.duration_minutes}m).")
            
            if max_slot_duration > 0 and exam.duration_minutes > max_slot_duration:
                errors.append(
                    f"Exam {exam_id} ('{exam.course_code}') duration ({exam.duration_minutes}m) exceeds "
                    f"longest time slot ({max_slot_duration}m)."
                )

            if exam.academic_level_id not in data.academic_levels:
                errors.append(
                    f"Exam {exam_id} ('{exam.course_code}') references non-existent academic level {exam.academic_level_id}."
                )

            if exam.student_count <= 0:
                warnings.append(f"Exam {exam_id} ('{exam.course_code}') has zero enrolled students.")

            if max_room_capacity > 0 and exam.student_count > max_room_capacity:
                warnings.append(
                    f"Exam {exam_id} ('{exam.course_code}') enrollment ({exam.student_count}) exceeds "
                    f"largest room capacity ({max_room_capacity})."
                )

        # ---------------------------------------------------------------------
        # 4. Room Invariants
        # ---------------------------------------------------------------------
        for room_id, room in data.rooms.items():
            if room.capacity <= 0:
                errors.append(f"Room {room_id} ('{room.room_code}') has invalid capacity {room.capacity} (must be > 0).")
            if room.penalty < 0:
                errors.append(f"Room {room_id} ('{room.room_code}') has negative penalty {room.penalty}.")

        # ---------------------------------------------------------------------
        # 5. Enrollment Foreign Key Integrity
        # ---------------------------------------------------------------------
        for en in data.enrollments:
            if en.exam_id not in data.exams:
                errors.append(f"Enrollment {en.id} references non-existent exam {en.exam_id}.")
            if en.student_id not in data.students:
                errors.append(f"Enrollment {en.id} references non-existent student {en.student_id}.")

        # ---------------------------------------------------------------------
        # 6. Proctor & Availability Invariants
        # ---------------------------------------------------------------------
        for p_id, p in data.proctors.items():
            if p.max_exams <= 0:
                errors.append(f"Proctor '{p_id}' has invalid max_exams {p.max_exams} (must be > 0).")

        for avail in data.proctor_availabilities:
            if avail.proctor_id not in data.proctors:
                errors.append(f"Proctor availability references non-existent proctor '{avail.proctor_id}'.")
            if avail.time_slot_id not in data.time_slots:
                errors.append(f"Proctor availability references non-existent time slot {avail.time_slot_id}.")

        # Check proctor coverage per slot
        for slot_id, slot in data.time_slots.items():
            avail_count = len(data.slot_available_proctors.get(slot_id, set()))
            if avail_count == 0 and len(data.proctors) > 0:
                warnings.append(f"TimeSlot {slot_id} ({slot.exam_date} {slot.start_time}) has 0 available proctors.")

        # ---------------------------------------------------------------------
        # 7. Benchmark Constraints Referential Integrity
        # ---------------------------------------------------------------------
        for c in data.benchmark_constraints:
            if c.exam_a_id not in data.exams:
                errors.append(f"Benchmark constraint {c.id} ({c.constraint_type}) references non-existent exam A {c.exam_a_id}.")
            if c.exam_b_id not in data.exams:
                errors.append(f"Benchmark constraint {c.id} ({c.constraint_type}) references non-existent exam B {c.exam_b_id}.")

        is_ready = len(errors) == 0

        logger.info(
            "Readiness validation complete: is_ready=%s, errors=%d, warnings=%d.",
            is_ready,
            len(errors),
            len(warnings),
        )

        return DataReadinessResult(
            is_ready=is_ready,
            errors=errors,
            warnings=warnings,
            counts=counts,
        )
