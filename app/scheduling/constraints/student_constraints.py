"""
Student Clash-Free Hard Constraints (HC9)
=========================================
University of Hail — Automated Exam Scheduling System
Week 7 Implementation

Formulates student non-overlap constraints:
  - HC9 (Student Conflict): No individual student can be scheduled to sit
    multiple examinations during the same time slot.
"""

from typing import Any

from app.scheduling.problem_instance import SchedulingProblemData
from app.scheduling.variables import SchedulingVariables
from app.utils.logger import get_logger

logger = get_logger("app.scheduling.constraints.student")


def add_student_conflict_constraints(
    model: Any,
    variables: SchedulingVariables,
    problem_data: SchedulingProblemData,
) -> int:
    """
    Enforces HC9: Student Clash-Free Timetabling (Enrollment Non-Overlap).
    
    Mathematical Formulation:
      For every pair of examinations (e_A, e_B) sharing >= 1 enrolled student:
        Slot_var(e_A) != Slot_var(e_B)
        
    Utilizes the precomputed conflict matrix compiled during Week 5 data preparation.
    Directly posts disjunctions on channeled integer time-slot variables to activate
    CP-SAT's native graph-coloring presolve and interval propagation algorithms.
    Returns the number of constraints posted.
    """
    count = 0
    conflict_pairs = problem_data.conflict_matrix

    for (e_a, e_b), shared_students in conflict_pairs.items():
        if shared_students <= 0:
            continue

        # Both exams must exist and have active channeled slot variables
        if e_a in variables.slot_vars and e_b in variables.slot_vars:
            slot_a = variables.slot_vars[e_a]
            slot_b = variables.slot_vars[e_b]
            model.Add(slot_a != slot_b)
            count += 1

    logger.debug("Added %d HC9 student clash-free constraints from conflict matrix.", count)
    return count
