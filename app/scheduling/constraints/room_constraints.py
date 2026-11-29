"""
Room Hard Constraints (HC1 & ROOM_EXCLUSIVE)
============================================
University of Hail — Automated Exam Scheduling System
Week 7 Implementation

Formulates physical room collision constraints and benchmark exclusive venue rules:
  - HC1 (Room Collision): A room cannot host two examinations simultaneously.
  - ROOM_EXCLUSIVE (Benchmark): An exam flagged as room-exclusive cannot share its room.
"""

from typing import Any, List

from app.scheduling.problem_instance import SchedulingProblemData
from app.scheduling.variables import SchedulingVariables
from app.utils.logger import get_logger

logger = get_logger("app.scheduling.constraints.room")


def add_room_collision_constraints(
    model: Any,
    variables: SchedulingVariables,
    problem_data: SchedulingProblemData,
) -> int:
    """
    Enforces HC1: Room Collision Prevention (Room Exclusivity).
    
    Mathematical Formulation:
      For every examination room r in R and every time slot t in T:
        sum(x_c for c in Candidates(t, r)) <= 1
        
    Guarantees that a physical room never hosts more than one exam during the same period.
    Returns the number of constraints posted.
    """
    count = 0
    for (slot_id, room_id), cands in variables.slot_room_candidates.items():
        if len(cands) > 1:
            vars_to_sum = [variables.assignment_vars[c.candidate_id] for c in cands]
            model.Add(sum(vars_to_sum) <= 1)
            count += 1

    logger.debug("Added %d HC1 room collision constraints.", count)
    return count


def add_room_exclusive_constraints(
    model: Any,
    variables: SchedulingVariables,
    problem_data: SchedulingProblemData,
) -> int:
    """
    Enforces Benchmark Institutional Constraint: ROOM_EXCLUSIVE.
    
    Mathematical Formulation:
      For each exam e flagged as ROOM_EXCLUSIVE:
        If e is scheduled in room r at time slot t, no other exam e' != e
        may be scheduled in (r, t).
        
    Note: Under global HC1 (at most one exam per room per slot), ROOM_EXCLUSIVE is
    inherently satisfied. This module ensures strict enforcement if room sharing
    is ever permitted for non-exclusive exams.
    """
    exclusive_exams = problem_data.get_room_exclusive_exams()
    if not exclusive_exams:
        return 0

    count = 0
    for exam_id in exclusive_exams:
        if exam_id not in problem_data.exams:
            continue
        cands_e = variables.get_candidates_for_exam(exam_id)
        for cand in cands_e:
            t = cand.time_slot_id
            r = cand.room_id
            other_cands = [
                c for c in variables.slot_room_candidates.get((t, r), [])
                if c.exam_id != exam_id
            ]
            if other_cands:
                x_e = variables.assignment_vars[cand.candidate_id]
                other_vars = [variables.assignment_vars[c.candidate_id] for c in other_cands]
                # If x_e is 1, all other_vars must be 0
                model.Add(sum(other_vars) == 0).OnlyEnforceIf(x_e)
                count += 1

    logger.debug("Added %d ROOM_EXCLUSIVE constraints for %d exclusive exams.", count, len(exclusive_exams))
    return count
