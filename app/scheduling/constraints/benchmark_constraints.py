"""
Benchmark Institutional Hard Constraints
========================================
University of Hail — Automated Exam Scheduling System
Week 7 Implementation

Formulates native ITC 2007 Track 1 institutional hard constraints:
  - EXAM_COINCIDENCE: Two examinations must occur in the exact same period.
  - EXCLUSION: Two examinations must not occur in the same period.
  - AFTER: Exam A must be scheduled strictly AFTER Exam B in chronological time.
"""

from typing import Any, Dict

from app.scheduling.problem_instance import SchedulingProblemData
from app.scheduling.variables import SchedulingVariables
from app.utils.logger import get_logger

logger = get_logger("app.scheduling.constraints.benchmark")


def add_exam_coincidence_constraints(
    model: Any,
    variables: SchedulingVariables,
    problem_data: SchedulingProblemData,
) -> int:
    """
    Enforces Benchmark Constraint: EXAM_COINCIDENCE.
    
    Mathematical Formulation:
      For specified pair (e_A, e_B):
        Slot_var(e_A) == Slot_var(e_B)
        
    Guarantees that coincident examinations are assigned to the exact same time slot.
    Returns the number of constraints posted.
    """
    count = 0
    coincidences = list(problem_data.coincidence_constraints)
    if not coincidences:
        c_list = problem_data.benchmark_constraints.values() if isinstance(problem_data.benchmark_constraints, dict) else problem_data.benchmark_constraints
        for c in c_list:
            if "COINCIDENCE" in c.constraint_type.upper() and c.exam_b_id is not None:
                coincidences.append((c.exam_a_id, c.exam_b_id))

    for e_a, e_b in coincidences:
        if e_a in variables.slot_vars and e_b in variables.slot_vars:
            slot_a = variables.slot_vars[e_a]
            slot_b = variables.slot_vars[e_b]
            model.Add(slot_a == slot_b)
            count += 1

    logger.debug("Added %d EXAM_COINCIDENCE constraints.", count)
    return count


def add_exclusion_constraints(
    model: Any,
    variables: SchedulingVariables,
    problem_data: SchedulingProblemData,
) -> int:
    """
    Enforces Benchmark Constraint: EXCLUSION.
    
    Mathematical Formulation:
      For specified pair (e_A, e_B):
        Slot_var(e_A) != Slot_var(e_B)
        
    Guarantees that mutually exclusive examinations are never scheduled concurrently.
    Returns the number of constraints posted.
    """
    count = 0
    exclusions = list(problem_data.exclusion_constraints)
    if not exclusions:
        c_list = problem_data.benchmark_constraints.values() if isinstance(problem_data.benchmark_constraints, dict) else problem_data.benchmark_constraints
        for c in c_list:
            if "EXCLUSION" in c.constraint_type.upper() and c.exam_b_id is not None:
                exclusions.append((c.exam_a_id, c.exam_b_id))

    for e_a, e_b in exclusions:
        if e_a in variables.slot_vars and e_b in variables.slot_vars:
            slot_a = variables.slot_vars[e_a]
            slot_b = variables.slot_vars[e_b]
            model.Add(slot_a != slot_b)
            count += 1

    logger.debug("Added %d EXCLUSION constraints.", count)
    return count


def add_after_constraints(
    model: Any,
    variables: SchedulingVariables,
    problem_data: SchedulingProblemData,
) -> int:
    """
    Enforces Benchmark Constraint: AFTER (Chronological Precedence).
    
    Mathematical Formulation:
      For specified rule (e_A AFTER e_B):
        ChronologicalRank(Slot_var(e_A)) > ChronologicalRank(Slot_var(e_B))
        
    Uses actual calendar date and start time to establish true chronological
    ranking, preventing errors if period IDs are not contiguous or strictly ordered.
    Returns the number of constraints posted.
    """
    count = 0
    after_rules = list(problem_data.after_constraints)
    if not after_rules:
        c_list = problem_data.benchmark_constraints.values() if isinstance(problem_data.benchmark_constraints, dict) else problem_data.benchmark_constraints
        for c in c_list:
            if "AFTER" in c.constraint_type.upper() and c.exam_b_id is not None:
                after_rules.append((c.exam_a_id, c.exam_b_id))

    if not after_rules:
        return 0

    slot_ranks = problem_data.get_chronological_slot_ranks()
    rank_vars: Dict[int, Any] = {}

    # Create channeled chronological rank variables for involved exams
    involved_exams = set()
    for e_a, e_b in after_rules:
        involved_exams.add(e_a)
        involved_exams.add(e_b)

    for exam_id in involved_exams:
        if exam_id not in variables.exam_candidates:
            continue
        cands = variables.get_candidates_for_exam(exam_id)
        if not cands:
            continue

        c_ranks = [slot_ranks[c.time_slot_id] for c in cands if c.time_slot_id in slot_ranks]
        if not c_ranks:
            continue

        r_var = model.NewIntVar(min(c_ranks), max(c_ranks), f"rank_e{exam_id}")
        model.Add(
            r_var == sum(
                slot_ranks[c.time_slot_id] * variables.assignment_vars[c.candidate_id]
                for c in cands
                if c.time_slot_id in slot_ranks
            )
        )
        rank_vars[exam_id] = r_var

    # Post AFTER precedence: rank(e_A) > rank(e_B)
    for e_a, e_b in after_rules:
        if e_a in rank_vars and e_b in rank_vars:
            model.Add(rank_vars[e_a] > rank_vars[e_b])
            count += 1

    logger.debug("Added %d AFTER chronological precedence constraints.", count)
    return count
