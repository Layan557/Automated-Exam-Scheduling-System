# Week 9 Progress Report — Complete Schedule Generation and Conflict Reporting

**Project:** Automated Examination Timetabling System Using Constraint-Based Optimization (OR-Tools CP-SAT)  
**Institution:** University of Hail — College of Computer Science and Software Engineering  
**Academic Year:** Graduation Project (Week 9)  
**Document Status:** Complete & Verified

---

## 1. Week 9 Summary

Week 9 elevates the constraint programming solver developed in Weeks 6–8 into a complete, application-level scheduling service. It bridges MySQL relational persistence, dataset readiness verification, pre-solve diagnostic conflict analysis, CP-SAT solver execution, independent post-solution validation, transactional database persistence, historical run tracking, timetable retrieval, multi-dimensional grouping, and CSV export.

### Core Deliverables

1. **Application-Level Schedule Generation Service (`ScheduleGenerationService`):**
   - Implements `generate_schedule(config)` and `regenerate_schedule(config)`.
   - Cleanly decoupled from UI/Streamlit dependencies.
   - Preserves `SchedulingService` architectural alias for backward compatibility.
2. **Structured End-to-End Scheduling Workflow:**
   - 10-step sequential generation pipeline.
   - Enforces the cardinal rule: **Never save an invalid schedule as a successful schedule.**
3. **Pre-Solve Diagnostics & Conflict Engine (`PreSolveDiagnostics`, `SchedulingIssue`):**
   - High-performance analytical checks prior to CP-SAT model building.
   - Detects room capacity overflows, duration breaches, proctor quota deficits, academic cohort pigeonhole impossibilities, student conflict pigeonhole impossibilities, and contradictory benchmark rules.
   - Categorizes issues across `DATA_ERROR`, `CAPACITY_ERROR`, `AVAILABILITY_ERROR`, `CONSTRAINT_ERROR`, `SOLVER_ERROR`, and `INFEASIBLE_PROBLEM` with `CRITICAL`, `ERROR`, `WARNING`, and `INFO` severities.
4. **Comprehensive Solver Status Handling:**
   - Transparent handling of `OPTIMAL`, `FEASIBLE`, `INFEASIBLE`, `UNKNOWN` (timeout), and `MODEL_INVALID`.
   - Clear distinction between known data/capacity validation errors and solver-reported mathematical infeasibility.
5. **Schedule Persistence Model & Versioning History:**
   - Enhanced `ExamSchedule` parent metadata entity with `is_valid`, `optimization_enabled`, and `notes`.
   - `ScheduleAssignment` child allocations linked with foreign keys and CASCADE delete.
   - Historical schedule runs preserved without destructive overwriting.
   - Automatic identification of latest valid schedule.
6. **Presentation Tier DTOs & Timetable Grouping (`ScheduleRetrievalService`, `ScheduleGrouper`):**
   - Eagerly hydrated `ScheduleAssignmentPresentationDTO` containing course titles, venue codes, and faculty names.
   - Multi-dimensional grouping by date, time slot, academic level, venue, and proctor.
   - Standardized multi-key sorting (date-time, course, room, proctor).
7. **CSV Export Foundation (`ScheduleExportService`):**
   - Standardized comma-separated values (CSV) export for schedule assignments and run summaries.
   - Compliant with tabular reporting guidelines.
8. **End-to-End Test Suite (`tests/test_week9_schedule_generation.py`):**
   - 29 automated tests verifying full lifecycle, failure rejection, rollback protection, and export accuracy.

---

## 2. End-to-End Workflow Architecture

```mermaid
flowchart TD
    subgraph Input Phase
        A[Relational MySQL Database] -->|Session| B[SchedulingDataService]
        B --> C[ProblemInstance DTO]
        D[Optional Direct DTO] --> C
    end

    subgraph Validation Phase
        C --> E[DataReadinessService Audit]
        C --> F[PreSolveDiagnostics Analysis]
        E & F --> G{Blocking Issues Found?}
        G -->|Yes: CRITICAL / ERROR| H[Return INVALID_INPUT Result<br/>Halt Solver & Persist Nothing]
    end

    subgraph Solving Phase
        G -->|No: Clean Data| I[Build CP-SAT Model & Apply Constraints]
        I --> J[Invoke Google OR-Tools CpSolver]
        J --> K{Solver Status}
        K -->|INFEASIBLE| L[Return INFEASIBLE Result<br/>Do Not Persist]
        K -->|UNKNOWN / TIMEOUT| M[Return TIMEOUT Result<br/>Do Not Persist]
        K -->|MODEL_INVALID| N[Return ERROR Result<br/>Do Not Persist]
        K -->|OPTIMAL or FEASIBLE| O[Extract Assignments]
    end

    subgraph Verification & Persistence
        O --> P[Independent Post-Solution Validator<br/>Check HC1-HC9 Directly]
        P --> Q{Violations == 0?}
        Q -->|Violations Found| R[Return FAILED Result<br/>Do Not Persist]
        Q -->|Valid: Zero Violations| S[Calculate Soft Constraint Penalties]
        S --> T[Persist ExamSchedule & ScheduleAssignments]
        T --> U[Assemble Presentation DTOs & Summary]
        U --> V[Return SUCCESS / FEASIBLE Result]
    end
```

---

## 3. Solver Status Handling Protocol

| Solver Status     | Application Result Status | Persistence Behavior  | Message & Administrative Reporting                                                                                                                        |
| :---------------- | :------------------------ | :-------------------- | :-------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **OPTIMAL**       | `SUCCESS`                 | Persisted to Database | "Optimal schedule generated and validated with zero hard-constraint violations."                                                                          |
| **FEASIBLE**      | `FEASIBLE`                | Persisted to Database | "Feasible schedule generated and validated with zero hard-constraint violations (solution is feasible but not proven mathematically optimal)."            |
| **INFEASIBLE**    | `INFEASIBLE`              | **NOT Persisted**     | "Schedule generation failed: problem is mathematically infeasible under current constraints." Detailed issue suggesting constraint relaxation.            |
| **UNKNOWN**       | `TIMEOUT`                 | **NOT Persisted**     | "No conclusive solution was obtained within configured time limit (X.Xs)." Detailed issue suggesting increasing time limit or switching to feasible mode. |
| **MODEL_INVALID** | `ERROR`                   | **NOT Persisted**     | "Schedule generation failed due to technical model error: {details}." Diagnostic issue for developer inspection.                                          |

---

## 4. Pre-Solve Diagnostics & Conflict Reporting

The diagnostic engine (`app/scheduling/diagnostics.py`) evaluates the problem instance against formal operational bounds before launching CP-SAT:

1. **Room Capacity Bounds ($|S_e| \le \max_{r} \text{Cap}_r$):** Detects if any exam's enrollment exceeds the single largest room venue in the institution.
2. **Period Duration Bounds ($D_e \le \max_{s} \text{Dur}_s$):** Detects if any exam's duration exceeds the longest scheduled examination period.
3. **Cumulative Venue Capacity ($|\mathcal{E}| \le |\mathcal{R}| \times |\mathcal{S}|$):** Detects if the total number of exams exceeds the maximum theoretical slots in the timetable grid.
4. **Proctor Quota Sufficiency ($\sum_{p} \text{MaxDuties}_p \ge |\mathcal{E}|$):** Verifies faculty supervision duty capacity is mathematically sufficient to invigilate all exams.
5. **Academic Level Pigeonhole Principle ($|\mathcal{E}_L| \le |\mathcal{S}|$):** Under HC3 (Cohort Isolation), no two exams of the same academic level may share a slot. If $|\mathcal{E}_L| > |\mathcal{S}|$, the problem is provably impossible.
6. **Student Conflict Pigeonhole Principle ($|\mathcal{E}_s| \le |\mathcal{S}|$):** Under HC9, a student cannot take multiple exams in the same slot. If an individual student is enrolled in more exams than available slots, the problem is provably impossible.
7. **Contradictory Benchmark Rules:** Detects if an exam pair is simultaneously tagged with `EXAM_COINCIDENCE` and `EXCLUSION`, or if coincident exams share an academic level (HC3 collision).

All diagnostics generate typed `SchedulingIssue` objects specifying `code`, `category`, `severity`, `message`, `related_entities`, and `suggested_action`.

---

## 5. Schedule Persistence & History Model

The relational persistence schema is structured around a parent-child relationship:

- **`ExamSchedule` (Parent Run):**
  - `id`: Auto-incrementing primary key identifying the run session.
  - `name`: User or auto-generated session title (e.g. `Schedule Finals 2025-2026 (OPTIMAL-20261031)`).
  - `academic_year`: Target academic year (e.g. `2025-2026`).
  - `term`: Target academic term (e.g. `Term 1`).
  - `status`: Solver completion status (`OPTIMAL`, `FEASIBLE`).
  - `objective_score`: Minimized weighted soft constraint penalty.
  - `wall_time_seconds`: Solver execution duration in seconds.
  - `conflict_count`: Verified hard constraint violations (must be 0).
  - `is_valid`: Boolean flag confirming independent post-solution validity.
  - `optimization_enabled`: Boolean flag indicating if soft optimization was active.
  - `created_at`: Automatic timestamp of generation.
- **`ScheduleAssignment` (Child Allocation):**
  - `id`: Primary key.
  - `schedule_id`: Foreign key referencing `ExamSchedule.id` with `ON DELETE CASCADE`.
  - `exam_id`: Foreign key referencing `Exam.id`.
  - `room_id`: Foreign key referencing `Room.id`.
  - `time_slot_id`: Foreign key referencing `TimeSlot.id`.
  - `proctor_id`: Foreign key referencing `Proctor.id`.
  - Unique constraint `uq_schedule_exam_once` on `(schedule_id, exam_id)`.

Regeneration creates a brand new `ExamSchedule` row, preserving historical runs for audit, comparison, and administrative review.

---

## 6. Schedule Presentation DTO & Grouping

The presentation layer decouples database ORM sessions from UI and export consumers:

```python
@dataclass
class ScheduleAssignmentPresentationDTO:
    schedule_id: int
    exam_id: int
    course_code: str
    course_title: str
    academic_level_code: str
    academic_level_name: str
    exam_date: date
    start_time: time
    duration_minutes: int
    room_id: int
    room_code: str
    room_capacity: int
    student_count: int
    proctor_id: Optional[str] = None
    proctor_name: Optional[str] = None
```

The `ScheduleGrouper` utility provides 5 primary timetable projections:

- `group_by_date`: Group assignments by examination date.
- `group_by_time_slot`: Group assignments by `(date, start_time)` period.
- `group_by_academic_level`: Group assignments by student progression cohort.
- `group_by_room`: Group assignments by venue / exam hall.
- `group_by_proctor`: Group assignments by invigilating faculty member.

---

## 7. CSV Export Foundation

`ScheduleExportService` formats schedule data into standard CSV:

```csv
exam_id,course_code,course_title,academic_level,exam_date,start_time,duration,room,room_capacity,student_count,proctor
1,CS-101,Computer Science 1,LVL-1,2026-06-01,09:00,120,HALL-1,50,40,Dr. Smith (P01)
```

Supports both in-memory string generation (`export_assignments_to_csv_string`) and direct file creation (`export_assignments_to_csv_file`).

---

## 8. Test Suite Verification

A total of **187 automated tests** pass with a 100% pass rate across the repository (158 prior tests + 29 new Week 9 tests):

| Test Suite File                           | Test Count | Focus Area                                           | Status          |
| :---------------------------------------- | :--------- | :--------------------------------------------------- | :-------------- |
| `tests/test_week3_foundation.py`          | 13         | Core entity models and domain invariants             | ✅ Passed       |
| `tests/test_database.py`                  | 24         | Schema migrations and SQLite/MySQL ORM               | ✅ Passed       |
| `tests/test_inspect_itc_dataset.py`       | 14         | ITC-2007 benchmark file inspection                   | ✅ Passed       |
| `tests/test_data_pipeline.py`             | 15         | Parsing, validation, and dataset generation          | ✅ Passed       |
| `tests/test_week5_services.py`            | 33         | Repositories, readiness, and data services           | ✅ Passed       |
| `tests/test_week6_solver.py`              | 20         | Model builder and CP-SAT solver engine               | ✅ Passed       |
| `tests/test_week7_hard_constraints.py`    | 22         | Hard constraint engines (HC1–HC9)                    | ✅ Passed       |
| `tests/test_week8_soft_constraints.py`    | 17         | Multi-objective soft constraint optimization         | ✅ Passed       |
| `tests/test_week9_schedule_generation.py` | **29**     | End-to-end service, diagnostics, persistence, export | ✅ Passed       |
| **Total**                                 | **187**    | **Entire System Test Suite**                         | **100% Passed** |
