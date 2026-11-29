"""
Solution Extractor
==================
University of Hail — Automated Exam Scheduling System
Week 6 Implementation

Extracts pure ExamAssignment data objects from Google OR-Tools CP-SAT variable bindings.
Verifies that every exam receives exactly one valid assignment tuple.
"""

from typing import Any, List

from app.scheduling.problem_instance import SchedulingProblemData
from app.scheduling.result import ExamAssignment
from app.scheduling.variables import CandidateAssignment, SchedulingVariables
from app.utils.logger import get_logger

logger = get_logger("app.scheduling.solution_extractor")


class SolutionExtractionError(Exception):
    """Raised when solution extraction encounters an inconsistency or invalid variable state."""
    pass


class SolutionExtractor:
    """
    Extracts structured ExamAssignment instances from a solved CP-SAT instance.
    """

    def __init__(self) -> None:
        pass

    def extract(
        self,
        solver: Any,  # cp_model.CpSolver
        variables: SchedulingVariables,
        problem_data: SchedulingProblemData,
    ) -> List[ExamAssignment]:
        """
        Extracts verified ExamAssignment list from solver bindings.
        
        Args:
            solver: The CP-SAT solver instance after a FEASIBLE or OPTIMAL solve.
            variables: The SchedulingVariables registry containing candidate BoolVars.
            problem_data: The input SchedulingProblemData specification.
            
        Returns:
            List of sorted ExamAssignment objects (one per exam).
            
        Raises:
            SolutionExtractionError: If any exam has 0 or >1 selected candidate assignments.
        """
        assignments: List[ExamAssignment] = []

        for exam_id, exam in problem_data.exams.items():
            candidates = variables.get_candidates_for_exam(exam_id)
            selected_candidates: List[CandidateAssignment] = []

            for cand in candidates:
                var = variables.get_var_for_candidate(cand.candidate_id)
                if solver.Value(var) == 1:
                    selected_candidates.append(cand)

            if len(selected_candidates) == 0:
                msg = (
                    f"SolutionExtractionError: No assignment variable was active (value 1) "
                    f"for exam ID {exam_id} ({exam.course_code})."
                )
                logger.error(msg)
                raise SolutionExtractionError(msg)

            if len(selected_candidates) > 1:
                msg = (
                    f"SolutionExtractionError: Multiple assignment variables ({len(selected_candidates)}) "
                    f"were active for exam ID {exam_id} ({exam.course_code})."
                )
                logger.error(msg)
                raise SolutionExtractionError(msg)

            chosen = selected_candidates[0]
            assignment = ExamAssignment(
                exam_id=chosen.exam_id,
                time_slot_id=chosen.time_slot_id,
                room_id=chosen.room_id,
                proctor_id=chosen.proctor_id,
            )
            assignments.append(assignment)

        # Sort assignments by exam_id for deterministic representation
        assignments.sort(key=lambda a: a.exam_id)
        logger.debug("Successfully extracted %d exam assignments.", len(assignments))
        return assignments
