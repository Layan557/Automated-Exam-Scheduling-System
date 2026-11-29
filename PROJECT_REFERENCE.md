to un# Automated Exam Scheduling System Using Constraint-Based Algorithm

## Master Project Reference & Architectural Guide

**Institution:** University of Hail — College of Computer Science and Software Engineering  
**Project Type:** University Graduation Project (Academic Year)  
**Role:** Senior Software Engineer & Technical Implementation Partner  
**Status:** Inception / Foundation Phase (Awaiting Weekly Prompts)

---

## 1. Executive Summary & Project Context

### 1.1 Purpose

The Examination Committee at the University of Hail currently relies on manual or semi-manual processes to generate comprehensive examination schedules. This project automates and optimizes this process by developing a modular, web-based, constraint-driven scheduling software system.

The system replaces manual examination timetable generation by solving multi-variable, highly constrained scheduling problems while:

- Strictly satisfying all operational **Hard Constraints (HC)**.
- Optimizing academic and institutional **Soft Constraints (SC)**.
- Providing an intuitive user interface for the Examination Committee to configure parameters, trigger generation, inspect timetables, analyze conflicts, and regenerate schedules upon data updates.

### 1.2 Academic & Engineering Standards

This is a senior university graduation project. The codebase and architecture must satisfy the following principles:

- **Zero Toy-Project Shortcuts:** Production-grade modularity, clean architecture, test-driven validation, and maintainability suitable for academic committee defense.
- **Explainability:** Clear, readable code, documented domain algorithms, and traceable decisions that can be presented in the graduation project thesis and viva.
- **No Deceptive Assertions:** Absolute truthfulness in benchmarking, testing, and data sourcing. Never fake solver execution, performance metrics, or data provenance.

---

## 2. Core System Objectives

1. **Comprehensive Data Management:** Store and manage examination entities, terms, and metadata.
2. **Curricular Course & Exam Management:** Manage course codes, exam titles, durations, and student cohorts.
3. **Academic Level Isolation:** Manage academic levels (years/semesters) to prevent student level conflicts.
4. **Student & Enrollment Tracking:** Track individual student enrollments to prevent overlapping exam assignments.
5. **Room & Resource Allocation:** Manage examination halls/rooms, physical seating capacities, and room availability.
6. **Proctor / Invigilator Management:** Manage faculty/proctor profiles, maximum workloads, and scheduling preferences.
7. **Proctor Availability:** Capture time-slot-specific availability and unviability for proctors.
8. **Time Slot & Period Definition:** Manage exam periods, dates, start times, end times, and duration limits.
9. **Automated Schedule Generation:** Generate complete, conflict-free schedules automatically via constraint programming.
10. **Constraint-Based Solver Integration:** Implement modern constraint satisfaction and optimization engines.
11. **Hard Conflict Elimination:** Guarantee 100% adherence to all defined operational hard constraints.
12. **Soft Constraint Optimization:** Minimize penalty scores regarding distribution, capacity efficiency, and workload balance.
13. **Administrative Review & Inspection:** Allow committee administrators to inspect schedules via timetables, room views, and proctor views.
14. **Persistent Schedule Storage:** Persist generated schedules, solver metadata, execution logs, and penalty scores in MySQL.
15. **Dynamic Regeneration:** Support iterative regeneration and recalculation when source constraints or enrollments change.
16. **Diagnostic Explanations:** Provide human-readable diagnostic reports when problems are infeasible or contain bottlenecks.

---

## 3. Technology Stack & Technical Constraints

| Layer                 | Selected Technology          | Usage Rules & Guidelines                                                                                                                                   |
| :-------------------- | :--------------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Language**          | **Python 3.10+**             | Strict type hinting, standard library focus, PEP 8 compliance, clean error handling.                                                                       |
| **Constraint Solver** | **Google OR-Tools (CP-SAT)** | Primary solver. Must be abstracted behind an interface/service layer to allow engine swapping (e.g., OptaPy) without altering the rest of the application. |
| **Database**          | **MySQL 8.0+**               | Relational schema with primary keys, foreign keys, unique constraints, indices, and transactions.                                                          |
| **Web Interface**     | **Streamlit**                | Multi-page, clean administrative dashboard. UI code must strictly communicate through service layers—no direct SQL or solver logic inside UI components.   |
| **Data Processing**   | **Python stdlib + pandas**   | `pandas` is permitted solely for data transformation, ingestion, and tabular reporting where clarity improves.                                             |
| **Testing**           | **pytest**                   | Unit tests, constraint validation tests, post-solution validators, and end-to-end integration workflows.                                                   |
| **Environment**       | **python-dotenv, venv**      | Strict isolation of database credentials and configuration parameters via `.env`.                                                                          |

### Prohibited Dependencies

Do **not** introduce:

- Unrequested web frameworks (Django, FastAPI, Flask) unless explicitly instructed.
- Heavy enterprise middleware (Celery, Redis, RabbitMQ, Kafka).
- Containerization or cloud orchestration (Docker, Kubernetes) unless explicitly requested.
- Hardcoded secrets or credentials committed to Git.

---

## 4. Benchmark Dataset & Data Engineering Rules

### 4.1 Primary Benchmark: ITC 2007 Examination Timetabling Dataset

The system adopts the **International Timetabling Competition (ITC 2007) - Track 1 (Examination Timetabling)** dataset as its scientific benchmark baseline.

Source benchmark data includes:

- **Exams:** Identification, durations, student enrollment count.
- **Students / Enrollments:** Direct mapping between student IDs and registered exams.
- **Periods / Time Slots:** Dates, start times, durations, period penalty weights.
- **Rooms:** Room identifiers, capacities, room penalty weights.
- **Institutional Constraints:** Period exclusion constraints, coincidence constraints, after-period requirements, exclusive room requirements.

### 4.2 Supplemental & Synthetic Data Boundary

ITC 2007 does **not** natively define:

1. Academic Levels (e.g., Year 1, Year 2, Semester 1, Semester 2).
2. Proctors / Invigilators.
3. Proctor Availability per Time Slot.

> [!IMPORTANT]
> **Strict Data Provenance Protocol:**
>
> - Never state or imply that academic levels or proctors originate from the ITC 2007 benchmark.
> - Maintain clear separation across three data tiers:
>   1. `data/raw/`: Original, unmodified ITC 2007 benchmark files.
>   2. `data/processed/`: Deterministically parsed and transformed datasets.
>   3. `data/supplemental/`: Synthetic or institution-specific supplemental datasets (academic levels, proctors, proctor availability).
> - Every transformation must be reproducible using automated Python scripts in `scripts/`.
> - Validate all input data for null values, foreign key integrity, capacity bounds, and period durations. Never silently drop invalid rows.

---

## 5. End-to-End Data Flow

```mermaid
flowchart TD
    subgraph Data Layer
        A[ITC 2007 Raw Benchmark Files] --> B[Dataset Parser & Ingestion Scripts]
        C[Supplemental Data: Levels, Proctors, Availability] --> B
        B --> D[Data Integrity Validation]
        D --> E[Transformation & Normalization]
        E --> F[(MySQL Database)]
    end

    subgraph Core Engine
        F --> G[Scheduling Service & Repository]
        G --> H[Problem Instance Loader]
        H --> I[Constraint Validation Pre-Check]
        I --> J[Solver Abstraction Layer]
        J --> K[Google OR-Tools CP-SAT Model]
        K --> L[Solver Execution & Optimisation]
        L --> M[Structured Solution Output]
        M --> N[Independent Post-Solution Validator]
    end

    subgraph Presentation & Review
        N -->|Valid Solution| O[(Save ExamSchedule to Database)]
        N -->|Violations Found| P[Conflict & Infeasibility Diagnostics]
        O --> Q[Streamlit Administrative UI]
        P --> Q
        Q -->|Modify Data / Parameters| G
    end
```

---

## 6. Conceptual Domain & Relational Model

The domain architecture avoids excessive over-normalization while preserving referential integrity:

1. **`User`**: System administrators and Examination Committee assistants (`id`, `username`, `password_hash`, `role`, `created_at`).
2. **`AcademicLevel`**: College academic levels/cohorts (`id`, `code`, `name`, `year_number`, `semester`).
3. **`Course` / `Exam`**: Subject examination instances (`id`, `course_code`, `title`, `academic_level_id`, `duration_minutes`, `student_count`, `is_active`).
4. **`Student`**: Student entity (`id`, `student_number`, `name`).
5. **`Enrollment`**: Bridge table connecting students to exams (`id`, `student_id`, `exam_id`).
6. **`Room`**: Physical examination venue (`id`, `room_number`, `building`, `capacity`, `is_active`).
7. **`TimeSlot`**: Official exam period (`id`, `exam_date`, `start_time`, `end_time`, `duration_minutes`, `penalty_weight`).
8. **`Proctor`**: Faculty invigilators (`id`, `employee_id`, `name`, `email`, `department`, `max_duties`).
9. **`ProctorAvailability`**: Availability matrix (`id`, `proctor_id`, `time_slot_id`, `is_available`).
10. **`ExamSchedule`**: Master generated schedule session (`id`, `term_name`, `solver_status`, `objective_score`, `created_at`).
11. **`ScheduleAssignment`**: Individual slot-room-exam-proctor assignments (`id`, `schedule_id`, `exam_id`, `room_id`, `time_slot_id`, `proctor_id`).
12. **`InstitutionalConstraint`**: Native benchmark and institutional rules (`id`, `constraint_type`, `exam_a_id`, `exam_b_id`, `time_slot_id`, `room_id`).

---

## 7. Constraint Catalog

### 7.1 Hard Constraints (HC) — Zero Violations Permitted

A schedule is mathematically invalid if any hard constraint is breached:

- **HC1 (Room Exclusivity):** A room can host at most one exam during any given time slot ($Room \times TimeSlot$ uniqueness).
- **HC2 (Proctor Exclusivity):** A proctor cannot be assigned to more than one exam in the same time slot ($Proctor \times TimeSlot$ uniqueness).
- **HC3 (Academic Level Isolation):** Courses belonging to the same academic level cannot be scheduled in the same time slot (prevents batch-level schedule collisions).
- **HC4 (Room Capacity):** The seating capacity of an assigned room must be $\ge$ the total number of enrolled students taking the exam.
- **HC5 (Period Duration):** The duration of an exam must be $\le$ the operational duration of the assigned time slot.
- **HC6 (Proctor Availability):** Proctors can only be scheduled into time slots where their availability flag is active.
- **HC7 (Period Eligibility / Constraints):** An exam must only be assigned to periods permitted by institutional rules (e.g., ITC2007 `AFTER`, `EXCLUSION`).
- **HC8 (Room Eligibility):** A room can only be used if active and suitable for the exam (e.g., ITC2007 `ROOM_EXCLUSIVE`).
- **HC9 (Student Clash-Free):** No individual student can be assigned to multiple exams scheduled in the same time slot (derived from student enrollments).

### 7.2 Soft Constraints (SC) — Penalty Minimization

Soft constraints define schedule quality and are optimized through the objective function:

- **SC1 (Exam Spread):** Evenly distribute examinations across the examination period window to avoid student fatigue.
- **SC2 (Seating Efficiency):** Minimize wasted capacity by allocating exams to appropriately sized rooms.
- **SC3 (Proctor Workload Balance):** Distribute proctoring duties equitably among all available faculty members.
- **SC4 (Consecutive Exam Avoidance):** Minimize occurrences of students having two exams in consecutive time slots or on the same calendar day.
- **SC5 (Benchmark Period Penalties):** Adhere to ITC 2007 specified period penalties.
- **SC6 (Benchmark Room Penalties):** Adhere to ITC 2007 specified room preferences and penalties.

> [!CAUTION]
> **Cardinal Optimization Rule:**
> Soft constraints must **never** take precedence over or relax any Hard Constraint. Feasibility always supersedes optimization score.

---

## 8. Target Directory & Package Structure

```text
Final Project/
│
├── app/
│   ├── __init__.py
│   ├── config/             # Database settings, solver hyperparameters, constants
│   │   ├── __init__.py
│   │   ├── database.py
│   │   └── settings.py
│   ├── models/             # Domain dataclasses / ORM models
│   │   ├── __init__.py
│   │   ├── domain.py
│   │   └── entities.py
│   ├── repositories/       # MySQL persistence and data access logic
│   │   ├── __init__.py
│   │   ├── base_repository.py
│   │   ├── exam_repository.py
│   │   ├── room_repository.py
│   │   └── schedule_repository.py
│   ├── services/           # High-level business logic
│   │   ├── __init__.py
│   │   ├── data_service.py
│   │   └── scheduling_service.py
│   ├── scheduling/         # Constraint engine and solver abstraction
│   │   ├── __init__.py
│   │   ├── base_solver.py  # Abstract base solver interface
│   │   ├── ortools_solver.py # Google OR-Tools CP-SAT implementation
│   │   └── problem_instance.py # Clean solver input representation
│   ├── validation/         # Pre-check and post-solution validators
│   │   ├── __init__.py
│   │   ├── pre_solver_validator.py
│   │   └── post_solver_validator.py
│   ├── ui/                 # Streamlit pages and dashboard views
│   │   ├── app.py          # Streamlit root application
│   │   ├── pages/          # Management and review pages
│   │   └── components/     # Reusable UI widgets and timetable grids
│   └── utils/              # Helper utilities, logger, time utilities
│       ├── __init__.py
│       └── logger.py
│
├── data/
│   ├── raw/                # Unmodified ITC 2007 benchmark files
│   ├── processed/          # Clean, parsed dataset exports (CSV/JSON/Parquet)
│   └── supplemental/       # Synthetic data (proctors, academic levels, availability)
│
├── scripts/                # Standalone data conversion, DB seeding, ingestion scripts
│   ├── parse_itc2007.py
│   ├── generate_supplemental_data.py
│   └── seed_database.py
│
├── tests/                  # Automated test suite
│   ├── unit/
│   ├── integration/
│   └── constraints/        # Dedicated constraint violation and rejection tests
│
├── docs/                   # Architectural decisions, data dictionary, user guides
│   ├── data_dictionary.md
│   ├── hard_constraints.md
│   └── solver_model.md
│
├── .env.example            # Environment configuration template
├── .gitignore              # Git ignore rules
├── requirements.txt        # Pinned Python package dependencies
├── PROJECT_REFERENCE.md    # This master reference document
└── README.md               # Repository documentation and run instructions
```

---

## 9. Scheduler Architecture & Solver Lifecycle

The scheduler strictly decouples solver mathematics from persistence and user presentation:

```
[Load Problem Instance]
         ↓
[Validate Input Feasibility (Pigeonhole pre-checks, duration checks)]
         ↓
[Build Mathematical Model (Variables, Hard Constraints, Objective Function)]
         ↓
[Invoke CP-SAT Solver with Time Limits & Worker Parameters]
         ↓
[Extract Solution: Status, Variable Bindings, Metrics]
         ↓
[Run Independent Post-Solution Validator (Check HC1-HC9 directly on assignments)]
         ↓
[Return Structured SchedulingResult Entity]
```

### Result Schema Contract

Every scheduling run returns a typed `SchedulingResult` containing:

- `status`: `OPTIMAL`, `FEASIBLE`, `INFEASIBLE`, or `UNKNOWN`.
- `execution_time_seconds`: Floating-point duration.
- `objective_value`: Numeric score indicating soft constraint optimization penalty.
- `assignments`: List of verified assignments (`exam_id`, `room_id`, `time_slot_id`, `proctor_id`).
- `violations`: List of any detected constraint violations (must be empty for valid solutions).
- `metrics`: Dictionary detailing capacity utilization, proctor load variance, and distribution metrics.

> [!IMPORTANT]
> **Independent Post-Solution Validation:**  
> Never assume a solver-generated timetable is valid based solely on solver return flags. Always run an independent post-solution validator that inspects all assignments against the hard constraint logic.

---

## 10. Weekly Iterative Implementation Protocol

To guarantee steady progress, maintainable architecture, and defense-ready documentation:

### Workflow Rules for Every Weekly Prompt

1. **Inspect First:** Check the current codebase and database state before proposing or writing code.
2. **Preserve Integrity:** Never break, overwrite, or delete working components from previous weeks.
3. **Strict Scope Control:** Focus solely on the prompt's defined weekly scope; do not jump ahead to future features unless foundational.
4. **Working Software:** Deliver real, runnable Python code with error handling and typing. No mock pseudo-code.
5. **Rigorous Verification:** Run relevant unit tests and integration scripts before completing the turn.
6. **Documentation Synchronization:** Update project reference notes and Markdown documentation as features land.

### Weekly Closeout Report Format

At the conclusion of each weekly implementation phase, report back with:

- **A. What was implemented** (features, services, models)
- **B. Files created** (exact paths)
- **C. Files modified** (exact paths and reasons)
- **D. Commands required** (migrations, seeders, test invocations)
- **E. Tests executed** (specific test classes and functions)
- **F. Test results** (pass/fail status and coverage highlights)
- **G. Known limitations** (pending constraints or future scope)
- **H. Decisions made** (architectural or algorithmic trade-offs)
- **I. What is ready for the next week** (handoff state)

---

## 11. Current Project State

- **Phase:** Week 10 Complete — Authentication and Data Management User Interface.
- **Repository State:**
  - Robust OOP ITC 2007 parser (`app/data/itc_parser.py`)
  - Semantic and boundary validator (`app/data/validators.py`)
  - Canonical relational CSV/JSON transformer (`app/data/transformers.py`)
  - Deterministic supplemental data generator (`app/data/supplemental_generator.py`)
  - Cross-entity relational combined validator (`app/data/combined_validator.py`)
  - Configuration management (`app/config/settings.py`, `.env.example`, `.env`)
  - Structured application logging (`app/utils/logger.py`)
  - Resilient database connection foundation & health-check (`app/config/database.py`, `scripts/check_db.py`)
  - 12 SQLAlchemy 2.0 declarative domain models (`app/models/`)
  - Repository layer with 10 specialized repositories (`app/repositories/`)
  - Complete business service layer with 12 services (`app/services/`)
  - Solver-ready decoupled DTO problem representation (`app/scheduling/problem_instance.py`)
  - In-memory conflict matrix and availability graph compiler (`app/services/scheduling_data_service.py`)
  - Pre-scheduling automated data readiness validator (`app/services/readiness_service.py`)
  - Data readiness diagnostic CLI (`scripts/check_scheduling_readiness.py`)
  - Schema initialization utility (`scripts/init_db.py`)
  - Safe transactional dataset import pipeline (`scripts/import_dataset.py`)
  - Database summary and reconciliation audit utility (`scripts/database_summary.py`)
  - Solver hyperparameter configuration model with constraint toggles (`app/scheduling/config.py`)
  - Decision variables, candidate domains, and indexing registry (`app/scheduling/variables.py`)
  - Mathematical model builder and exact-one-assignment CP-SAT formulation (`app/scheduling/model_builder.py`)
  - Modular hard constraint engines (`app/scheduling/constraints/`):
    - `room_constraints.py` (HC1 Room Collision, ROOM_EXCLUSIVE)
    - `proctor_constraints.py` (HC2 Proctor Collision, HC6 Proctor Availability)
    - `academic_constraints.py` (HC3 Academic Level Isolation)
    - `student_constraints.py` (HC9 Student Conflict Timetabling)
    - `benchmark_constraints.py` (EXAM_COINCIDENCE, EXCLUSION, AFTER Chronological Precedence)
  - Solution extraction engine (`app/scheduling/solution_extractor.py`)
  - Independent post-solution hard constraint validator (`app/scheduling/validators.py`)
  - Multi-criteria soft constraint optimization and scoring engine (`app/scheduling/objective.py`, `app/scheduling/score.py`)
  - Core Google OR-Tools CP-SAT scheduling solver with automatic post-solution validation (`app/scheduling/solver.py`)
  - Comprehensive pre-solve diagnostics & conflict reporting (`app/scheduling/diagnostics.py`)
  - Presentation DTOs, timetable multi-criteria grouping and sorting (`app/scheduling/presentation.py`)
  - Complete application schedule generation service (`app/services/schedule_generation_service.py`)
  - Timetable retrieval and historical session management service (`app/services/schedule_retrieval_service.py`)
  - Tabular CSV timetable export engine (`app/services/schedule_export_service.py`)
  - Salted bcrypt authentication and user management service (`app/services/auth_service.py`, `scripts/create_admin.py`)
  - Full-featured Streamlit web application (`streamlit_app.py`, `app/ui/`) with session management, role handling, live executive dashboard, course management, room management, time slot management, proctor management, and proctor availability matrix
  - Interactive Examination Schedule Generation UI (`app/ui/pages/schedule_generation.py`) with pre-solve diagnostics audit, solver scope controls, soft-constraint preference tuning (SC1–SC6), truthful progress tracking, and structured solver outcome cards
  - Multi-dimensional Timetable Inspector UI (`app/ui/pages/timetable.py`) with master chronological schedule, date & session grids, cohort level views, venue utilization tables, proctor duty rosters, interactive multi-field filters, and CSV export
  - Examination Schedule Run History and Audit Trail UI (`app/ui/pages/schedule_history.py`) with run inspection and run history CSV export
  - Non-destructive timetable regeneration workflow preserving historical database records
  - Comprehensive solver architecture & mathematical formulation guide (`docs/solver_design.md`)
  - Software architecture design document (`docs/architecture.md`)
  - Database schema and ERD specification (`docs/database_design.md`)
  - Formal constraints specification in `docs/constraints.md`
  - Formal system test plan (`docs/testing/test_plan.md`), defect log (`docs/testing/defect_log.md`), and test results report (`docs/testing/test_results.md`)
  - Automated system health check tool (`scripts/system_check.py`)
  - Full system regression test suite (`tests/test_week13_functional_and_constraints.py`)
  - Week reports (`docs/week2_report.md` through `docs/week13_report.md`)
  - 279 automated tests passing in `tests/` across 12 test suites (100% pass rate)
  - Week 14 Performance Evaluation & Empirical Benchmark Suite (`scripts/run_evaluation_experiments.py`)
  - Reproducible benchmark results and CSVs (`docs/evaluation/evaluation_runtime.csv`, `docs/evaluation/evaluation_penalties.csv`, `docs/evaluation/room_utilization.csv`, `docs/evaluation/proctor_workload.csv`, `docs/evaluation/results.md`)
  - Comprehensive Final Implementation Document (`docs/implementation_report.md` covering sections 13.1–13.10)
  - Comprehensive Final System Testing Document (`docs/testing_report.md` covering sections 14.1–14.9)
  - Final Application User Interface & Screen Index (`docs/screenshots/README.md`)
- **Status:** **ALL 14 PLANNED IMPLEMENTATION WEEKS COMPLETED SUCCESSFULLY.** System is fully implemented, empirically evaluated, tested at 100% pass rate (279/279 tests), documented, and ready for formal project defense.
