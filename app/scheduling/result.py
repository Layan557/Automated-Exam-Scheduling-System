"""
Scheduling Result and Solution Assignment Models
================================================
University of Hail — Automated Exam Scheduling System
Week 6 Implementation

Defines solver execution status, structured solution assignment records,
solver performance metrics, and the primary SchedulingResult container.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class SolverStatus(str, Enum):
    """Enumeration of standard CP-SAT solver termination states."""
    NOT_SOLVED = "NOT_SOLVED"
    OPTIMAL = "OPTIMAL"
    FEASIBLE = "FEASIBLE"
    INFEASIBLE = "INFEASIBLE"
    MODEL_INVALID = "MODEL_INVALID"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class ExamAssignment:
    """
    Pure immutable structured assignment of a single examination.
    
    Attributes:
        exam_id: Unique identifier of the examination entity.
        time_slot_id: Assigned examination period / time slot.
        room_id: Assigned physical examination venue.
        proctor_id: Assigned faculty supervisor / invigilator.
    """
    exam_id: int
    time_slot_id: int
    room_id: int
    proctor_id: str


@dataclass
class SolverStatistics:
    """Detailed search and performance statistics from CP-SAT."""
    wall_time_seconds: float = 0.0
    user_time_seconds: float = 0.0
    num_variables: int = 0
    num_constraints: int = 0
    num_conflicts: int = 0
    num_branches: int = 0
    num_booleans: int = 0
    num_integer_variables: int = 0
    candidate_assignment_count: int = 0
    total_exams: int = 0


@dataclass
class SchedulingResult:
    """
    Pure output container encapsulating the complete outcome of a scheduling run.
    
    Independent of persistence, UI state, or specific solver backend.
    """
    status: SolverStatus = SolverStatus.NOT_SOLVED
    assignments: List[ExamAssignment] = field(default_factory=list)
    execution_time_seconds: float = 0.0
    objective_value: Optional[float] = None
    best_objective_bound: Optional[float] = None
    hard_constraint_violations: List[str] = field(default_factory=list)
    validation_result: Optional[Any] = None
    soft_score: Optional[Any] = None
    warnings: List[str] = field(default_factory=list)
    solver_statistics: SolverStatistics = field(default_factory=SolverStatistics)
    message: str = ""

    # Backwards-compatibility properties for Week 3 / UI callers
    @property
    def is_solved(self) -> bool:
        """Indicates whether a valid (feasible or optimal) timetable was found."""
        return self.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)

    @property
    def wall_time_seconds(self) -> float:
        """Alias for execution_time_seconds to support legacy callers."""
        return self.execution_time_seconds

    @wall_time_seconds.setter
    def wall_time_seconds(self, value: float) -> None:
        self.execution_time_seconds = value

    @property
    def violations(self) -> List[str]:
        """Alias for hard_constraint_violations to support legacy callers."""
        return self.hard_constraint_violations

    @violations.setter
    def violations(self, value: List[str]) -> None:
        self.hard_constraint_violations = value

    @property
    def num_conflicts(self) -> int:
        return self.solver_statistics.num_conflicts

    @property
    def num_branches(self) -> int:
        return self.solver_statistics.num_branches

    @property
    def exam_assignments(self) -> Dict[int, Dict[str, Any]]:
        """Legacy dictionary representation of assignments: exam_id -> dict."""
        return {
            a.exam_id: {
                "period_id": a.time_slot_id,
                "room_id": a.room_id,
                "proctor_id": a.proctor_id,
            }
            for a in self.assignments
        }


# Backwards-compatibility alias so that imports of ScheduleResult remain valid
ScheduleResult = SchedulingResult
