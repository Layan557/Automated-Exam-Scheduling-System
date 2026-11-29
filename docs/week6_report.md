# Week 6 Implementation Report: Core Constraint-Based Scheduling Model

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail (College of Computer Science & Software Engineering)  
**Phase:** Week 6 — Core Constraint-Based Scheduling Model  
**Date:** October 2026  
**Status:** Complete (107 Tests Passing, 100% Pass Rate)  

---

## 1. Executive Summary

During **Week 6**, the project implemented the mathematical and constraint programming foundation for the Automated Exam Scheduling System using **Google OR-Tools CP-SAT**.

Building upon the decoupled data structures developed in Week 5, Week 6 established the core scheduling engine that formulates, solves, extracts, and validates examination timetables. The primary objective was to ensure that **every examination receives exactly one valid time slot, one room, and one qualified proctor** while establishing a clean mathematical architecture.

Key achievements include:
- **Solver Architecture & Decoupling:** Implemented a pure, decoupled constraint engine in `app/scheduling/` that consumes `SchedulingProblemData` snapshots without querying MySQL, accessing raw files, or touching UI state.
- **Hybrid Decision-Variable Formulation:** Formulated a direct candidate assignment model ($x_{e, c} \in \{0, 1\}$) with channeled integer coordinate projections ($\text{Slot}_e, \text{Room}_e$), balancing linear expressiveness, manageable variable counts, and academic defense clarity.
- **Admissible Domain Precomputation:** Built transparent pre-filtering rules (DF-DUR, DF-CAP, DF-PROC) that prune over 95% of mathematically impossible combinations before solver variable instantiation.
- **Exact-One-Assignment Guarantee:** Enforced the foundational timetabling requirement ($\sum_{c \in \mathcal{C}_e} x_{e, c} = 1$) across all exams.
- **Result & Performance Metrics Models:** Created typed `SchedulingResult`, `ExamAssignment`, and `SolverStatistics` dataclasses capturing runtime telemetry, conflicts, and branches without inventing artificial soft scores.
- **Solution Extraction Engine:** Built `SolutionExtractor` to translate active CP-SAT variable bindings into immutable assignment objects with strict integrity checks.
- **Post-Solution Structural Validator:** Established `StructuralSolutionValidator` and `validate_solution` providing independent verification of timetable completeness, entity references, and physical domain boundaries.
- **Comprehensive Testing & Validation:** Added 24 new unit and integration tests covering feasible, infeasible, and boundary scenarios. The total test suite expanded from 83 to **107 passing tests** with zero regressions.

---

## 2. Objectives & Scope Discipline

| Objective | Status | Implementation Details |
|---|---|---|
| **Solver Architecture** | ✅ Completed | Refined [`app/scheduling/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/) with modular builder, variables, extractor, validator, and solver. |
| **Solver Input Contract** | ✅ Completed | Solver strictly consumes [`SchedulingProblemData`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/problem_instance.py) with zero database/UI dependencies. |
| **Decision Variables** | ✅ Completed | Designed and implemented candidate assignment Booleans $x_{e, c}$ and channeled integer variables in [`app/scheduling/variables.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/variables.py). |
| **Domain Precomputation** | ✅ Completed | Implemented DF-DUR, DF-CAP, and DF-PROC filtering rules in [`SchedulingModelBuilder.precompute_domains()`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/model_builder.py). |
| **Model Builder** | ✅ Completed | Implemented [`SchedulingModelBuilder`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/model_builder.py) to manage CP-SAT model creation and multidimensional indexing. |
| **Basic Assignment Rule** | ✅ Completed | Enforced $\sum_{c \in \mathcal{C}_e} x_{e, c} = 1$ for all examinations. |
| **Solver Status Model** | ✅ Completed | Extended [`SolverStatus`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/result.py) enum (`OPTIMAL`, `FEASIBLE`, `INFEASIBLE`, `UNKNOWN`, `MODEL_INVALID`). |
| **Solution Assignment Model**| ✅ Completed | Implemented immutable [`ExamAssignment`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/result.py) DTO. |
| **Solution Extraction** | ✅ Completed | Implemented [`SolutionExtractor`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/solution_extractor.py) with `SolutionExtractionError` guards. |
| **Structural Validation** | ✅ Completed | Implemented [`StructuralSolutionValidator`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/validators.py) and `validate_solution`. |
| **Controlled Tiny Datasets** | ✅ Completed | Created synthetic deterministic test fixtures (3 exams, 2 rooms, 3 slots, 3 proctors). |
| **Feasible & Infeasible Solving**| ✅ Completed | Verified that feasible instances solve to `OPTIMAL`/`FEASIBLE` and invalid instances yield `INFEASIBLE`. |
| **Solver Configuration** | ✅ Completed | Built [`SolverConfig`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/config.py) for time limits, worker threads, seeds, and search logs. |
| **Performance Metrics** | ✅ Completed | Captured wall time, CPU time, conflicts, branches, variables, constraints in [`SolverStatistics`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/result.py). |
| **Solver Documentation** | ✅ Completed | Authored comprehensive technical documentation in [`docs/solver_design.md`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/docs/solver_design.md). |

*Strict Scope Boundaries Maintained:* Multi-entity hard constraints (HC1 room double-booking, HC2 proctor double-booking, HC3 level isolation, HC9 student clashes) were not prematurely implemented; soft constraints (SC1–SC6) and objective function optimization remain deferred to Week 8; Streamlit UI timetable integration remains deferred to Week 9.

---

## 3. Architecture & Data Flow

```mermaid
flowchart TD
    subgraph Data_Preparation [Input Pipeline - Week 5]
        SPD[SchedulingProblemData Snapshot]
    end

    subgraph Solver_Configuration [Configuration]
        SC[SolverConfig: time_limit, workers, seed]
    end

    subgraph Model_Construction [SchedulingModelBuilder]
        SPD --> MB[SchedulingModelBuilder]
        SC --> MB
        MB --> DF[Domain Precomputation: DF-DUR, DF-CAP, DF-PROC]
        DF --> CV[Create CandidateAssignment Tuples]
        CV --> VAR[Create CP-SAT BoolVars: x_e_t_r_p]
        VAR --> CHAN[Channel Integer Coordinates: slot_e, room_e]
        CHAN --> REQ[Post Fundamental Assignment: sum x == 1]
    end

    subgraph ORTools_Engine [Google OR-Tools CP-SAT]
        REQ --> CPS[CpSolver.Solve]
    end

    subgraph Solution_Processing [Extraction & Independent Validation]
        CPS --> EXT[SolutionExtractor.extract]
        EXT --> VAL[StructuralSolutionValidator.validate]
        VAL --> RES[SchedulingResult DTO]
    end
```

---

## 4. Key Engineering & Modeling Decisions

### 4.1 Hybrid Decision-Variable Representation
We analyzed three candidate CP-SAT representations:
- **Approach A (Pure Integer Variables):** $\text{Slot}_e, \text{Room}_e, \text{Proctor}_e$. Required complex non-linear reified constraints for room and proctor exclusivity.
- **Approach B (Unpruned 4D Booleans):** $X_{e, t, r, p}$. Led to explosive variable counts ($54 \times 10^6$ variables for standard benchmarks).
- **Approach C (Chosen Hybrid):** Direct candidate assignment Booleans $x_{e, c} \in \{0, 1\}$ representing valid tuples $c = (e, t, r, p)$ combined with channeled integer coordinates:
  $$\text{Slot}_e = \sum_{c \in \mathcal{C}_e} t(c) \cdot x_{e, c}, \quad \text{Room}_e = \sum_{c \in \mathcal{C}_e} r(c) \cdot x_{e, c}$$
  This provides linear exact cover summations for exclusivity, preserves integer variables for precedence (`AFTER`), keeps active variable counts bounded, and offers superior explainability for academic project defense.

### 4.2 Transparent Precomputation Rules
Pre-filtering reduces the solver search space while maintaining complete visibility:
- **Rule DF-DUR (Duration):** Excludes periods where $\text{duration}(t) < \text{duration}(e)$.
- **Rule DF-CAP (Capacity):** Excludes rooms where $\text{capacity}(r) < \text{students}(e)$.
- **Rule DF-PROC (Availability):** Excludes proctors who are inactive or marked unavailable for period $t$.
If an exam has zero feasible candidates, the builder logs explicit diagnostic warnings and posts $0 == 1$ into CP-SAT to guarantee a provable `INFEASIBLE` status.

### 4.3 Clean Separation of Soft Optimization
In accordance with Week 6 requirements, soft-constraint optimization (SC1–SC6) was not implemented prematurely. The `objective_value` field on `SchedulingResult` defaults to `None`, avoiding synthetic or misleading metrics.

### 4.4 Backward Compatibility Preservation
`ScheduleSolverSkeleton` and `ScheduleResult` from Week 3 were maintained as compatibility adapters, ensuring that existing tests (`test_week3_foundation.py`) and UI entry points (`streamlit_app.py`) continue to function without disruption.

---

## 5. Verification & Testing

### 5.1 Test Execution Results
All **107 automated tests** across 6 test modules passed with zero errors and zero warnings:

```text
tests/test_data_pipeline.py ...............                              [ 14%]
tests/test_database.py ..........                                        [ 23%]
tests/test_inspect_itc_dataset.py ......................                 [ 44%]
tests/test_week3_foundation.py .............                             [ 56%]
tests/test_week5_services.py .......................                     [ 77%]
tests/test_week6_solver.py ........................                      [100%]

============================ 107 passed in 12.29s =============================
```

### 5.2 Week 6 Test Breakdown (24 Tests)
- **`TestSolverConfig` (3 tests):** Validates default hyperparameters, custom parameters, and boundary validation errors on invalid values.
- **`TestDomainPrecomputationAndFiltering` (4 tests):** Validates duration pruning (DF-DUR), capacity pruning (DF-CAP), proctor availability pruning (DF-PROC), and inactive proctor exclusion.
- **`TestSchedulingModelBuilder` (2 tests):** Validates model context assembly, variable creation, channeled integer variables, and assignment constraint formulation.
- **`TestSolutionExtractor` (2 tests):** Validates extraction error handling when 0 or multiple candidates are selected.
- **`TestStructuralSolutionValidator` (5 tests):** Validates structural correctness, missing exam detection, duplicate assignment detection, unknown foreign key references, and domain breach detection.
- **`TestTinyFeasibleProblem` (1 test):** Verifies end-to-end solve of a controlled 3-exam problem to `OPTIMAL`/`FEASIBLE` with 100% valid assignments.
- **`TestInfeasibleProblems` (3 tests):** Validates provable `INFEASIBLE` behavior when exam duration exceeds all slots, exam size exceeds all rooms, or proctors are unavailable.
- **`TestSolverEdgeCases` (2 tests):** Validates empty exam set behavior and deterministic seed repeatability.
- **`TestBackwardsCompatibility` (2 tests):** Validates `ScheduleSolverSkeleton` and `ScheduleResult` legacy properties.

---

## 6. Files Created and Modified

### Files Created
- [`app/scheduling/config.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/config.py)
- [`app/scheduling/variables.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/variables.py)
- [`app/scheduling/model_builder.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/model_builder.py)
- [`app/scheduling/solution_extractor.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/solution_extractor.py)
- [`app/scheduling/validators.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/validators.py)
- [`docs/solver_design.md`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/docs/solver_design.md)
- [`tests/test_week6_solver.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/tests/test_week6_solver.py)
- [`docs/week6_report.md`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/docs/week6_report.md)

### Files Modified
- [`app/scheduling/result.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/result.py)
- [`app/scheduling/solver.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/solver.py)
- [`app/scheduling/__init__.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/__init__.py)
- [`PROJECT_REFERENCE.md`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/PROJECT_REFERENCE.md)

---

## 7. Readiness for Week 7

The codebase is fully primed for **Week 7 (Hard Constraints Implementation: HC1–HC9 & Feasibility Engine)**:
1. **Indexed Lookups in Place:** `SchedulingVariables` already indexes candidate Booleans by `(slot_id, room_id)` and `(slot_id, proctor_id)`, enabling HC1 (room exclusivity) and HC2 (proctor exclusivity) to be implemented directly as:
   $$\sum_{c \in \mathcal{C}(t, r)} x_c \le 1, \quad \sum_{c \in \mathcal{C}(t, p)} x_c \le 1$$
2. **Channeled Integer Variables Ready:** `slot_vars[e]` is instantiated for every exam, allowing direct linear posting of student conflicts ($\text{Slot}_{e_1} \ne \text{Slot}_{e_2}$) and benchmark institutional ordering (`AFTER`: $\text{Slot}_{e_a} > \text{Slot}_{e_b}$).
3. **Validator Foundation Ready:** `StructuralSolutionValidator` provides the framework to register independent post-solution checks for HC1 through HC9.
