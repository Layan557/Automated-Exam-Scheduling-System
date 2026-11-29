"""
Schedule Generation Service
===========================
University of Hail — Automated Exam Scheduling System
Week 9 Implementation

Coordinates the complete end-to-end examination schedule generation lifecycle:
  Database / Input Data
  → SchedulingDataService
  → Data Readiness & Pre-Solve Diagnostics Validation
  → CP-SAT Constraint Solver Execution
  → Independent Post-Solution Hard Constraint Validation
  → Soft Constraint Scoring & Presentation DTO Assembly
  → Transactional Database Persistence
  → Structured ScheduleGenerationResult

Strictly maintains the invariant that NO invalid schedule is ever persisted or reported as valid.
"""

from datetime import datetime
import time
from dataclasses import dataclass, field
from typing import List, Optional
from sqlalchemy.orm import Session

from app.models.schedule import ExamSchedule, ScheduleAssignment
from app.repositories.schedule_repo import ScheduleRepository
from app.scheduling.config import SoftConstraintWeights, SolverConfig
from app.scheduling.diagnostics import (
    IssueCategory,
    IssueSeverity,
    PreSolveDiagnostics,
    SchedulingIssue,
)
from app.scheduling.presentation import (
    ScheduleAssignmentPresentationDTO,
    ScheduleGrouper,
)
from app.scheduling.problem_instance import SchedulingProblemData
from app.scheduling.result import ExamAssignment, SolverStatus
from app.scheduling.score import SoftConstraintScore, calculate_soft_constraint_score
from app.scheduling.solver import SchedulingSolver
from app.scheduling.validators import (
    HardConstraintValidationResult,
    HardConstraintValidator,
)
from app.services.readiness_service import DataReadinessResult, DataReadinessService
from app.services.scheduling_data_service import SchedulingDataService
from app.utils.logger import get_logger

logger = get_logger("app.services.schedule_generation_service")


@dataclass
class ScheduleGenerationConfig:
    """
    Configuration parameters controlling a schedule generation run.
    
    Attributes:
        term_name: Academic term label (e.g., 'Term 1', 'Finals').
        academic_year: Academic year descriptor (e.g., '2025-2026').
        schedule_name: Custom name for the schedule session (auto-generated if None).
        optimization_enabled: If True, CP-SAT optimizes soft constraints; if False, returns first feasible.
        time_limit_seconds: Maximum wall-clock solve time for the solver.
        soft_weights: Custom penalty weights for soft constraints (SC1–SC6).
        problem_data: Optional explicit problem instance (if provided, bypasses database loading).
        save_to_database: If True, persists valid schedules to MySQL/database.
        notes: Administrative notes or configuration rationale.
    """
    term_name: str = "Term 1"
    academic_year: str = "2025-2026"
    schedule_name: Optional[str] = None
    optimization_enabled: bool = True
    time_limit_seconds: float = 30.0
    soft_weights: Optional[SoftConstraintWeights] = None
    problem_data: Optional[SchedulingProblemData] = None
    save_to_database: bool = True
    notes: Optional[str] = None
    max_exams: Optional[int] = None


@dataclass
class ScheduleGenerationResult:
    """
    Comprehensive, structured outcome of the schedule generation pipeline.
    
    Contains solver statuses, validation reports, assignments, penalty metrics,
    and diagnostic issues without exposing internal database or CP-SAT plumbing.
    """
    status: str  # "SUCCESS", "FEASIBLE", "INFEASIBLE", "INVALID_INPUT", "TIMEOUT", "ERROR", "FAILED"
    message: str
    solver_status: SolverStatus = SolverStatus.NOT_SOLVED
    schedule_id: Optional[int] = None
    schedule_name: Optional[str] = None
    assignments: List[ExamAssignment] = field(default_factory=list)
    presentation_assignments: List[ScheduleAssignmentPresentationDTO] = field(default_factory=list)
    execution_time_seconds: float = 0.0
    objective_value: Optional[float] = None
    penalty_breakdown: Optional[SoftConstraintScore] = None
    validation_result: Optional[HardConstraintValidationResult] = None
    readiness_result: Optional[DataReadinessResult] = None
    warnings: List[str] = field(default_factory=list)
    issues: List[SchedulingIssue] = field(default_factory=list)
    is_valid: bool = False

    @property
    def total_assignments(self) -> int:
        return len(self.assignments)

    @property
    def has_blocking_issues(self) -> bool:
        return any(issue.is_blocking for issue in self.issues)


class ScheduleGenerationService:
    """
    Application-level service orchestrating the full end-to-end exam schedule generation workflow.
    """

    def __init__(self, session: Optional[Session] = None) -> None:
        self.session = session
        self.schedule_repo = ScheduleRepository(session) if session is not None else None

    def generate_schedule(
        self, config: Optional[ScheduleGenerationConfig] = None
    ) -> ScheduleGenerationResult:
        """
        Executes the full schedule generation workflow:
        1. Load scheduling data
        2. Validate readiness & run pre-solve diagnostics
        3. Reject invalid input before solving
        4. Build scheduling model & execute solver
        5. Handle solver status
        6. Extract assignments & run independent post-solution validation
        7. Calculate soft-constraint metrics
        8. Persist only valid schedules
        9. Return structured result
        """
        cfg = config or ScheduleGenerationConfig()
        start_time = time.perf_counter()

        logger.info(
            "Initiating schedule generation: year=%s, term=%s, opt=%s, time_limit=%.1fs",
            cfg.academic_year,
            cfg.term_name,
            cfg.optimization_enabled,
            cfg.time_limit_seconds,
        )

        # ---------------------------------------------------------------------
        # STEP 1: LOAD SCHEDULING DATA
        # ---------------------------------------------------------------------
        if cfg.problem_data is not None:
            problem_data = cfg.problem_data
            logger.info("Using provided in-memory problem data (%d exams).", len(problem_data.exams))
        elif self.session is not None:
            logger.info("Loading problem data from active database session...")
            data_service = SchedulingDataService(self.session)
            problem_data = data_service.load_problem_data(max_exams=cfg.max_exams)
        else:
            return ScheduleGenerationResult(
                status="ERROR",
                message="Cannot generate schedule: No database session or in-memory problem_data provided.",
                solver_status=SolverStatus.NOT_SOLVED,
                is_valid=False,
                execution_time_seconds=time.perf_counter() - start_time,
                issues=[
                    SchedulingIssue(
                        code="MISSING_DATA_SOURCE",
                        category=IssueCategory.DATA_ERROR.value,
                        severity=IssueSeverity.CRITICAL.value,
                        message="Neither database session nor problem_data was supplied.",
                    )
                ],
            )

        # ---------------------------------------------------------------------
        # STEP 2 & 3: VALIDATE READINESS & PRE-SOLVE DIAGNOSTICS
        # ---------------------------------------------------------------------
        readiness_service = DataReadinessService()
        readiness_result = readiness_service.validate_problem_data(problem_data)
        diagnostic_issues = PreSolveDiagnostics.run_diagnostics(problem_data)

        # Convert readiness errors into structured issues
        readiness_issues: List[SchedulingIssue] = [
            SchedulingIssue(
                code="DATA_READINESS_ERROR",
                category=IssueCategory.DATA_ERROR.value,
                severity=IssueSeverity.ERROR.value,
                message=err,
                suggested_action="Correct data integrity error in course, room, or proctor datasets.",
            )
            for err in readiness_result.errors
        ]

        all_issues = diagnostic_issues + readiness_issues
        has_blocking_errors = any(i.is_blocking for i in all_issues) or not readiness_result.is_ready

        if has_blocking_errors:
            elapsed = time.perf_counter() - start_time
            logger.warning(
                "Schedule generation halted before solving: %d blocking issues detected.",
                len([i for i in all_issues if i.is_blocking]),
            )
            return ScheduleGenerationResult(
                status="INVALID_INPUT",
                message="Pre-solve validation failed. Solver execution halted to prevent erroneous generation.",
                solver_status=SolverStatus.NOT_SOLVED,
                is_valid=False,
                execution_time_seconds=elapsed,
                readiness_result=readiness_result,
                warnings=readiness_result.warnings,
                issues=all_issues,
            )

        # ---------------------------------------------------------------------
        # STEP 4: CONFIGURE & EXECUTE CP-SAT SOLVER
        # ---------------------------------------------------------------------
        weights = cfg.soft_weights or SoftConstraintWeights()
        solver_cfg = SolverConfig(
            optimization_enabled=cfg.optimization_enabled,
            time_limit_seconds=float(cfg.time_limit_seconds),
            weights=weights,
        )
        solver = SchedulingSolver(config=solver_cfg)

        logger.info("Invoking CP-SAT solver engine...")
        solver_result = solver.solve(problem_data)
        elapsed = time.perf_counter() - start_time

        # ---------------------------------------------------------------------
        # STEP 5: HANDLE SOLVER STATUSES
        # ---------------------------------------------------------------------
        if solver_result.status == SolverStatus.INFEASIBLE:
            logger.warning("CP-SAT solver proved the scheduling problem INFEASIBLE.")
            infeasible_issue = SchedulingIssue(
                code="SOLVER_INFEASIBLE",
                category=IssueCategory.INFEASIBLE_PROBLEM.value,
                severity=IssueSeverity.ERROR.value,
                message=(
                    "The CP-SAT solver mathematically proved that no schedule can satisfy all "
                    "operational hard constraints simultaneously."
                ),
                suggested_action=(
                    "Review room seating capacities, expand time slots, verify proctor availability, "
                    "or inspect institutional benchmark constraints."
                ),
            )
            return ScheduleGenerationResult(
                status="INFEASIBLE",
                message="Schedule generation failed: problem is mathematically infeasible under current constraints.",
                solver_status=SolverStatus.INFEASIBLE,
                is_valid=False,
                execution_time_seconds=solver_result.execution_time_seconds,
                readiness_result=readiness_result,
                warnings=readiness_result.warnings + solver_result.warnings,
                issues=all_issues + [infeasible_issue],
            )

        if solver_result.status == SolverStatus.UNKNOWN:
            logger.warning("CP-SAT solver reached UNKNOWN status (timeout / resource limit).")
            timeout_issue = SchedulingIssue(
                code="SOLVER_TIMEOUT",
                category=IssueCategory.SOLVER_ERROR.value,
                severity=IssueSeverity.WARNING.value,
                message=(
                    f"No conclusive solution was obtained within the configured time limit of "
                    f"{cfg.time_limit_seconds:.1f} seconds."
                ),
                suggested_action="Increase solver maximum solve time or run in feasible-only mode.",
            )
            return ScheduleGenerationResult(
                status="TIMEOUT",
                message=f"No conclusive solution was obtained within configured time limit ({cfg.time_limit_seconds:.1f}s).",
                solver_status=SolverStatus.UNKNOWN,
                is_valid=False,
                execution_time_seconds=solver_result.execution_time_seconds,
                readiness_result=readiness_result,
                warnings=readiness_result.warnings + solver_result.warnings,
                issues=all_issues + [timeout_issue],
            )

        if solver_result.status == SolverStatus.MODEL_INVALID:
            logger.error("CP-SAT solver returned MODEL_INVALID: %s", solver_result.message)
            model_issue = SchedulingIssue(
                code="SOLVER_MODEL_INVALID",
                category=IssueCategory.SOLVER_ERROR.value,
                severity=IssueSeverity.CRITICAL.value,
                message=f"OR-Tools CP-SAT model error: {solver_result.message}",
                suggested_action="Review problem domain variables and constraint formulations.",
            )
            return ScheduleGenerationResult(
                status="ERROR",
                message=f"Schedule generation failed due to technical model error: {solver_result.message}",
                solver_status=SolverStatus.MODEL_INVALID,
                is_valid=False,
                execution_time_seconds=solver_result.execution_time_seconds,
                readiness_result=readiness_result,
                warnings=readiness_result.warnings,
                issues=all_issues + [model_issue],
            )

        # ---------------------------------------------------------------------
        # STEP 6: INDEPENDENT POST-SOLUTION VALIDATION
        # ---------------------------------------------------------------------
        logger.info("Executing independent post-solution hard-constraint validator...")
        validator = HardConstraintValidator()
        validation_result = validator.validate(problem_data, solver_result.assignments)

        if not validation_result.is_valid or validation_result.total_violations > 0:
            logger.error(
                "CRITICAL: Solver produced a schedule with %d hard constraint violations!",
                validation_result.total_violations,
            )
            violation_issues = [
                SchedulingIssue(
                    code=v.constraint,
                    category=IssueCategory.CONSTRAINT_ERROR.value,
                    severity=IssueSeverity.CRITICAL.value,
                    message=v.description,
                    related_entities={"exams": v.exams, "room": v.room, "time_slot": v.time_slot, "proctor": v.proctor},
                    suggested_action="Do not use schedule; inspect solver constraint formulations.",
                )
                for v in validation_result.violations
            ]
            return ScheduleGenerationResult(
                status="FAILED",
                message=f"Post-solution validation rejected schedule: {validation_result.total_violations} hard violations detected.",
                solver_status=solver_result.status,
                is_valid=False,
                assignments=solver_result.assignments,
                execution_time_seconds=solver_result.execution_time_seconds,
                validation_result=validation_result,
                readiness_result=readiness_result,
                warnings=readiness_result.warnings + solver_result.warnings,
                issues=all_issues + violation_issues,
            )

        # ---------------------------------------------------------------------
        # STEP 7: CALCULATE SOFT CONSTRAINT METRICS
        # ---------------------------------------------------------------------
        soft_score = solver_result.soft_score
        if soft_score is None:
            soft_score = calculate_soft_constraint_score(
                problem_data, solver_result.assignments, weights
            )

        # ---------------------------------------------------------------------
        # STEP 8: ASSEMBLE PRESENTATION DTOS
        # ---------------------------------------------------------------------
        presentation_dtos = self._build_presentation_dtos(
            schedule_id=0,
            assignments=solver_result.assignments,
            data=problem_data,
        )

        # ---------------------------------------------------------------------
        # STEP 9: DATABASE PERSISTENCE
        # ---------------------------------------------------------------------
        persisted_schedule_id: Optional[int] = None
        schedule_display_name = cfg.schedule_name or (
            f"Schedule {cfg.term_name} {cfg.academic_year} "
            f"({solver_result.status.value}-{datetime.now().strftime('%Y%m%d%H%M%S')})"
        )

        if cfg.save_to_database and self.session is not None and self.schedule_repo is not None:
            try:
                logger.info("Persisting valid schedule '%s' to database...", schedule_display_name)
                schedule_entity = ExamSchedule(
                    name=schedule_display_name,
                    academic_year=cfg.academic_year,
                    term=cfg.term_name,
                    status=solver_result.status.value,
                    objective_score=solver_result.objective_value,
                    wall_time_seconds=solver_result.execution_time_seconds,
                    conflict_count=0,
                    is_valid=True,
                    optimization_enabled=cfg.optimization_enabled,
                    notes=cfg.notes,
                )
                assignment_entities = [
                    ScheduleAssignment(
                        exam_id=a.exam_id,
                        room_id=a.room_id,
                        time_slot_id=a.time_slot_id,
                        proctor_id=a.proctor_id,
                    )
                    for a in solver_result.assignments
                ]
                self.schedule_repo.save_schedule_with_assignments(
                    schedule_entity, assignment_entities
                )
                self.session.commit()
                persisted_schedule_id = schedule_entity.id
                logger.info(
                    "Schedule #%d successfully persisted with %d assignments.",
                    persisted_schedule_id,
                    len(assignment_entities),
                )

                # Re-bind presentation DTOs to the persisted ID
                for dto in presentation_dtos:
                    dto.schedule_id = persisted_schedule_id

            except Exception as exc:
                self.session.rollback()
                logger.exception("Failed to persist schedule to database.")
                return ScheduleGenerationResult(
                    status="ERROR",
                    message=f"Database persistence failure: {str(exc)}",
                    solver_status=solver_result.status,
                    is_valid=False,
                    execution_time_seconds=time.perf_counter() - start_time,
                    validation_result=validation_result,
                    issues=[
                        SchedulingIssue(
                            code="DATABASE_PERSISTENCE_ERROR",
                            category=IssueCategory.DATA_ERROR.value,
                            severity=IssueSeverity.CRITICAL.value,
                            message=f"Database error during schedule persistence: {str(exc)}",
                            suggested_action="Check database connection and foreign key integrity.",
                        )
                    ],
                )

        # ---------------------------------------------------------------------
        # STEP 10: RETURN STRUCTURED RESULT
        # ---------------------------------------------------------------------
        status_label = "SUCCESS" if solver_result.status == SolverStatus.OPTIMAL else "FEASIBLE"
        status_msg = (
            "Optimal schedule generated and validated with zero hard-constraint violations."
            if solver_result.status == SolverStatus.OPTIMAL
            else (
                "Feasible schedule generated and validated with zero hard-constraint violations "
                "(solution is feasible but not proven mathematically optimal)."
            )
        )

        return ScheduleGenerationResult(
            status=status_label,
            message=status_msg,
            solver_status=solver_result.status,
            schedule_id=persisted_schedule_id,
            schedule_name=schedule_display_name,
            assignments=solver_result.assignments,
            presentation_assignments=presentation_dtos,
            execution_time_seconds=solver_result.execution_time_seconds,
            objective_value=solver_result.objective_value,
            penalty_breakdown=soft_score,
            validation_result=validation_result,
            readiness_result=readiness_result,
            warnings=readiness_result.warnings + solver_result.warnings,
            issues=all_issues,
            is_valid=True,
        )

    def regenerate_schedule(
        self, config: Optional[ScheduleGenerationConfig] = None
    ) -> ScheduleGenerationResult:
        """
        Regenerates an examination schedule following source data modifications.
        
        Loads fresh data from the database, executes the solver, validates the result,
        and creates a new ExamSchedule version without mutating historical records.
        """
        logger.info("Regenerating exam schedule with latest source data...")
        cfg = config or ScheduleGenerationConfig()
        if cfg.schedule_name is None:
            cfg.schedule_name = (
                f"Schedule {cfg.term_name} {cfg.academic_year} "
                f"(Regenerated-{datetime.now().strftime('%Y%m%d%H%M%S')})"
            )
        return self.generate_schedule(cfg)

    def _build_presentation_dtos(
        self,
        schedule_id: int,
        assignments: List[ExamAssignment],
        data: SchedulingProblemData,
    ) -> List[ScheduleAssignmentPresentationDTO]:
        """Constructs presentation-ready assignment DTOs from raw solver assignments."""
        dtos: List[ScheduleAssignmentPresentationDTO] = []
        for a in assignments:
            exam = data.exams.get(a.exam_id)
            room = data.rooms.get(a.room_id)
            slot = data.time_slots.get(a.time_slot_id)
            proctor = data.proctors.get(a.proctor_id)

            level_id = exam.academic_level_id if exam else 1
            lvl = data.academic_levels.get(level_id)
            level_code = lvl.code if lvl else f"LVL-{level_id}"
            level_name = lvl.name if lvl else level_code

            dto = ScheduleAssignmentPresentationDTO(
                schedule_id=schedule_id,
                exam_id=a.exam_id,
                course_code=exam.course_code if exam else f"EXAM-{a.exam_id}",
                course_title=exam.title if exam else "",
                academic_level_code=level_code,
                academic_level_name=level_name,
                exam_date=slot.exam_date if slot else datetime.now().date(),
                start_time=slot.start_time if slot else datetime.now().time(),
                duration_minutes=slot.duration_minutes if slot else 0,
                room_id=a.room_id,
                room_code=room.room_code if room else f"ROOM-{a.room_id}",
                room_capacity=room.capacity if room else 0,
                student_count=exam.student_count if exam else 0,
                proctor_id=a.proctor_id,
                proctor_name=proctor.proctor_name if proctor else a.proctor_id,
            )
            dtos.append(dto)

        return ScheduleGrouper.sort_assignments(dtos, by="date_time")


# Alias for compatibility with PROJECT_REFERENCE.md architectural guide
SchedulingService = ScheduleGenerationService

