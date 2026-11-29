# Automated Exam Scheduling System Using Constraint-Based Algorithm

**University of Hail — College of Computer Science & Software Engineering**  
*Graduation Project (Academic Year 2025–2026)*

---

## 1. Project Overview

The **Automated Exam Scheduling System** is an intelligent decision-support software platform engineered for the University of Hail Examination Committee. It automates the generation of conflict-free, optimized examination timetables by modeling academic constraints as a combinatorial discrete optimization problem solved via **Google OR-Tools CP-SAT**.

The system replaces manual, error-prone timetabling with an automated pipeline that strictly satisfies 9 hard operational constraints (HC1–HC9) while optimizing 6 soft institutional quality criteria (SC1–SC6).

---

## 2. Technology Stack

- **Runtime:** Python 3.13
- **Optimization Engine:** Google OR-Tools CP-SAT (v9.15+)
- **Database Access:** SQLAlchemy 2.0 with PyMySQL driver
- **User Interface:** Streamlit (v1.64+)
- **Data Engineering:** pandas (v2.2+ / v3.0+)
- **Testing & Quality:** pytest (v9.1+)

---

## 3. Quick Start & Development Setup

### Step 1: Prerequisites
- Python 3.13 installed and accessible via PATH.
- (Optional for Week 3) MySQL Server 8.0+ running locally on port 3306.

### Step 2: Create and Activate Virtual Environment
```bash
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1

# Linux / macOS (Bash)
python3 -m venv .venv
source .venv/bin/activate
```

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 5: Initialize Database & Seed Master Data
```bash
# 1. Initialize Relational Schema (Creates all 12 tables)
python scripts/init_db.py --drop

# 2. Build Canonical Datasets from Raw Benchmarks
python scripts/build_dataset.py

# 3. Transactionally Import Canonical CSVs into Database
python scripts/import_dataset.py --reset

# 4. Bootstrap Default Administrator Credentials
python scripts/create_admin.py --username admin --email admin@uoh.edu.sa --password "AdminPassword2026!" --fullname "Head of Examination Committee"

# 5. Execute Comprehensive System Pre-Flight Diagnostic
python scripts/system_check.py
```

---

## 4. How to Run the System

### 4.1 One-Step Runner (`python run.py`) — Recommended

The easiest way to run the system is using the all-in-one pre-flight runner:

```bash
python run.py
```

This automated runner performs comprehensive verification before launching the application:
1. **Python Version Check:** Ensures Python >= 3.10 is active.
2. **Virtual Environment Detection:** Verifies your active virtual environment.
3. **Dependency Verification:** Verifies all packages in `requirements.txt` (Streamlit, OR-Tools, SQLAlchemy, PyMySQL, pandas, python-dotenv, pytest) and auto-installs any missing dependencies.
4. **Configuration Check:** Verifies `.env` exists (auto-generates from `.env.example` if missing).
5. **Canonical Dataset Check:** Confirms that processed CSV files exist (auto-generates them via `scripts/build_dataset.py` if missing).
6. **Database Probe:** Probes MySQL connectivity in a non-blocking diagnostic.
7. **App Launch:** Starts the Streamlit dashboard on `http://localhost:8501`.

*Options:*
```bash
python run.py --check-only    # Run all environment and prerequisite checks without launching the UI
python run.py --server.port 8502  # Pass custom arguments directly to Streamlit
```

---

### 4.2 Direct Streamlit Launch

Alternatively, you can launch Streamlit directly:

```bash
streamlit run streamlit_app.py
```

- **Local URL:** `http://localhost:8501`
- **Features Included:**
  - **System Overview & Diagnostics:** Real-time health check of Python runtime, Google OR-Tools CP-SAT engine, dataset artifacts, and MySQL database reachability.
  - **Dataset Inventory:** Summary metrics across exams, rooms, time slots, students, proctors, and academic levels.
  - **Constraint Specifications:** Complete formal catalog of Hard Constraints (HC1–HC9) and Soft Constraints (SC1–SC6).
  - **Schedule Generator View:** Interactive execution interface.

---

### 4.3 Run the Automated Test Suite (219 Tests)

To execute the test suite verifying all data processing, database models, CP-SAT solver formulations, hard constraint validators, services, and Streamlit user interfaces:

```bash
# Run all 219 tests across the repository
python -m pytest -v

# Run Week 11 Schedule UI and Integration tests (15 tests)
python -m pytest tests/test_week11_schedule_ui_and_integration.py -v

# Run Week 10 Authentication and Data Management UI tests (17 tests)
python -m pytest tests/test_week10_auth_and_ui.py -v

# Run Week 9 Schedule Generation Service tests (29 tests)
python -m pytest tests/test_week9_schedule_generation.py -v

# Run Week 8 Soft Constraints and Optimization tests (12 tests)
python -m pytest tests/test_week8_soft_constraints.py -v

# Run Week 7 Hard Constraints test suite (34 tests)
python -m pytest tests/test_week7_hard_constraints.py -v
```

---

### 4.4 Programmatic Solver Execution in Python

You can instantiate and execute the scheduling engine directly in Python using `SchedulingSolver` and `SchedulingProblemData`:

```python
from app.scheduling.config import SolverConfig
from app.scheduling.solver import SchedulingSolver
from app.services.scheduling_data_service import SchedulingDataService
# Optional: if using MySQL session:
# from app.config.database import get_db_session

# 1. Load Problem Instance (from database service or in-memory DTOs)
# with get_db_session() as session:
#     data_service = SchedulingDataService(session)
#     problem_data = data_service.load_problem_data()

# 2. Configure Solver Parameters
config = SolverConfig(
    time_limit_seconds=60.0,
    num_search_workers=8,
    log_search_progress=True,
    enable_hc1_room_collision=True,
    enable_hc2_proctor_collision=True,
    enable_hc3_level_conflict=True,
    enable_hc9_student_conflict=True,
    enable_benchmark_constraints=True,
)

# 3. Solve with Google OR-Tools CP-SAT
solver = SchedulingSolver(problem_data, config=config)
result = solver.solve()

# 4. Inspect Results & Hard Constraint Validation
print(f"Status: {result.status.name}")
print(f"Exams Scheduled: {len(result.assignments)}")
print(f"Wall-Clock Time: {result.metrics.wall_clock_time_seconds:.2f}s")
print(f"Post-Solution Valid: {result.validation_result.is_valid}")
print(f"Hard Violations: {result.validation_result.total_violations}")
```

---

### 4.5 Data Pipeline & Pre-Scheduling Diagnostics

Before scheduling, audit the data to confirm that all entity invariants, capacities, and relationship matrices satisfy CP-SAT solver requirements:

```bash
# Check scheduling data readiness
python scripts/check_scheduling_readiness.py

# Inspect raw ITC 2007 benchmark instance
python scripts/inspect_itc_dataset.py data/raw/itc2007/exam_comp_set1.exam

# Parse raw benchmark and generate canonical CSVs
python scripts/build_dataset.py

# Validate relational integrity and constraints across CSVs
python scripts/validate_dataset.py
```

---

### 4.6 Database Operations (MySQL)

When utilizing the persistent MySQL backend:

```bash
# Test connectivity to MySQL
python scripts/check_db.py

# Initialize all 12 relational database tables (--drop for clean recreate)
python scripts/init_db.py --drop

# Transactionally import canonical CSV datasets into MySQL
python scripts/import_dataset.py --reset

# Reconcile database record counts against source CSVs
python scripts/database_summary.py
```

---

## 5. Development & Operation Commands Reference

| Task | Command | Description |
|---|---|---|
| **System Health Check** | `python scripts/system_check.py` | Comprehensive pre-flight audit of Python, dependencies, DB, tables, and OR-Tools. |
| **All-in-One Runner** | `python run.py` | Validates environment, dependencies, dataset, and DB, then launches Streamlit. |
| **Run Streamlit App** | `streamlit run streamlit_app.py` | Launches the interactive web dashboard on `http://localhost:8501`. |
| **Run Test Suite** | `python -m pytest tests/ -v` | Executes all 279 unit, integration, and constraint tests across Weeks 1–13. |
| **Bootstrap Admin** | `python scripts/create_admin.py` | Creates initial administrator credentials for web dashboard login. |
| **Audit Readiness** | `python scripts/check_scheduling_readiness.py` | Audits database/data structures for CP-SAT solver readiness. |
| **Build Dataset** | `python scripts/build_dataset.py` | Parses raw ITC-2007 benchmark data, generates supplemental data, and exports canonical CSVs. |
| **Validate Dataset** | `python scripts/validate_dataset.py` | Audits relational foreign keys, capacity invariants, and integrity across CSVs. |
| **Inspect Raw Benchmark** | `python scripts/inspect_itc_dataset.py <path_to_exam>` | Analyzes raw `.exam` benchmark file and prints entity metrics. |
| **Probe Database** | `python scripts/check_db.py` | Tests connectivity to configured MySQL instance with non-blocking error diagnosis. |
| **Initialize Schema** | `python scripts/init_db.py [--drop]` | Creates all 12 relational database tables in MySQL. Use `--drop` for clean rebuild. |
| **Import Dataset** | `python scripts/import_dataset.py [--reset]` | Transactionally imports canonical processed & supplemental CSVs into database. |
| **Database Summary** | `python scripts/database_summary.py` | Produces table record counts and verifies 100% reconciliation against source CSVs. |

---

## 6. Repository Directory Layout

```
├── .env.example            # Environment variables template
├── .gitignore              # Version control exclusions
├── PROJECT_REFERENCE.md    # Master architectural & project reference
├── README.md               # Setup and development guide
├── requirements.txt        # Pinned project dependencies
├── streamlit_app.py        # Streamlit web application entry point
├── app/
│   ├── config/             # Settings dataclass & SQLAlchemy connection factory
│   ├── data/               # ITC-2007 parser, validators, and transformers
│   ├── models/             # Domain entities and ORM definitions
│   ├── repositories/       # Data access and repository interfaces
│   ├── scheduling/         # Google OR-Tools CP-SAT solver, models & validators
│   │   └── constraints/    # Modular constraint implementations (HC1–HC9, ITC rules)
│   ├── services/           # Application service orchestration & readiness checks
│   ├── ui/                 # Streamlit views, layouts, and components
│   ├── utils/              # Structured logging and helper utilities
│   └── validation/         # Schedule compliance and constraint auditors
├── data/
│   ├── raw/itc2007/        # Immutable ITC 2007 benchmark instances
│   ├── processed/          # Canonical relational CSV/JSON outputs
│   └── supplemental/       # Academic levels, proctors, and availability
├── docs/                   # Specifications, architecture, and weekly reports
├── scripts/                # CLI utilities (build, validate, inspect, check_db, etc.)
└── tests/                  # Automated pytest test suites (279 passing tests)
```

---

## 7. Constraints Overview

The scheduling engine implements:

- **Hard Constraints (HC1–HC11) — Mandatory Satisfaction:**
  - **HC1 (Room Collision):** A room can host at most one exam in any given period.
  - **HC2 (Student Collision):** A student cannot sit two exams at the same time.
  - **HC3 (Room Capacity):** Enrolled students must not exceed the capacity of the assigned room.
  - **HC4 (Exam Duration Fit):** Exam duration must not exceed the length of the assigned period.
  - **HC5 (Exactly-Once Assignment):** Every exam must be scheduled in exactly one time slot and room.
  - **HC6 (Proctor Availability):** Proctors can only be scheduled when marked available in that time slot.
  - **HC7 (Proctor Max Load):** A proctor cannot exceed their configured maximum examination duties.
  - **HC8 (Proctor Collision):** A proctor can supervise at most one exam in any given period.
  - **HC9 (Academic Level Collision):** Exams belonging to the same academic level cannot be scheduled simultaneously.
  - **HC10 (ITC Institutional Constraints):** Direct support for `AFTER`, `EXCLUSION`, and `EXAM_COINCIDENCE`.
  - **HC11 (Room Exclusive):** Certain exams require exclusive occupancy of their assigned venue.
- **Soft Constraints (SC1–SC6) — Multi-Objective Quality Optimization:**
  - **SC1 (Exam Spread):** Spreading student exams across distinct days.
  - **SC2 (Room Utilization):** Maximizing seating efficiency and minimizing wasted auditorium seats.
  - **SC3 (Proctor Workload Balance):** Equitable distribution of invigilator duties across faculty.
  - **SC4 (Consecutive Exams):** Penalizing back-to-back exams for students on the same calendar day.
  - **SC5 (Period Penalties):** Respecting institutional time preference costs.
  - **SC6 (Room Penalties):** Respecting secondary venue usage costs.

*Every generated schedule undergoes independent post-solution validation via `HardConstraintValidator` to guarantee 0 hard violations before being certified conflict-free.*

---

## 8. Documentation Index

- [`docs/implementation_report.md`](docs/implementation_report.md): **Final Comprehensive System Implementation Report (13.1–13.10)**.
- [`docs/testing_report.md`](docs/testing_report.md): **Final System Testing and Quality Assurance Report (14.1–14.9)**.
- [`docs/evaluation/results.md`](docs/evaluation/results.md): **Empirical Benchmark Evaluation & Results Report**.
- [`docs/screenshots/README.md`](docs/screenshots/README.md): **Final Application User Interface & Screen Index**.
- [`docs/architecture.md`](docs/architecture.md): Layered architecture, design principles, and boundaries.
- [`docs/database_design.md`](docs/database_design.md): Relational database schema, ERD, constraints, and indexes.
- [`docs/data_dictionary.md`](docs/data_dictionary.md): Comprehensive relational schema and entity data dictionary.
- [`docs/constraints.md`](docs/constraints.md): Formal mathematical constraint specifications.
- [`docs/solver_design.md`](docs/solver_design.md): Solver architecture, decision variable formulations, and CP-SAT model design.
- [`docs/supplemental_data.md`](docs/supplemental_data.md): Provenance, seeds, and methodology for supplemental data.
- [`docs/dataset_mapping.md`](docs/dataset_mapping.md): Mapping between ITC 2007 fields and project schemas.
- [`docs/dataset_selection.md`](docs/dataset_selection.md): Benchmark evaluation and selection justification.
- [`docs/week2_report.md`](docs/week2_report.md): Week 2 data engineering summary report.
- [`docs/week3_report.md`](docs/week3_report.md): Week 3 architecture and foundation summary report.
- [`docs/week4_report.md`](docs/week4_report.md): Week 4 database implementation and transactional import report.
- [`docs/week5_report.md`](docs/week5_report.md): Week 5 data access services and readiness audit report.
- [`docs/week6_report.md`](docs/week6_report.md): Week 6 core constraint-based scheduling model report.
- [`docs/week7_report.md`](docs/week7_report.md): Week 7 hard constraint implementation and validation report.
- [`docs/week8_report.md`](docs/week8_report.md): Week 8 soft constraint optimization and multi-criteria scoring report.
- [`docs/week9_report.md`](docs/week9_report.md): Week 9 schedule generation service and conflict diagnostics report.
- [`docs/week10_report.md`](docs/week10_report.md): Week 10 authentication and data management UI report.
- [`docs/week11_report.md`](docs/week11_report.md): Week 11 exam schedule generation and timetable inspector UI report.
- [`docs/week12_report.md`](docs/week12_report.md): Week 12 full system integration, error handling, and health check report.
- [`docs/week13_report.md`](docs/week13_report.md): Week 13 functional verification, constraint testing, and defect log report.
- [`docs/testing/test_plan.md`](docs/testing/test_plan.md): Formal test plan with scenario inputs, expected results, and execution statuses.
- [`docs/testing/defect_log.md`](docs/testing/defect_log.md): Defect registry tracking verified issues, root causes, and fixes.
- [`docs/testing/test_results.md`](docs/testing/test_results.md): Formal test results report with categorical breakdowns and metrics.
