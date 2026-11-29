"""
Scheduling Problem Data Model (DTO)
===================================
Solver-ready, pure in-memory problem representation independent of database sessions and ORM state.
Carries all entity snapshots, precomputed conflict graphs, and availability matrices
so the constraint solver can execute autonomously without querying MySQL during search.
"""

from dataclasses import dataclass, field
from datetime import date, time
from typing import Dict, List, Optional, Set, Tuple


@dataclass(frozen=True)
class AcademicLevelDTO:
    """Snapshot of an academic progression cohort."""
    id: int
    code: str
    name: str
    year_number: int


@dataclass(frozen=True)
class ExamDTO:
    """Snapshot of a course examination entity."""
    id: int
    course_code: str
    title: str
    duration_minutes: int
    student_count: int
    academic_level_id: int


@dataclass(frozen=True)
class StudentDTO:
    """Snapshot of an individual student entity."""
    id: int
    student_number: str
    student_name: str


@dataclass(frozen=True)
class EnrollmentDTO:
    """Snapshot of a student-to-exam enrollment record."""
    id: int
    exam_id: int
    student_id: int


@dataclass(frozen=True)
class RoomDTO:
    """Snapshot of an examination venue."""
    id: int
    room_code: str
    capacity: int
    penalty: int = 0


@dataclass(frozen=True)
class TimeSlotDTO:
    """Snapshot of an examination time slot / period."""
    id: int
    exam_date: date
    start_time: time
    duration_minutes: int
    penalty: int = 0
    end_time: Optional[time] = None


@dataclass(frozen=True)
class ProctorDTO:
    """Snapshot of a faculty examination proctor."""
    id: str
    proctor_name: str
    max_exams: int = 10
    is_active: bool = True


@dataclass(frozen=True)
class ProctorAvailabilityDTO:
    """Snapshot of proctor availability status for a time slot."""
    proctor_id: str
    time_slot_id: int
    available: bool = True


@dataclass(frozen=True)
class BenchmarkConstraintDTO:
    """Snapshot of an institutional / benchmark constraint."""
    id: int
    constraint_type: str
    exam_a_id: int
    exam_b_id: Optional[int] = None
    raw_line: str = ""


@dataclass
class SchedulingProblemData:
    """
    Self-contained problem instance ready for constraint programming consumption.
    Includes both raw DTO entity maps and pre-indexed graphs for fast constraint lookup.
    """
    # Entity collections (keyed by ID)
    academic_levels: Dict[int, AcademicLevelDTO] = field(default_factory=dict)
    exams: Dict[int, ExamDTO] = field(default_factory=dict)
    students: Dict[int, StudentDTO] = field(default_factory=dict)
    enrollments: List[EnrollmentDTO] = field(default_factory=list)
    rooms: Dict[int, RoomDTO] = field(default_factory=dict)
    time_slots: Dict[int, TimeSlotDTO] = field(default_factory=dict)
    proctors: Dict[str, ProctorDTO] = field(default_factory=dict)
    proctor_availabilities: List[ProctorAvailabilityDTO] = field(default_factory=list)
    benchmark_constraints: List[BenchmarkConstraintDTO] = field(default_factory=list)

    # Precomputed conflict & relationship structures
    exam_students: Dict[int, Set[int]] = field(default_factory=dict)
    student_exams: Dict[int, Set[int]] = field(default_factory=dict)
    conflict_matrix: Dict[Tuple[int, int], int] = field(default_factory=dict)
    academic_level_exams: Dict[int, Set[int]] = field(default_factory=dict)
    proctor_available_slots: Dict[str, Set[int]] = field(default_factory=dict)
    slot_available_proctors: Dict[int, Set[str]] = field(default_factory=dict)

    # Pre-sorted constraint subsets
    coincidence_constraints: List[Tuple[int, int]] = field(default_factory=list)
    exclusion_constraints: List[Tuple[int, int]] = field(default_factory=list)
    after_constraints: List[Tuple[int, int]] = field(default_factory=list)
    room_exclusive_exams: Set[int] = field(default_factory=set)

    def has_student_conflict(self, exam_a_id: int, exam_b_id: int) -> bool:
        """Returns True if exam_a and exam_b share at least one enrolled student."""
        pair = (min(exam_a_id, exam_b_id), max(exam_a_id, exam_b_id))
        return self.conflict_matrix.get(pair, 0) > 0

    def student_conflict_count(self, exam_a_id: int, exam_b_id: int) -> int:
        """Returns the number of common students between exam_a and exam_b."""
        pair = (min(exam_a_id, exam_b_id), max(exam_a_id, exam_b_id))
        return self.conflict_matrix.get(pair, 0)

    def is_proctor_available(self, proctor_id: str, slot_id: int) -> bool:
        """Returns True if the proctor is marked available for the time slot."""
        return slot_id in self.proctor_available_slots.get(proctor_id, set())

    def get_room_exclusive_exams(self) -> Set[int]:
        """Returns the set of exam IDs that require exclusive room occupancy."""
        exclusive = set(self.room_exclusive_exams)
        c_list = self.benchmark_constraints.values() if isinstance(self.benchmark_constraints, dict) else self.benchmark_constraints
        for c in c_list:
            if "ROOM_EXCLUSIVE" in c.constraint_type.upper():
                exclusive.add(c.exam_a_id)
        return exclusive

    def get_chronological_slot_ranks(self) -> Dict[int, int]:
        """
        Returns a mapping from time_slot_id to its chronological rank (0, 1, ...).
        Uses (exam_date, start_time, id) to establish strict chronological ordering.
        """
        sorted_slots = sorted(
            self.time_slots.values(),
            key=lambda s: (s.exam_date, s.start_time, s.id)
        )
        return {s.id: rank for rank, s in enumerate(sorted_slots)}

    def summary(self) -> Dict[str, int]:
        """Provides high-level counts for all loaded scheduling entities."""
        return {
            "academic_levels": len(self.academic_levels),
            "exams": len(self.exams),
            "students": len(self.students),
            "enrollments": len(self.enrollments),
            "rooms": len(self.rooms),
            "time_slots": len(self.time_slots),
            "proctors": len(self.proctors),
            "proctor_availabilities": len(self.proctor_availabilities),
            "benchmark_constraints": len(self.benchmark_constraints),
            "student_conflicts_pairs": len(self.conflict_matrix),
        }
