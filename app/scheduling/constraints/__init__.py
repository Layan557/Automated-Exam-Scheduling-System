"""
Hard Constraint Modules Package
===============================
University of Hail — Automated Exam Scheduling System
Week 7 Implementation

Exports all specialized hard constraint formulation builders:
  - HC1: Room collision prevention & ROOM_EXCLUSIVE
  - HC2: Proctor collision prevention
  - HC3: Academic level cohort non-overlap
  - HC6: Proctor availability enforcement
  - HC9: Student clash-free timetabling
  - Benchmark Constraints: EXAM_COINCIDENCE, EXCLUSION, AFTER
"""

from app.scheduling.constraints.academic_constraints import (
    add_academic_level_constraints,
)
from app.scheduling.constraints.benchmark_constraints import (
    add_after_constraints,
    add_exam_coincidence_constraints,
    add_exclusion_constraints,
)
from app.scheduling.constraints.proctor_constraints import (
    add_proctor_availability_constraints,
    add_proctor_collision_constraints,
)
from app.scheduling.constraints.room_constraints import (
    add_room_collision_constraints,
    add_room_exclusive_constraints,
)
from app.scheduling.constraints.student_constraints import (
    add_student_conflict_constraints,
)

__all__ = [
    # Room constraints
    "add_room_collision_constraints",
    "add_room_exclusive_constraints",
    # Proctor constraints
    "add_proctor_collision_constraints",
    "add_proctor_availability_constraints",
    # Academic level constraints
    "add_academic_level_constraints",
    # Student clash constraints
    "add_student_conflict_constraints",
    # Benchmark constraints
    "add_exam_coincidence_constraints",
    "add_exclusion_constraints",
    "add_after_constraints",
]
