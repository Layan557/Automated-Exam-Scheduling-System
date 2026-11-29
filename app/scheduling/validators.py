"""
Post-Solution Hard Constraint Validation
========================================
University of Hail — Automated Exam Scheduling System
Week 7 Implementation

Provides independent validation of extracted exam schedules.
Validates ALL operational Hard Constraints (HC1 to HC9) and ITC 2007 Benchmark
institutional constraints WITHOUT relying on Google OR-Tools CP-SAT variables.
A generated schedule must NEVER be described as conflict-free unless it passes
this explicit post-solution validation with ZERO violations.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from app.scheduling.problem_instance import SchedulingProblemData
from app.scheduling.result import ExamAssignment
from app.utils.logger import get_logger

logger = get_logger("app.scheduling.validators")


@dataclass
class HardConstraintViolation:
    """
    Structured descriptor for an individual hard constraint breach.
    
    Attributes:
        constraint: Standardized constraint code (e.g. 'HC1_ROOM_COLLISION').
        exams: List of examination IDs implicated in the violation.
        room: Room ID involved (if applicable).
        time_slot: Time slot ID involved (if applicable).
        proctor: Proctor ID involved (if applicable).
        description: Human-readable diagnostic description of the failure.
    """
    constraint: str
    exams: List[Any]
    room: Optional[Any] = None
    time_slot: Optional[Any] = None
    proctor: Optional[str] = None
    description: str = ""

    def as_dict(self) -> Dict[str, Any]:
        """Serializes the violation to a dictionary matching Task 15 specifications."""
        d: Dict[str, Any] = {
            "constraint": self.constraint,
            "exams": self.exams,
            "description": self.description,
        }
        if self.room is not None:
            d["room"] = self.room
        if self.time_slot is not None:
            d["time_slot"] = self.time_slot
        if self.proctor is not None:
            d["proctor"] = self.proctor
        return d


@dataclass
class HardConstraintValidationResult:
    """Outcome of independent hard constraint validation."""
    is_valid: bool
    violations: List[HardConstraintViolation] = field(default_factory=list)
    violation_count_by_type: Dict[str, int] = field(default_factory=dict)
    total_exams: int = 0
    assigned_exams: int = 0

    @property
    def total_violations(self) -> int:
        return len(self.violations)

    def formatted_violations(self) -> List[str]:
        """Returns human-readable string representations of all violations."""
        return [f"[{v.constraint}] {v.description}" for v in self.violations]


# Legacy alias for Week 6 compatibility
ValidationResult = HardConstraintValidationResult


class HardConstraintValidator:
    """
    Independent validator verifying that an extracted exam schedule satisfies
    all operational hard constraints (HC1–HC9) and benchmark institutional rules.
    """

    def validate(
        self,
        problem_data: SchedulingProblemData,
        assignments: List[ExamAssignment],
    ) -> HardConstraintValidationResult:
        """
        Performs full independent validation across all hard constraints:
          - Structural Completeness & Uniqueness
          - HC1: Room Collision Prevention (No double-booking)
          - HC2: Proctor Collision Prevention (No proctor overlap)
          - HC3: Academic Level Isolation (Cohort non-overlap)
          - HC4: Room Seating Capacity (capacity >= students)
          - HC5: Exam Duration Compatibility (slot duration >= exam duration)
          - HC6: Proctor Availability (proctor available at time slot)
          - HC7: Valid Period Assignment
          - HC8: Room Availability & Validity
          - HC9: Student Clash-Free Timetabling (no student sits 2 exams simultaneously)
          - Benchmark: EXAM_COINCIDENCE
          - Benchmark: EXCLUSION
          - Benchmark: AFTER (Chronological ordering)
          - Benchmark: ROOM_EXCLUSIVE
        """
        violations: List[HardConstraintViolation] = []
        counts: Dict[str, int] = defaultdict(int)

        def add_violation(
            constraint: str,
            exams: List[Any],
            room: Optional[Any] = None,
            time_slot: Optional[Any] = None,
            proctor: Optional[str] = None,
            description: str = "",
        ) -> None:
            v = HardConstraintViolation(
                constraint=constraint,
                exams=exams,
                room=room,
                time_slot=time_slot,
                proctor=proctor,
                description=description,
            )
            violations.append(v)
            counts[constraint] += 1

        expected_exam_ids = set(problem_data.exams.keys())
        assigned_exam_ids: Set[int] = set()
        exam_slot_map: Dict[int, int] = {}
        exam_room_map: Dict[int, int] = {}
        exam_proctor_map: Dict[int, str] = {}

        # Lookups for collision checking:
        # (time_slot_id, room_id) -> list of exam_ids
        slot_room_exams: Dict[Tuple[int, int], List[int]] = defaultdict(list)
        # (time_slot_id, proctor_id) -> list of exam_ids
        slot_proctor_exams: Dict[Tuple[int, str], List[int]] = defaultdict(list)
        # (time_slot_id, level_id) -> list of exam_ids
        slot_level_exams: Dict[Tuple[int, int], List[int]] = defaultdict(list)

        for a in assignments:
            # 1. Non-null & Presence Checks
            if a.exam_id is None:
                add_violation("STRUCTURAL", [], description="Assignment contains a None exam_id.")
                continue
            if a.time_slot_id is None:
                add_violation("STRUCTURAL", [a.exam_id], description=f"Exam {a.exam_id} has a missing (None) time_slot_id.")
            if a.room_id is None:
                add_violation("STRUCTURAL", [a.exam_id], description=f"Exam {a.exam_id} has a missing (None) room_id.")
            if not a.proctor_id:
                add_violation("STRUCTURAL", [a.exam_id], description=f"Exam {a.exam_id} has a missing or empty proctor_id.")

            # 2. Duplicate Exam Check
            if a.exam_id in assigned_exam_ids:
                add_violation(
                    "STRUCTURAL",
                    [a.exam_id],
                    description=f"Duplicate assignment detected for exam ID {a.exam_id}."
                )
            assigned_exam_ids.add(a.exam_id)

            exam = problem_data.exams.get(a.exam_id)
            if not exam:
                add_violation(
                    "STRUCTURAL",
                    [a.exam_id],
                    description=f"Assignment references unknown exam ID {a.exam_id} not in problem data."
                )
                continue

            exam_slot_map[a.exam_id] = a.time_slot_id
            exam_room_map[a.exam_id] = a.room_id
            exam_proctor_map[a.exam_id] = a.proctor_id

            # HC7 & Referential: Valid Period Assignment
            slot = problem_data.time_slots.get(a.time_slot_id)
            if not slot:
                add_violation(
                    "HC7_PERIOD_ELIGIBILITY",
                    [a.exam_id],
                    time_slot=a.time_slot_id,
                    description=f"Exam {a.exam_id} references unknown time_slot_id {a.time_slot_id}."
                )

            # HC8 & Referential: Room Availability & Validity
            room = problem_data.rooms.get(a.room_id)
            if not room:
                add_violation(
                    "HC8_ROOM_AVAILABILITY",
                    [a.exam_id],
                    room=a.room_id,
                    description=f"Exam {a.exam_id} references unknown room_id {a.room_id}."
                )

            proctor = problem_data.proctors.get(a.proctor_id)
            if not proctor:
                add_violation(
                    "STRUCTURAL",
                    [a.exam_id],
                    proctor=a.proctor_id,
                    description=f"Exam {a.exam_id} references unknown proctor_id '{a.proctor_id}'."
                )

            # HC5: Exam Duration Compatibility
            if exam and slot:
                if slot.duration_minutes < exam.duration_minutes:
                    add_violation(
                        "HC5_EXAM_DURATION",
                        [a.exam_id],
                        time_slot=slot.id,
                        description=(
                            f"HC5 Duration Breach: Exam {a.exam_id} ({exam.course_code}) duration ({exam.duration_minutes}m) "
                            f"exceeds assigned slot {slot.id} duration ({slot.duration_minutes}m)."
                        )
                    )

            # HC4: Room Seating Capacity
            if exam and room:
                if room.capacity < exam.student_count:
                    add_violation(
                        "HC4_ROOM_CAPACITY",
                        [a.exam_id],
                        room=room.id,
                        description=(
                            f"HC4 Capacity Breach: Exam {a.exam_id} ({exam.course_code}) cohort size ({exam.student_count}) "
                            f"exceeds assigned room {room.id} capacity ({room.capacity})."
                        )
                    )

            # HC6: Proctor Availability
            if proctor and slot:
                if not proctor.is_active:
                    add_violation(
                        "HC6_PROCTOR_AVAILABILITY",
                        [a.exam_id],
                        time_slot=slot.id,
                        proctor=proctor.id,
                        description=f"Exam {a.exam_id} assigned to inactive proctor '{proctor.id}'."
                    )
                elif not problem_data.is_proctor_available(proctor.id, slot.id):
                    add_violation(
                        "HC6_PROCTOR_AVAILABILITY",
                        [a.exam_id],
                        time_slot=slot.id,
                        proctor=proctor.id,
                        description=(
                            f"Proctor '{proctor.id}' is unavailable during assigned time slot "
                            f"{slot.id} for exam {a.exam_id}."
                        )
                    )

            # Group for collision detection
            if a.time_slot_id is not None and a.room_id is not None:
                slot_room_exams[(a.time_slot_id, a.room_id)].append(a.exam_id)

            if a.time_slot_id is not None and a.proctor_id:
                slot_proctor_exams[(a.time_slot_id, a.proctor_id)].append(a.exam_id)

            if a.time_slot_id is not None and exam:
                lvl = exam.academic_level_id or 1
                slot_level_exams[(a.time_slot_id, lvl)].append(a.exam_id)

        # 3. Completeness: Check Missing Exams
        missing_exams = expected_exam_ids - assigned_exam_ids
        for m_id in sorted(missing_exams):
            add_violation(
                "STRUCTURAL",
                [m_id],
                description=f"Exam ID {m_id} was not assigned to any timetable slot."
            )

        # 4. HC1: Room Collision Prevention (Single Exam per Room per Slot)
        for (slot_id, room_id), e_list in slot_room_exams.items():
            if len(e_list) > 1:
                add_violation(
                    "HC1_ROOM_COLLISION",
                    sorted(e_list),
                    room=room_id,
                    time_slot=slot_id,
                    description=(
                        f"Room collision: {len(e_list)} exams {sorted(e_list)} scheduled in "
                        f"room {room_id} at time slot {slot_id}."
                    )
                )

        # 5. HC2: Proctor Collision Prevention (Single Exam per Proctor per Slot)
        for (slot_id, proctor_id), e_list in slot_proctor_exams.items():
            if len(e_list) > 1:
                add_violation(
                    "HC2_PROCTOR_COLLISION",
                    sorted(e_list),
                    time_slot=slot_id,
                    proctor=proctor_id,
                    description=(
                        f"Proctor collision: Proctor '{proctor_id}' double-booked for {len(e_list)} exams "
                        f"{sorted(e_list)} at time slot {slot_id}."
                    )
                )

        # 6. HC3: Academic Level Non-Overlap (Cohort Isolation)
        for (slot_id, level_id), e_list in slot_level_exams.items():
            if len(e_list) > 1:
                add_violation(
                    "HC3_LEVEL_CONFLICT",
                    sorted(e_list),
                    time_slot=slot_id,
                    description=(
                        f"Academic level conflict: {len(e_list)} exams {sorted(e_list)} from "
                        f"academic level {level_id} scheduled simultaneously at time slot {slot_id}."
                    )
                )

        # 7. HC9: Student Clash-Free Timetabling (Enrollment Non-Overlap)
        for (e_a, e_b), count in problem_data.conflict_matrix.items():
            if count <= 0:
                continue
            if e_a in exam_slot_map and e_b in exam_slot_map:
                if exam_slot_map[e_a] == exam_slot_map[e_b]:
                    shared_slot = exam_slot_map[e_a]
                    add_violation(
                        "HC9_STUDENT_CONFLICT",
                        [e_a, e_b],
                        time_slot=shared_slot,
                        description=(
                            f"Student conflict: Exams {e_a} and {e_b} share {count} students "
                            f"but are scheduled simultaneously at time slot {shared_slot}."
                        )
                    )

        # 8. Benchmark Constraint: EXAM_COINCIDENCE
        coincidences = list(problem_data.coincidence_constraints)
        if not coincidences:
            c_list = problem_data.benchmark_constraints.values() if isinstance(problem_data.benchmark_constraints, dict) else problem_data.benchmark_constraints
            for c in c_list:
                if "COINCIDENCE" in c.constraint_type.upper() and c.exam_b_id is not None:
                    coincidences.append((c.exam_a_id, c.exam_b_id))

        for e_a, e_b in coincidences:
            if e_a in exam_slot_map and e_b in exam_slot_map:
                if exam_slot_map[e_a] != exam_slot_map[e_b]:
                    add_violation(
                        "BC_EXAM_COINCIDENCE",
                        [e_a, e_b],
                        description=(
                            f"Coincidence violation: Exams {e_a} and {e_b} must be coincident, "
                            f"but are placed in slots {exam_slot_map[e_a]} and {exam_slot_map[e_b]}."
                        )
                    )

        # 9. Benchmark Constraint: EXCLUSION
        exclusions = list(problem_data.exclusion_constraints)
        if not exclusions:
            c_list = problem_data.benchmark_constraints.values() if isinstance(problem_data.benchmark_constraints, dict) else problem_data.benchmark_constraints
            for c in c_list:
                if "EXCLUSION" in c.constraint_type.upper() and c.exam_b_id is not None:
                    exclusions.append((c.exam_a_id, c.exam_b_id))

        for e_a, e_b in exclusions:
            if e_a in exam_slot_map and e_b in exam_slot_map:
                if exam_slot_map[e_a] == exam_slot_map[e_b]:
                    add_violation(
                        "BC_EXCLUSION",
                        [e_a, e_b],
                        time_slot=exam_slot_map[e_a],
                        description=(
                            f"Exclusion violation: Exams {e_a} and {e_b} must not coincide, "
                            f"but are both in slot {exam_slot_map[e_a]}."
                        )
                    )

        # 10. Benchmark Constraint: AFTER (Chronological Precedence)
        after_rules = list(problem_data.after_constraints)
        if not after_rules:
            c_list = problem_data.benchmark_constraints.values() if isinstance(problem_data.benchmark_constraints, dict) else problem_data.benchmark_constraints
            for c in c_list:
                if "AFTER" in c.constraint_type.upper() and c.exam_b_id is not None:
                    after_rules.append((c.exam_a_id, c.exam_b_id))

        if after_rules:
            slot_ranks = problem_data.get_chronological_slot_ranks()
            for e_a, e_b in after_rules:
                if e_a in exam_slot_map and e_b in exam_slot_map:
                    slot_a = exam_slot_map[e_a]
                    slot_b = exam_slot_map[e_b]
                    rank_a = slot_ranks.get(slot_a, -1)
                    rank_b = slot_ranks.get(slot_b, -1)
                    if rank_a <= rank_b:
                        add_violation(
                            "BC_AFTER",
                            [e_a, e_b],
                            description=(
                                f"Precedence violation: Exam {e_a} must be scheduled AFTER exam {e_b}, "
                                f"but slot {slot_a} (rank {rank_a}) is not after slot {slot_b} (rank {rank_b})."
                            )
                        )

        # 11. Benchmark Constraint: ROOM_EXCLUSIVE
        exclusive_exams = problem_data.get_room_exclusive_exams()
        for e_id in exclusive_exams:
            if e_id in exam_slot_map and e_id in exam_room_map:
                s = exam_slot_map[e_id]
                r = exam_room_map[e_id]
                concurrent_exams = [x for x in slot_room_exams.get((s, r), []) if x != e_id]
                if concurrent_exams:
                    add_violation(
                        "BC_ROOM_EXCLUSIVE",
                        [e_id] + concurrent_exams,
                        room=r,
                        time_slot=s,
                        description=(
                            f"Room-exclusive violation: Exam {e_id} requires exclusive occupancy of "
                            f"room {r} at slot {s}, but shares it with exams {concurrent_exams}."
                        )
                    )

        is_valid = (len(violations) == 0)
        return HardConstraintValidationResult(
            is_valid=is_valid,
            violations=violations,
            violation_count_by_type=dict(counts),
            total_exams=len(expected_exam_ids),
            assigned_exams=len(assigned_exam_ids),
        )


# StructuralSolutionValidator backwards-compatibility subclass
class StructuralSolutionValidator(HardConstraintValidator):
    """Backwards-compatibility adapter providing the same interface as Week 6."""
    pass


def validate_hard_constraints(
    problem_data: SchedulingProblemData,
    assignments: List[ExamAssignment],
) -> HardConstraintValidationResult:
    """Convenience function performing independent hard constraint validation."""
    validator = HardConstraintValidator()
    return validator.validate(problem_data, assignments)


def validate_solution(
    problem_data: SchedulingProblemData,
    assignments: List[ExamAssignment],
) -> Tuple[bool, List[str]]:
    """
    Convenience function validating structural and operational correctness.
    
    Returns:
        (is_valid, violations_list)
    """
    res = validate_hard_constraints(problem_data, assignments)
    return res.is_valid, res.formatted_violations()
