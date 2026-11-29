"""
Scheduling and Optimization Package
===================================
University of Hail — Automated Exam Scheduling System
Week 6 Implementation

Contains Google OR-Tools CP-SAT formulation, solver interfaces,
model builders, decision variables, solution extractors, validators,
and result models for the Automated Exam Scheduling System.
"""

from app.scheduling.config import (
    SoftConstraintWeights,
    SolverConfig,
)
from app.scheduling.model_builder import (
    SchedulingModelBuilder,
    SchedulingModelContext,
)
from app.scheduling.objectives import add_soft_constraints_and_objective
from app.scheduling.score import (
    SoftConstraintScore,
    calculate_soft_constraint_score,
)
from app.scheduling.problem_instance import (
    AcademicLevelDTO,
    BenchmarkConstraintDTO,
    EnrollmentDTO,
    ExamDTO,
    ProctorAvailabilityDTO,
    ProctorDTO,
    RoomDTO,
    SchedulingProblemData,
    StudentDTO,
    TimeSlotDTO,
)
from app.scheduling.result import (
    ExamAssignment,
    ScheduleResult,
    SchedulingResult,
    SolverStatistics,
    SolverStatus,
)
from app.scheduling.solution_extractor import (
    SolutionExtractionError,
    SolutionExtractor,
)
from app.scheduling.solver import (
    ScheduleSolverSkeleton,
    SchedulingSolver,
)
from app.scheduling.validators import (
    HardConstraintValidationResult,
    HardConstraintValidator,
    HardConstraintViolation,
    StructuralSolutionValidator,
    ValidationResult,
    validate_hard_constraints,
    validate_solution,
)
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
from app.scheduling.variables import (
    CandidateAssignment,
    ExamDomain,
    SchedulingVariables,
)

__all__ = [
    # Solver & Configuration
    "SchedulingSolver",
    "ScheduleSolverSkeleton",
    "SolverConfig",
    "SoftConstraintWeights",
    "SoftConstraintScore",
    "calculate_soft_constraint_score",
    "add_soft_constraints_and_objective",
    # Model Building & Variables
    "SchedulingModelBuilder",
    "SchedulingModelContext",
    "SchedulingVariables",
    "CandidateAssignment",
    "ExamDomain",
    # Solution Extraction & Validation
    "SolutionExtractor",
    "SolutionExtractionError",
    "HardConstraintValidator",
    "HardConstraintViolation",
    "HardConstraintValidationResult",
    "StructuralSolutionValidator",
    "ValidationResult",
    "validate_hard_constraints",
    "validate_solution",
    # Constraints
    "add_room_collision_constraints",
    "add_room_exclusive_constraints",
    "add_proctor_collision_constraints",
    "add_proctor_availability_constraints",
    "add_academic_level_constraints",
    "add_student_conflict_constraints",
    "add_exam_coincidence_constraints",
    "add_exclusion_constraints",
    "add_after_constraints",
    # Results & Assignments
    "SchedulingResult",
    "ScheduleResult",
    "ExamAssignment",
    "SolverStatus",
    "SolverStatistics",
    # DTO Problem Data Models
    "SchedulingProblemData",
    "AcademicLevelDTO",
    "ExamDTO",
    "StudentDTO",
    "EnrollmentDTO",
    "RoomDTO",
    "TimeSlotDTO",
    "ProctorDTO",
    "ProctorAvailabilityDTO",
    "BenchmarkConstraintDTO",
]
