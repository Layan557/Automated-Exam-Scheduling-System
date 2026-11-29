"""
Constraint-Based Scheduling Solver Engine
=========================================
University of Hail — Automated Exam Scheduling System
Week 6 Implementation

Implements the core Google OR-Tools CP-SAT exam scheduling solver.
Coordinates model building, candidate domain reduction, variable creation,
solver execution, solution extraction, and structural validation.
Accepts pure SchedulingProblemData DTO and returns pure SchedulingResult DTO.
"""

import time
from typing import Any, Dict, List, Optional

try:
    from ortools.sat.python import cp_model
    _ORTOOLS_AVAILABLE = True
except ImportError:
    cp_model = None
    _ORTOOLS_AVAILABLE = False

from app.scheduling.config import SolverConfig
from app.scheduling.model_builder import SchedulingModelBuilder, SchedulingModelContext
from app.scheduling.problem_instance import SchedulingProblemData
from app.scheduling.result import (
    ExamAssignment,
    ScheduleResult,
    SchedulingResult,
    SolverStatistics,
    SolverStatus,
)
from app.scheduling.solution_extractor import SolutionExtractionError, SolutionExtractor
from app.scheduling.validators import (
    HardConstraintValidationResult,
    validate_hard_constraints,
    validate_solution,
)
from app.utils.logger import get_logger

logger = get_logger("app.scheduling.solver")


class SchedulingSolver:
    """
    Core constraint-based examination scheduling solver using Google OR-Tools CP-SAT.
    
    Accepts pure in-memory SchedulingProblemData and returns pure SchedulingResult.
    Guarantees isolation from database, filesystem, and UI layers.
    """

    def __init__(self, config: Optional[SolverConfig] = None) -> None:
        self.config = config or SolverConfig()
        self._extractor = SolutionExtractor()

    @property
    def is_ortools_available(self) -> bool:
        """Verifies OR-Tools library availability."""
        return _ORTOOLS_AVAILABLE

    def solve(self, problem_data: SchedulingProblemData) -> SchedulingResult:
        """
        Executes the constraint solver to schedule all examinations.
        
        Args:
            problem_data: Self-contained DTO containing exams, rooms, time slots, proctors.
            
        Returns:
            SchedulingResult containing status, assignments, metrics, and diagnostics.
        """
        start_time = time.perf_counter()

        if not _ORTOOLS_AVAILABLE:
            logger.error("Google OR-Tools is NOT available in the current environment.")
            return SchedulingResult(
                status=SolverStatus.MODEL_INVALID,
                execution_time_seconds=time.perf_counter() - start_time,
                message="Google OR-Tools is not installed in the environment.",
            )

        # Edge case: Empty examination set
        if not problem_data.exams:
            logger.info("Empty exam set provided to solver. Returning empty OPTIMAL schedule.")
            return SchedulingResult(
                status=SolverStatus.OPTIMAL,
                execution_time_seconds=time.perf_counter() - start_time,
                solver_statistics=SolverStatistics(total_exams=0),
                message="No exams to schedule.",
            )

        # 1. Build CP-SAT mathematical model and candidate domains
        logger.info(
            "Building CP-SAT scheduling model for %d exams...", len(problem_data.exams)
        )
        builder = SchedulingModelBuilder(problem_data, self.config)
        context: SchedulingModelContext = builder.build()

        # 2. Configure OR-Tools CpSolver
        cp_solver = cp_model.CpSolver()
        cp_solver.parameters.max_time_in_seconds = float(self.config.time_limit_seconds)
        cp_solver.parameters.num_workers = int(self.config.num_workers)
        cp_solver.parameters.random_seed = int(self.config.random_seed)
        cp_solver.parameters.log_search_progress = bool(self.config.log_search_progress)

        if self.config.stop_after_first_solution:
            cp_solver.parameters.stop_after_first_solution = True

        # 3. Solve the mathematical model
        solve_start = time.perf_counter()
        raw_status = cp_solver.Solve(context.model)
        solve_duration = time.perf_counter() - solve_start
        total_duration = time.perf_counter() - start_time

        # 4. Map CP-SAT status to domain SolverStatus enum
        status = self._map_status(raw_status)
        logger.info(
            "CP-SAT solver returned status %s in %.4f seconds (wall time).",
            status.value, total_duration
        )

        # 5. Extract solution assignments if feasible or optimal
        assignments: List[ExamAssignment] = []
        violations: List[str] = []
        validation_result_obj: Optional[HardConstraintValidationResult] = None
        soft_score_obj: Optional[Any] = None
        objective_val: Optional[float] = None
        best_bound_val: Optional[float] = None

        if status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
            try:
                assignments = self._extractor.extract(
                    cp_solver, context.variables, problem_data
                )
                # 6. Perform independent post-solution hard constraint validation
                validation_result_obj = validate_hard_constraints(
                    problem_data, assignments
                )
                if not validation_result_obj.is_valid:
                    violations.extend(validation_result_obj.formatted_violations())
                    logger.error(
                        "Hard constraint validation detected %d violations in extracted schedule.",
                        len(validation_result_obj.violations)
                    )
                    # A generated schedule must NEVER be described as conflict-free if violations exist
                    status = SolverStatus.MODEL_INVALID
                else:
                    # 7. Compute independent post-solution soft constraint score breakdown
                    from app.scheduling.score import calculate_soft_constraint_score
                    soft_score_obj = calculate_soft_constraint_score(
                        problem_data, assignments, self.config.weights
                    )
                    if self.config.optimization_enabled:
                        objective_val = float(cp_solver.ObjectiveValue())
                        best_bound_val = float(cp_solver.BestObjectiveBound())
                        logger.info(
                            "Solution soft penalty score: %d (weighted: %d, solver objective: %.1f).",
                            soft_score_obj.total_penalty,
                            soft_score_obj.weighted_total_penalty,
                            objective_val,
                        )

            except SolutionExtractionError as exc:
                logger.error("Solution extraction failed: %s", exc)
                status = SolverStatus.MODEL_INVALID
                violations.append(str(exc))

        # 8. Collect detailed solver performance metrics
        stats = SolverStatistics(
            wall_time_seconds=cp_solver.WallTime(),
            user_time_seconds=cp_solver.UserTime(),
            num_conflicts=cp_solver.NumConflicts(),
            num_branches=cp_solver.NumBranches(),
            num_booleans=cp_solver.NumBooleans(),
            num_variables=context.variables.total_assignment_vars,
            candidate_assignment_count=context.candidate_count,
            total_exams=len(problem_data.exams),
        )

        message = (
            f"Solver terminated with {status.value} in {total_duration:.4f}s. "
            f"Scheduled {len(assignments)}/{len(problem_data.exams)} exams."
        )
        if validation_result_obj and not validation_result_obj.is_valid:
            message += f" Post-solution validation detected {len(validation_result_obj.violations)} hard violations."
        elif soft_score_obj and self.config.optimization_enabled:
            message += f" Total penalty: {soft_score_obj.weighted_total_penalty}."

        return SchedulingResult(
            status=status,
            assignments=assignments,
            execution_time_seconds=total_duration,
            objective_value=objective_val,
            best_objective_bound=best_bound_val,
            hard_constraint_violations=violations,
            validation_result=validation_result_obj,
            soft_score=soft_score_obj,
            warnings=list(context.warnings),
            solver_statistics=stats,
            message=message,
        )

    def _map_status(self, raw_status: int) -> SolverStatus:
        """Maps OR-Tools CP-SAT status codes to domain SolverStatus enum."""
        if raw_status == cp_model.OPTIMAL:
            return SolverStatus.OPTIMAL
        elif raw_status == cp_model.FEASIBLE:
            return SolverStatus.FEASIBLE
        elif raw_status == cp_model.INFEASIBLE:
            return SolverStatus.INFEASIBLE
        elif raw_status == cp_model.MODEL_INVALID:
            return SolverStatus.MODEL_INVALID
        elif raw_status == cp_model.UNKNOWN:
            return SolverStatus.UNKNOWN
        return SolverStatus.UNKNOWN


# ============================================================================
# BACKWARDS COMPATIBILITY ARCHITECTURAL SKELETON (Weeks 1-5 support)
# ============================================================================

class ScheduleSolverSkeleton:
    """
    Maintains compatibility with Week 3 architecture verification tests and Streamlit.
    Delegates to SchedulingSolver internally.
    """

    def __init__(
        self,
        time_limit_seconds: float = 300.0,
        num_workers: int = 8,
        random_seed: int = 42,
    ) -> None:
        self.time_limit_seconds = time_limit_seconds
        self.num_workers = num_workers
        self.random_seed = random_seed
        self._model: Optional[Any] = None
        self._solver: Optional[Any] = None
        self._delegate = SchedulingSolver(
            SolverConfig(
                time_limit_seconds=time_limit_seconds,
                num_workers=num_workers,
                random_seed=random_seed,
            )
        )

    @property
    def is_ortools_installed(self) -> bool:
        """Verifies OR-Tools library availability."""
        return _ORTOOLS_AVAILABLE

    def build_model_skeleton(self) -> Any:
        """Initializes an empty CP-SAT model."""
        if not _ORTOOLS_AVAILABLE:
            raise RuntimeError("Google OR-Tools is not installed.")
        self._model = cp_model.CpModel()
        return self._model

    def solve_placeholder(
        self, dataset: Optional[Dict[str, Any]] = None
    ) -> ScheduleResult:
        """Legacy placeholder method verifying CP-SAT availability."""
        if not _ORTOOLS_AVAILABLE:
            return ScheduleResult(
                status=SolverStatus.MODEL_INVALID,
                message="Google OR-Tools is not installed in the environment.",
            )

        start_time = time.perf_counter()
        self._solver = cp_model.CpSolver()
        self._solver.parameters.max_time_in_seconds = min(self.time_limit_seconds, 1.0)
        self._solver.parameters.num_workers = self.num_workers
        self._solver.parameters.random_seed = self.random_seed

        elapsed = time.perf_counter() - start_time
        return ScheduleResult(
            status=SolverStatus.NOT_SOLVED,
            execution_time_seconds=elapsed,
            message=(
                "Architecture verification successful: OR-Tools CP-SAT is fully operational. "
                "Constraint modeling (HC1-HC9, SC1-SC6) will be implemented in Week 6+."
            ),
        )
