"""
Pre-Solve Diagnostics and Structured Conflict Reporting
======================================================
University of Hail — Automated Exam Scheduling System
Week 9 Implementation

Provides structured issue reporting and diagnostic pre-checks prior to CP-SAT solver
execution. Distinguishes known data validation/capacity bottlenecks from solver-reported
mathematical infeasibility.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set

from app.scheduling.problem_instance import SchedulingProblemData
from app.utils.logger import get_logger

logger = get_logger("app.scheduling.diagnostics")


class IssueCategory(str, Enum):
    """Categorization of scheduling bottlenecks, errors, and validation issues."""
    DATA_ERROR = "DATA_ERROR"
    CAPACITY_ERROR = "CAPACITY_ERROR"
    AVAILABILITY_ERROR = "AVAILABILITY_ERROR"
    CONSTRAINT_ERROR = "CONSTRAINT_ERROR"
    SOLVER_ERROR = "SOLVER_ERROR"
    INFEASIBLE_PROBLEM = "INFEASIBLE_PROBLEM"


class IssueSeverity(str, Enum):
    """Severity classification determining whether the issue blocks solver execution."""
    CRITICAL = "CRITICAL"   # Fatal error; solver execution cannot be attempted
    ERROR = "ERROR"         # Mathematical impossibility; guarantees solver infeasibility
    WARNING = "WARNING"     # Operational concern or suboptimal parameter setting
    INFO = "INFO"           # Diagnostic note for administrative review


@dataclass
class SchedulingIssue:
    """
    Standardized conflict, failure, or validation issue descriptor.
    
    Attributes:
        code: Unique machine-readable error/issue code (e.g., 'CAPACITY_OVERFLOW').
        category: High-level classification (DATA_ERROR, CAPACITY_ERROR, etc.).
        severity: CRITICAL, ERROR, WARNING, or INFO.
        message: Human-readable diagnostic description of the issue.
        related_entities: Dictionary of entities involved (exam IDs, room IDs, etc.).
        suggested_action: Actionable administrative advice to resolve the conflict.
    """
    code: str
    category: str
    severity: str
    message: str
    related_entities: Dict[str, Any] = field(default_factory=dict)
    suggested_action: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Serializes the issue to a standard dictionary representation."""
        return {
            "code": self.code,
            "category": self.category,
            "severity": self.severity,
            "message": self.message,
            "related_entities": self.related_entities,
            "suggested_action": self.suggested_action,
        }

    @property
    def is_blocking(self) -> bool:
        """Indicates whether this issue must halt the schedule generation pipeline."""
        return self.severity in (IssueSeverity.CRITICAL.value, IssueSeverity.ERROR.value)


class PreSolveDiagnostics:
    """
    Diagnostic analyzer executed prior to building and solving the CP-SAT mathematical model.
    Detects obvious mathematical impossibilities and data bottlenecks without solver overhead.
    """

    @classmethod
    def run_diagnostics(cls, data: SchedulingProblemData) -> List[SchedulingIssue]:
        """
        Runs comprehensive pre-solve checks against the scheduling problem data.
        
        Returns:
            List of SchedulingIssue instances. If any issue has severity CRITICAL or ERROR,
            the problem is provably unexecutable or infeasible.
        """
        issues: List[SchedulingIssue] = []

        # ---------------------------------------------------------------------
        # 1. Population & Entity Completeness (CRITICAL)
        # ---------------------------------------------------------------------
        if len(data.exams) == 0:
            issues.append(
                SchedulingIssue(
                    code="EMPTY_EXAM_SET",
                    category=IssueCategory.DATA_ERROR.value,
                    severity=IssueSeverity.CRITICAL.value,
                    message="No examinations exist in the dataset to schedule.",
                    suggested_action="Import or register courses/examinations before scheduling.",
                )
            )
            return issues

        if len(data.rooms) == 0:
            issues.append(
                SchedulingIssue(
                    code="NO_ROOMS_AVAILABLE",
                    category=IssueCategory.CAPACITY_ERROR.value,
                    severity=IssueSeverity.CRITICAL.value,
                    message="No examination venues/rooms are registered.",
                    suggested_action="Add at least one active examination room.",
                )
            )

        if len(data.time_slots) == 0:
            issues.append(
                SchedulingIssue(
                    code="NO_TIME_SLOTS_AVAILABLE",
                    category=IssueCategory.AVAILABILITY_ERROR.value,
                    severity=IssueSeverity.CRITICAL.value,
                    message="No examination periods/time slots are defined.",
                    suggested_action="Define examination dates and time periods.",
                )
            )

        if len(data.proctors) == 0:
            issues.append(
                SchedulingIssue(
                    code="NO_PROCTORS_AVAILABLE",
                    category=IssueCategory.AVAILABILITY_ERROR.value,
                    severity=IssueSeverity.CRITICAL.value,
                    message="No faculty proctors are registered in the system.",
                    suggested_action="Register proctors/invigilators before scheduling.",
                )
            )

        if any(issue.is_blocking for issue in issues):
            return issues

        # ---------------------------------------------------------------------
        # 2. Total Simultaneous Capacity Bound (Pigeonhole on Rooms * Slots)
        # ---------------------------------------------------------------------
        max_possible_slots = len(data.rooms) * len(data.time_slots)
        if len(data.exams) > max_possible_slots:
            issues.append(
                SchedulingIssue(
                    code="TOTAL_CAPACITY_OVERFLOW",
                    category=IssueCategory.CAPACITY_ERROR.value,
                    severity=IssueSeverity.ERROR.value,
                    message=(
                        f"Total exams ({len(data.exams)}) exceeds maximum theoretical timetable capacity "
                        f"({len(data.rooms)} rooms * {len(data.time_slots)} periods = {max_possible_slots})."
                    ),
                    related_entities={
                        "total_exams": len(data.exams),
                        "total_rooms": len(data.rooms),
                        "total_slots": len(data.time_slots),
                        "max_capacity": max_possible_slots,
                    },
                    suggested_action="Add more examination dates/periods or register additional venues.",
                )
            )

        # ---------------------------------------------------------------------
        # 3. Room Capacity Bound Check (HC4 Pre-check)
        # ---------------------------------------------------------------------
        max_room_cap = max((r.capacity for r in data.rooms.values()), default=0)
        for exam in data.exams.values():
            if exam.student_count > max_room_cap:
                issues.append(
                    SchedulingIssue(
                        code="EXAM_EXCEEDS_MAX_ROOM_CAPACITY",
                        category=IssueCategory.CAPACITY_ERROR.value,
                        severity=IssueSeverity.ERROR.value,
                        message=(
                            f"Exam {exam.id} ('{exam.course_code}') has {exam.student_count} students, "
                            f"exceeding the largest venue capacity ({max_room_cap})."
                        ),
                        related_entities={
                            "exam_id": exam.id,
                            "course_code": exam.course_code,
                            "student_count": exam.student_count,
                            "largest_room_capacity": max_room_cap,
                        },
                        suggested_action=(
                            f"Split course {exam.course_code} into multiple cohorts or configure a larger examination hall."
                        ),
                    )
                )

        # ---------------------------------------------------------------------
        # 4. Period Duration Bound Check (HC5 Pre-check)
        # ---------------------------------------------------------------------
        max_slot_dur = max((s.duration_minutes for s in data.time_slots.values()), default=0)
        for exam in data.exams.values():
            if exam.duration_minutes > max_slot_dur:
                issues.append(
                    SchedulingIssue(
                        code="EXAM_EXCEEDS_MAX_SLOT_DURATION",
                        category=IssueCategory.CONSTRAINT_ERROR.value,
                        severity=IssueSeverity.ERROR.value,
                        message=(
                            f"Exam {exam.id} ('{exam.course_code}') duration ({exam.duration_minutes}m) "
                            f"exceeds the longest time slot duration ({max_slot_dur}m)."
                        ),
                        related_entities={
                            "exam_id": exam.id,
                            "course_code": exam.course_code,
                            "exam_duration": exam.duration_minutes,
                            "longest_slot_duration": max_slot_dur,
                        },
                        suggested_action=(
                            f"Extend time slot duration or shorten exam {exam.course_code} to <= {max_slot_dur} minutes."
                        ),
                    )
                )

        # ---------------------------------------------------------------------
        # 5. Proctor Supervision Quota (HC2 & Workload Pre-check)
        # ---------------------------------------------------------------------
        total_proctor_duties = sum(p.max_exams for p in data.proctors.values() if p.is_active)
        if total_proctor_duties < len(data.exams):
            issues.append(
                SchedulingIssue(
                    code="INSUFFICIENT_PROCTOR_DUTY_CAPACITY",
                    category=IssueCategory.AVAILABILITY_ERROR.value,
                    severity=IssueSeverity.ERROR.value,
                    message=(
                        f"Cumulative proctor quota ({total_proctor_duties} duties) is less than "
                        f"total required exam assignments ({len(data.exams)})."
                    ),
                    related_entities={
                        "total_exams": len(data.exams),
                        "total_proctor_duties": total_proctor_duties,
                    },
                    suggested_action="Increase max_exams quota for faculty or assign additional proctors.",
                )
            )

        # Check for time slots with zero available proctors
        for slot_id, slot in data.time_slots.items():
            avail_count = len(data.slot_available_proctors.get(slot_id, set()))
            if avail_count == 0:
                issues.append(
                    SchedulingIssue(
                        code="TIME_SLOT_ZERO_PROCTORS",
                        category=IssueCategory.AVAILABILITY_ERROR.value,
                        severity=IssueSeverity.WARNING.value,
                        message=(
                            f"Time slot {slot_id} ({slot.exam_date} {slot.start_time}) has 0 proctors available. "
                            "No examinations can be scheduled into this period."
                        ),
                        related_entities={
                            "time_slot_id": slot_id,
                            "exam_date": str(slot.exam_date),
                            "start_time": str(slot.start_time),
                        },
                        suggested_action="Update proctor availability matrix to include available faculty for this slot.",
                    )
                )

        # ---------------------------------------------------------------------
        # 6. Academic Level Pigeonhole Principle (HC3 Pre-check)
        # ---------------------------------------------------------------------
        # HC3 forbids scheduling two courses from the same level in the same time slot.
        # Therefore: If an academic level has more exams than total slots, it is IMPOSSIBLE.
        num_slots = len(data.time_slots)
        for level_id, exam_ids in data.academic_level_exams.items():
            if len(exam_ids) > num_slots:
                level_dto = data.academic_levels.get(level_id)
                level_name = level_dto.code if level_dto else f"Level {level_id}"
                issues.append(
                    SchedulingIssue(
                        code="ACADEMIC_LEVEL_PIGEONHOLE_OVERFLOW",
                        category=IssueCategory.CONSTRAINT_ERROR.value,
                        severity=IssueSeverity.ERROR.value,
                        message=(
                            f"Academic level '{level_name}' has {len(exam_ids)} exams, but only {num_slots} "
                            "time slots are available. Under Academic Level Isolation (HC3), at most one "
                            "course per cohort can be scheduled per period."
                        ),
                        related_entities={
                            "academic_level_id": level_id,
                            "academic_level": level_name,
                            "exam_count": len(exam_ids),
                            "available_time_slots": num_slots,
                        },
                        suggested_action="Increase total examination periods or redistribute courses across distinct cohorts.",
                    )
                )

        # ---------------------------------------------------------------------
        # 7. Student Conflict Pigeonhole Principle (HC9 Pre-check)
        # ---------------------------------------------------------------------
        # Under HC9, a student cannot take two exams in the same slot.
        # If any student is enrolled in more exams than available slots, it is IMPOSSIBLE.
        for student_id, enrolled_eids in data.student_exams.items():
            if len(enrolled_eids) > num_slots:
                student_dto = data.students.get(student_id)
                s_name = student_dto.student_name if student_dto else f"Student {student_id}"
                issues.append(
                    SchedulingIssue(
                        code="STUDENT_PIGEONHOLE_OVERFLOW",
                        category=IssueCategory.CONSTRAINT_ERROR.value,
                        severity=IssueSeverity.ERROR.value,
                        message=(
                            f"Student '{s_name}' is enrolled in {len(enrolled_eids)} exams, exceeding "
                            f"total available time slots ({num_slots}). Under HC9, a student cannot take "
                            "multiple exams in the same slot."
                        ),
                        related_entities={
                            "student_id": student_id,
                            "student_name": s_name,
                            "enrolled_exams_count": len(enrolled_eids),
                            "available_time_slots": num_slots,
                        },
                        suggested_action="Add more examination periods or review student registration for course overload.",
                    )
                )

        # ---------------------------------------------------------------------
        # 8. Contradictory Benchmark Rules (COINCIDENCE + EXCLUSION)
        # ---------------------------------------------------------------------
        coincidence_set: Set[Tuple[int, int]] = {
            (min(a, b), max(a, b)) for a, b in data.coincidence_constraints
        }
        exclusion_set: Set[Tuple[int, int]] = {
            (min(a, b), max(a, b)) for a, b in data.exclusion_constraints
        }
        contradictions = coincidence_set.intersection(exclusion_set)
        for e1, e2 in contradictions:
            issues.append(
                SchedulingIssue(
                    code="CONTRADICTORY_BENCHMARK_RULES",
                    category=IssueCategory.CONSTRAINT_ERROR.value,
                    severity=IssueSeverity.ERROR.value,
                    message=(
                        f"Exams {e1} and {e2} have directly contradictory benchmark rules: "
                        "both EXAM_COINCIDENCE (same slot) and EXCLUSION (different slots) are specified."
                    ),
                    related_entities={"exam_a_id": e1, "exam_b_id": e2},
                    suggested_action=f"Resolve conflicting constraints for exam pair ({e1}, {e2}) in the benchmark rules.",
                )
            )

        # Coincidence between exams of the same academic level (violates HC3)
        for e1, e2 in coincidence_set:
            ex1 = data.exams.get(e1)
            ex2 = data.exams.get(e2)
            if ex1 and ex2 and ex1.academic_level_id == ex2.academic_level_id:
                issues.append(
                    SchedulingIssue(
                        code="COINCIDENCE_ACADEMIC_LEVEL_CLASH",
                        category=IssueCategory.CONSTRAINT_ERROR.value,
                        severity=IssueSeverity.ERROR.value,
                        message=(
                            f"Exams {e1} and {e2} are required to be coincident, but both belong to "
                            f"academic level {ex1.academic_level_id}, directly violating HC3."
                        ),
                        related_entities={"exam_a_id": e1, "exam_b_id": e2, "academic_level_id": ex1.academic_level_id},
                        suggested_action="Remove COINCIDENCE constraint or separate the courses into distinct academic levels.",
                    )
                )

        # Self-referential AFTER constraints
        for e1, e2 in data.after_constraints:
            if e1 == e2:
                issues.append(
                    SchedulingIssue(
                        code="SELF_REFERENTIAL_AFTER_RULE",
                        category=IssueCategory.CONSTRAINT_ERROR.value,
                        severity=IssueSeverity.ERROR.value,
                        message=f"Exam {e1} cannot be scheduled AFTER itself.",
                        related_entities={"exam_id": e1},
                        suggested_action="Remove invalid self-referential AFTER constraint.",
                    )
                )

        logger.info(
            "Pre-solve diagnostics completed: %d issues identified (blocking=%s).",
            len(issues),
            any(i.is_blocking for i in issues),
        )
        return issues

