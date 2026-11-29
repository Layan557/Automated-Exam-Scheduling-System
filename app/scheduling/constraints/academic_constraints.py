"""
Academic Level Hard Constraints (HC3)
=====================================
University of Hail — Automated Exam Scheduling System
Week 7 Implementation

Formulates cohort isolation constraints:
  - HC3 (Academic Level Conflict): Two courses/exams belonging to the same
    academic level (cohort / academic year) cannot be scheduled simultaneously.

DATA PROVENANCE NOTE:
---------------------
The academic-level attribute is project-specific supplemental data defined for
the University of Hail curriculum structure. It is NOT part of the original
ITC 2007 Track 1 benchmark specification.
"""

from typing import Any

from app.scheduling.problem_instance import SchedulingProblemData
from app.scheduling.variables import SchedulingVariables
from app.utils.logger import get_logger

logger = get_logger("app.scheduling.constraints.academic")


def add_academic_level_constraints(
    model: Any,
    variables: SchedulingVariables,
    problem_data: SchedulingProblemData,
) -> int:
    """
    Enforces HC3: Academic Level Non-Overlap (Cohort Non-Collision).
    
    Mathematical Formulation:
      For each academic level L in Levels and every time slot t in T:
        sum_{e in Level(L)} ( sum_{c in Candidates(e, t)} x_c ) <= 1
        
    Guarantees that students within the same cohort / academic year never
    encounter timetable collisions between standard curriculum examinations.
    Returns the number of constraints posted.
    """
    count = 0
    # Group exams by academic level
    level_exams = problem_data.academic_level_exams
    if not level_exams:
        # Build fallback from exams dictionary if not precomputed
        temp_level_exams = {}
        for e_id, e in problem_data.exams.items():
            lvl = e.academic_level_id or 1
            temp_level_exams.setdefault(lvl, set()).add(e_id)
        level_exams = temp_level_exams

    all_slots = list(problem_data.time_slots.keys())

    for level_id, exam_ids in level_exams.items():
        if len(exam_ids) <= 1:
            continue

        for slot_id in all_slots:
            slot_level_vars = []
            for e_id in exam_ids:
                cands = variables.exam_slot_candidates.get((e_id, slot_id), [])
                for c in cands:
                    slot_level_vars.append(variables.assignment_vars[c.candidate_id])

            if len(slot_level_vars) > 1:
                model.Add(sum(slot_level_vars) <= 1)
                count += 1

    logger.debug("Added %d HC3 academic level constraints across all cohorts.", count)
    return count
