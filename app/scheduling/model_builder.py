"""
Scheduling Model Builder
========================
University of Hail — Automated Exam Scheduling System
Week 6 Implementation

Translates a pure in-memory SchedulingProblemData DTO into a Google OR-Tools CP-SAT
mathematical model. Precomputes admissible domains, registers decision variables,
maintains multidimensional indexing, and enforces the core assignment requirement.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

try:
    from ortools.sat.python import cp_model
    _ORTOOLS_AVAILABLE = True
except ImportError:
    cp_model = None
    _ORTOOLS_AVAILABLE = False

from app.scheduling.config import SolverConfig
from app.scheduling.problem_instance import SchedulingProblemData
from app.scheduling.variables import (
    CandidateAssignment,
    ExamDomain,
    SchedulingVariables,
)
from app.utils.logger import get_logger

logger = get_logger("app.scheduling.model_builder")


@dataclass
class SchedulingModelContext:
    """
    Encapsulates the constructed CP-SAT model, its variables, and construction metadata.
    """
    model: Any  # cp_model.CpModel
    variables: SchedulingVariables
    problem_data: SchedulingProblemData
    config: SolverConfig
    candidate_count: int = 0
    warnings: List[str] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return self.candidate_count == 0


class SchedulingModelBuilder:
    """
    Builder responsible for constructing the Google OR-Tools CP-SAT model.
    
    Responsibilities:
      1. Domain precomputation and candidate assignment filtering.
      2. Variable instantiation (candidate Booleans and channeled integer coordinates).
      3. Indexing for fast constraint lookup.
      4. Registration of the core assignment requirement:
         Every exam must receive exactly one (slot, room, proctor) assignment.
    """

    def __init__(
        self,
        problem_data: SchedulingProblemData,
        config: Optional[SolverConfig] = None,
    ) -> None:
        if not _ORTOOLS_AVAILABLE:
            raise RuntimeError(
                "Google OR-Tools is required to build scheduling models, but it is not installed."
            )
        self.problem_data = problem_data
        self.config = config or SolverConfig()
        self.warnings: List[str] = []

    def precompute_domains(self) -> Dict[int, ExamDomain]:
        """
        Precomputes admissible domains and candidate assignments for all exams.
        
        Applies documented candidate filtering rules:
          - DF-DUR: Slot duration >= exam duration.
          - DF-CAP: Room capacity >= exam student count.
          - DF-PROC: Proctor must be active and available for the time slot.
        """
        exam_domains: Dict[int, ExamDomain] = {}
        candidate_id_counter = 1

        active_proctors = [p for p in self.problem_data.proctors.values() if p.is_active]

        for exam_id, exam in self.problem_data.exams.items():
            domain = ExamDomain(exam_id=exam_id)

            # Rule DF-DUR: Period Duration Filtering
            valid_slots = [
                slot for slot in self.problem_data.time_slots.values()
                if slot.duration_minutes >= exam.duration_minutes
            ]
            domain.valid_time_slot_ids = [s.id for s in valid_slots]

            if not valid_slots:
                msg = (
                    f"DF-DUR: Exam {exam_id} ({exam.course_code}) duration {exam.duration_minutes}m "
                    f"exceeds all available time slot durations."
                )
                self.warnings.append(msg)
                logger.warning(msg)

            # Rule DF-CAP: Room Capacity Filtering
            valid_rooms = [
                room for room in self.problem_data.rooms.values()
                if room.capacity >= exam.student_count
            ]
            domain.valid_room_ids = [r.id for r in valid_rooms]

            if not valid_rooms:
                msg = (
                    f"DF-CAP: Exam {exam_id} ({exam.course_code}) cohort size {exam.student_count} "
                    f"exceeds all available room capacities."
                )
                self.warnings.append(msg)
                logger.warning(msg)

            # Rule DF-PROC: Proctor Availability per Time Slot
            valid_proctors_by_slot: Dict[int, List[str]] = {}
            for slot in valid_slots:
                available_proctors = [
                    p.id for p in active_proctors
                    if self.problem_data.is_proctor_available(p.id, slot.id)
                ]
                valid_proctors_by_slot[slot.id] = available_proctors

                if not available_proctors:
                    logger.debug(
                        "DF-PROC: No active proctors available for slot %d (exam %d).",
                        slot.id, exam_id
                    )

            domain.valid_proctor_ids_by_slot = valid_proctors_by_slot

            # Construct valid candidate assignment tuples
            candidates: List[CandidateAssignment] = []
            for slot in valid_slots:
                available_p_ids = valid_proctors_by_slot.get(slot.id, [])
                if not available_p_ids:
                    continue

                for room in valid_rooms:
                    for proctor_id in available_p_ids:
                        cand = CandidateAssignment(
                            candidate_id=candidate_id_counter,
                            exam_id=exam_id,
                            time_slot_id=slot.id,
                            room_id=room.id,
                            proctor_id=proctor_id,
                        )
                        candidates.append(cand)
                        candidate_id_counter += 1

            domain.candidates = candidates
            exam_domains[exam_id] = domain

            if not candidates and valid_slots and valid_rooms:
                msg = (
                    f"DF-PROC: Exam {exam_id} ({exam.course_code}) has no valid candidate assignments "
                    f"due to zero available proctors in compatible time slots."
                )
                self.warnings.append(msg)
                logger.warning(msg)

        logger.info(
            "Precomputed domains for %d exams. Total candidate assignments: %d.",
            len(exam_domains), candidate_id_counter - 1
        )
        return exam_domains

    def build(self) -> SchedulingModelContext:
        """
        Builds and returns the CP-SAT model and variable context.
        
        Enforces Task 6: Every exam must receive exactly one assignment.
        """
        model = cp_model.CpModel()
        variables = SchedulingVariables()

        # Step 1: Precompute candidate domains
        exam_domains = self.precompute_domains()
        variables.exam_domains = exam_domains

        total_candidates = 0

        # Step 2: Create Boolean variables for each candidate assignment
        for exam_id, domain in exam_domains.items():
            exam_cands: List[CandidateAssignment] = []

            for cand in domain.candidates:
                var_name = f"x_e{cand.exam_id}_s{cand.time_slot_id}_r{cand.room_id}_p{cand.proctor_id}"
                var = model.NewBoolVar(var_name)

                cid = cand.candidate_id
                variables.assignment_vars[cid] = var
                variables.candidates[cid] = cand
                exam_cands.append(cand)

                # Index multidimensional candidate groupings
                variables.slot_room_candidates.setdefault(
                    (cand.time_slot_id, cand.room_id), []
                ).append(cand)
                variables.slot_proctor_candidates.setdefault(
                    (cand.time_slot_id, cand.proctor_id), []
                ).append(cand)
                variables.exam_slot_candidates.setdefault(
                    (cand.exam_id, cand.time_slot_id), []
                ).append(cand)

                total_candidates += 1

            variables.exam_candidates[exam_id] = exam_cands

            # Step 3: Create channeled integer variables (Hybrid representation)
            if exam_cands:
                slot_ids = sorted(list({c.time_slot_id for c in exam_cands}))
                room_ids = sorted(list({c.room_id for c in exam_cands}))

                slot_var = model.NewIntVar(
                    min(slot_ids), max(slot_ids), f"slot_e{exam_id}"
                )
                model.Add(
                    slot_var == sum(
                        c.time_slot_id * variables.assignment_vars[c.candidate_id]
                        for c in exam_cands
                    )
                )
                variables.slot_vars[exam_id] = slot_var

                room_var = model.NewIntVar(
                    min(room_ids), max(room_ids), f"room_e{exam_id}"
                )
                model.Add(
                    room_var == sum(
                        c.room_id * variables.assignment_vars[c.candidate_id]
                        for c in exam_cands
                    )
                )
                variables.room_vars[exam_id] = room_var

        # Step 4: Enforce Task 6 — Fundamental Assignment Requirement
        # Every exam must receive exactly one valid assignment
        for exam_id, exam in self.problem_data.exams.items():
            cands = variables.get_candidates_for_exam(exam_id)
            if cands:
                model.Add(
                    sum(variables.assignment_vars[c.candidate_id] for c in cands) == 1
                )
            else:
                # If an exam has 0 admissible candidates, force immediate infeasibility
                model.Add(0 == 1)
                msg = f"Exam {exam_id} ({exam.course_code}) has 0 candidate assignments (infeasible)."
                if msg not in self.warnings:
                    self.warnings.append(msg)

        # Step 5: Enforce Week 7 Hard Constraints (HC1-HC9 & Benchmark Constraints)
        from app.scheduling.constraints import (
            add_academic_level_constraints,
            add_after_constraints,
            add_exam_coincidence_constraints,
            add_exclusion_constraints,
            add_proctor_availability_constraints,
            add_proctor_collision_constraints,
            add_room_collision_constraints,
            add_room_exclusive_constraints,
            add_student_conflict_constraints,
        )

        # HC1: Room Collision Prevention
        if self.config.enable_hc1_room_collision:
            add_room_collision_constraints(model, variables, self.problem_data)

        # HC2: Proctor Collision Prevention
        if self.config.enable_hc2_proctor_collision:
            add_proctor_collision_constraints(model, variables, self.problem_data)

        # HC6: Proctor Availability Enforcement
        add_proctor_availability_constraints(model, variables, self.problem_data)

        # HC3: Academic Level Non-Overlap
        if self.config.enable_hc3_level_conflict:
            add_academic_level_constraints(model, variables, self.problem_data)

        # HC9: Student Clash-Free Timetabling
        if self.config.enable_hc9_student_conflict:
            add_student_conflict_constraints(model, variables, self.problem_data)

        # Benchmark Institutional Hard Constraints
        if self.config.enable_benchmark_constraints:
            add_exam_coincidence_constraints(model, variables, self.problem_data)
            add_exclusion_constraints(model, variables, self.problem_data)
            add_after_constraints(model, variables, self.problem_data)
            add_room_exclusive_constraints(model, variables, self.problem_data)

        # Step 6: Enforce Week 8 Soft Constraints and Objective Optimization
        from app.scheduling.objectives import add_soft_constraints_and_objective
        add_soft_constraints_and_objective(model, variables, self.problem_data, self.config)

        logger.info(
            "SchedulingModelBuilder finished: %d exams, %d candidate BoolVars, constraints & objectives registered.",
            len(self.problem_data.exams), total_candidates
        )

        return SchedulingModelContext(
            model=model,
            variables=variables,
            problem_data=self.problem_data,
            config=self.config,
            candidate_count=total_candidates,
            warnings=list(self.warnings),
        )
