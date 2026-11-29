"""
Scheduling Decision Variables and Domain Representations
========================================================
University of Hail — Automated Exam Scheduling System
Week 6 Implementation

Defines the mathematical decision variable structures, candidate assignment
tuples, precomputed domain models, and variable mapping registries for Google OR-Tools CP-SAT.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass(frozen=True)
class CandidateAssignment:
    """
    An atomic valid assignment tuple for an examination.
    
    Represents an allowed combination of (exam, time_slot, room, proctor)
    satisfying basic domain bounds:
      - slot duration >= exam duration
      - room capacity >= exam student count
      - proctor is active and available during time slot
    """
    candidate_id: int
    exam_id: int
    time_slot_id: int
    room_id: int
    proctor_id: str

    def key(self) -> Tuple[int, int, int, str]:
        return (self.exam_id, self.time_slot_id, self.room_id, self.proctor_id)


@dataclass
class ExamDomain:
    """
    Precomputed admissible domains for a single examination.
    """
    exam_id: int
    valid_time_slot_ids: List[int] = field(default_factory=list)
    valid_room_ids: List[int] = field(default_factory=list)
    valid_proctor_ids_by_slot: Dict[int, List[str]] = field(default_factory=dict)
    candidates: List[CandidateAssignment] = field(default_factory=list)

    @property
    def candidate_count(self) -> int:
        return len(self.candidates)

    @property
    def is_empty(self) -> bool:
        return len(self.candidates) == 0


@dataclass
class SchedulingVariables:
    """
    Registry holding all OR-Tools CP-SAT variables, candidate indices, and channeled variables.
    
    Provides fast multidimensional indexing to facilitate clean constraint construction
    in model builder and fast extraction in solution extractor.
    """
    # Candidate Boolean assignment variables: candidate_id -> cp_model.IntVar (BoolVar)
    assignment_vars: Dict[int, Any] = field(default_factory=dict)

    # Channeled integer variables: exam_id -> cp_model.IntVar
    slot_vars: Dict[int, Any] = field(default_factory=dict)
    room_vars: Dict[int, Any] = field(default_factory=dict)

    # Candidate registry: candidate_id -> CandidateAssignment
    candidates: Dict[int, CandidateAssignment] = field(default_factory=dict)

    # Exam to candidate assignments: exam_id -> list of CandidateAssignment
    exam_candidates: Dict[int, List[CandidateAssignment]] = field(default_factory=dict)

    # Multidimensional indices for rapid constraint registration:
    # (time_slot_id, room_id) -> list of CandidateAssignment
    slot_room_candidates: Dict[Tuple[int, int], List[CandidateAssignment]] = field(default_factory=dict)

    # (time_slot_id, proctor_id) -> list of CandidateAssignment
    slot_proctor_candidates: Dict[Tuple[int, str], List[CandidateAssignment]] = field(default_factory=dict)

    # (exam_id, time_slot_id) -> list of CandidateAssignment
    exam_slot_candidates: Dict[Tuple[int, int], List[CandidateAssignment]] = field(default_factory=dict)

    # Domains per exam: exam_id -> ExamDomain
    exam_domains: Dict[int, ExamDomain] = field(default_factory=dict)

    def get_var_for_candidate(self, candidate_id: int) -> Any:
        """Retrieves the CP-SAT BoolVar corresponding to a candidate assignment."""
        return self.assignment_vars[candidate_id]

    def get_candidates_for_exam(self, exam_id: int) -> List[CandidateAssignment]:
        """Returns all admissible candidate assignments for an exam."""
        return self.exam_candidates.get(exam_id, [])

    def get_vars_for_exam(self, exam_id: int) -> List[Any]:
        """Returns all CP-SAT BoolVars for candidate assignments of an exam."""
        return [self.assignment_vars[c.candidate_id] for c in self.get_candidates_for_exam(exam_id)]

    @property
    def total_candidates(self) -> int:
        return len(self.candidates)

    @property
    def total_assignment_vars(self) -> int:
        return len(self.assignment_vars)
