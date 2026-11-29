"""
Proctor Hard Constraints (HC2 & HC6)
====================================
University of Hail — Automated Exam Scheduling System
Week 7 Implementation

Formulates faculty supervision constraints:
  - HC2 (Proctor Collision): A proctor cannot supervise two examinations simultaneously.
  - HC6 (Proctor Availability): A proctor can only be assigned during available periods.
"""

from typing import Any

from app.scheduling.problem_instance import SchedulingProblemData
from app.scheduling.variables import SchedulingVariables
from app.utils.logger import get_logger

logger = get_logger("app.scheduling.constraints.proctor")


def add_proctor_collision_constraints(
    model: Any,
    variables: SchedulingVariables,
    problem_data: SchedulingProblemData,
) -> int:
    """
    Enforces HC2: Proctor Collision Prevention (Proctor Exclusivity).
    
    Mathematical Formulation:
      For every proctor p in P and every time slot t in T:
        sum(x_c for c in Candidates(t, p)) <= 1
        
    Guarantees that a faculty proctor is never assigned to supervise multiple
    examinations during the same time slot.
    Returns the number of constraints posted.
    """
    count = 0
    for (slot_id, proctor_id), cands in variables.slot_proctor_candidates.items():
        if len(cands) > 1:
            vars_to_sum = [variables.assignment_vars[c.candidate_id] for c in cands]
            model.Add(sum(vars_to_sum) <= 1)
            count += 1

    logger.debug("Added %d HC2 proctor collision constraints.", count)
    return count


def add_proctor_availability_constraints(
    model: Any,
    variables: SchedulingVariables,
    problem_data: SchedulingProblemData,
) -> int:
    """
    Enforces HC6: Proctor Availability Compliance.
    
    While DF-PROC statically prunes candidates during domain precomputation,
    this function provides explicit constraint-level defense by guaranteeing that
    no active variable can assign an unavailable proctor to a time slot.
    """
    count = 0
    for cand_id, cand in variables.candidates.items():
        if not problem_data.is_proctor_available(cand.proctor_id, cand.time_slot_id):
            var = variables.assignment_vars[cand_id]
            model.Add(var == 0)
            count += 1

    if count > 0:
        logger.warning("HC6: Enforced 0 on %d candidate variables with unavailable proctors.", count)
    return count
