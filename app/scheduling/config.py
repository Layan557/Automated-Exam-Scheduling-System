"""
Solver Configuration Model
==========================
University of Hail — Automated Exam Scheduling System
Week 6 Implementation

Encapsulates all solver hyperparameters and execution settings
for Google OR-Tools CP-SAT without hard-coded constants.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class SoftConstraintWeights:
    """
    Centralized penalty weight hyperparameters for soft constraint optimization.
    
    Default weights are project configuration choices reflecting institutional
    priorities at the University of Hail (not theoretical absolutes):
      - student_consecutive: High priority (5) to protect student cognitive endurance.
      - proctor_balance: Moderate-high priority (2) to ensure fair faculty duty sharing.
      - day_distribution: Baseline priority (1) for even exam pacing across session days.
      - room_utilization: Baseline priority (1) to conserve auditorium seating slack.
      - period_penalty: Direct multiplier (1) for institutional period inconvenience.
      - room_penalty: Direct multiplier (1) for secondary room usage penalties.
    """
    day_distribution: int = 1
    room_utilization: int = 1
    proctor_balance: int = 2
    student_consecutive: int = 5
    period_penalty: int = 1
    room_penalty: int = 1

    def __post_init__(self) -> None:
        for attr, val in self.__dict__.items():
            if val < 0:
                raise ValueError(f"Penalty weight '{attr}' cannot be negative, got {val}")


@dataclass(frozen=True)
class SolverConfig:
    """
    Configuration hyperparameters for Google OR-Tools CP-SAT solver execution.
    
    Attributes:
        time_limit_seconds: Maximum wall-clock solving duration in seconds.
        num_workers: Number of parallel search workers (threads).
        random_seed: Deterministic random seed for reproducibility.
        log_search_progress: Whether OR-Tools emits search progress to stdout/logs.
        relative_gap_limit: Stopping tolerance for relative optimality gap (optional).
        stop_after_first_solution: If True, halts upon finding the first feasible solution.
        optimization_enabled: If True, optimizes soft constraints; if False, solves for feasibility only.
        weights: Configured penalty weights for the objective function.
    """
    time_limit_seconds: float = 300.0
    num_workers: int = 8
    random_seed: int = 42
    log_search_progress: bool = False
    relative_gap_limit: Optional[float] = None
    stop_after_first_solution: bool = False

    # Week 8 Optimization Mode & Weights
    optimization_enabled: bool = False
    weights: SoftConstraintWeights = field(default_factory=SoftConstraintWeights)

    # Week 7 Hard Constraint Toggles (All True by default)
    enable_hc1_room_collision: bool = True
    enable_hc2_proctor_collision: bool = True
    enable_hc3_level_conflict: bool = True
    enable_hc9_student_conflict: bool = True
    enable_benchmark_constraints: bool = True

    # Week 8 Soft Constraint Toggles (Active when optimization_enabled is True)
    enable_sc1_day_distribution: bool = True
    enable_sc2_room_utilization: bool = True
    enable_sc3_proctor_balance: bool = True
    enable_sc4_student_consecutive: bool = True
    enable_sc5_period_penalty: bool = True
    enable_sc6_room_penalty: bool = True

    def __post_init__(self) -> None:
        if self.time_limit_seconds <= 0.0:
            raise ValueError(f"time_limit_seconds must be positive, got {self.time_limit_seconds}")
        if self.num_workers < 1:
            raise ValueError(f"num_workers must be at least 1, got {self.num_workers}")

