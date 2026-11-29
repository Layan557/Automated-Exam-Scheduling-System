# Week 3 Implementation Report: Development Environment, Architecture & Project Foundation

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail (College of Computer Science & Software Engineering)  
**Phase:** Week 3 — Development Environment, Architecture & Project Foundation  
**Date:** September 2026  

---

## 1. Executive Summary

During **Week 3**, the project transitioned from raw data engineering into building the official software architecture and development environment. The application was structured into a clean, decoupled, layered Python architecture with well-defined boundaries.

Core dependencies (Streamlit, Google OR-Tools CP-SAT, SQLAlchemy 2.0, PyMySQL, pandas, and python-dotenv) were installed and verified in Python 3.13. Configuration management with safe defaults, structured logging, a resilient database connectivity foundation with non-crashing diagnostics, an OR-Tools CP-SAT solver skeleton, and a minimal Streamlit web application shell were all successfully implemented.

All dataset transformation pipelines and tests from Weeks 1 and 2 remain 100% functional, and the automated test suite was expanded to **50 passing tests** with zero regressions.

---

## 2. Objectives & Scope Discipline

| Objective | Status | Implementation Details |
|---|---|---|
| **Layered Project Architecture** | ✅ Completed | Refined `app/` into 9 decoupled packages with documented layer contracts. |
| **Dependency Management** | ✅ Completed | Pinned dependencies in `requirements.txt` and verified in Python 3.13. |
| **Configuration Management** | ✅ Completed | Implemented `Settings` dataclass loading from `.env` with fallback defaults. |
| **Structured Logging** | ✅ Completed | Implemented `app/utils/logger.py` with formatted non-flooding outputs. |
| **Database Connection Foundation** | ✅ Completed | Built SQLAlchemy 2.0 engine factory and safe, non-crashing diagnostic health-check. |
| **OR-Tools Foundation** | ✅ Completed | Implemented `ScheduleSolverSkeleton` and `ScheduleResult` interface models. |
| **Streamlit Web Shell** | ✅ Completed | Built `streamlit_app.py` with multi-page navigation and diagnostics view. |
| **Architecture Documentation** | ✅ Completed | Created `docs/architecture.md` detailing boundaries and data flows. |
| **Developer Commands & README** | ✅ Completed | Authored `README.md` with complete local setup and CLI guides. |
| **Automated Testing** | ✅ Completed | 50 tests passing across 3 test suites (`tests/`). |

*Strict Scope Boundaries Maintained:* No solver constraints, schedule generation logic, or full database CRUD screens were implemented ahead of their scheduled phases.

---

## 3. Layered Software Architecture Established

The system implements a clean separation of concerns as documented in [`docs/architecture.md`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/docs/architecture.md):

```
UI Layer (Streamlit)  ──>  Application Services Layer  ──>  Repositories (SQLAlchemy)
                                    │
                                    ├──> Scheduling Engine (Google OR-Tools CP-SAT)
                                    └──> Validation Layer (HC1–HC9 / SC1–SC6 Audits)
```

### Layer Packages & Responsibilities (`app/`)
- [`app/config/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/config/): Strongly typed configuration (`Settings`) and SQLAlchemy engine factory.
- [`app/data/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/data/): Reusable ITC-2007 parser, validators, relational CSV transformers, and supplemental data generators.
- [`app/models/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/): Domain entities, DTOs, and ORM mapping schemas.
- [`app/repositories/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/repositories/): Data access abstraction isolating database queries from UI and solver.
- [`app/services/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/services/): Orchestrates scheduling workflows, transaction boundaries, and use cases.
- [`app/scheduling/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/scheduling/): OR-Tools CP-SAT formulation, solver skeleton, and `ScheduleResult` models.
- [`app/validation/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/validation/): Pre-solve feasibility checks and post-solve constraint compliance auditors.
- [`app/ui/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/ui/): Streamlit layouts, visual components, and presentation logic.
- [`app/utils/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/utils/): Cross-cutting utilities and structured application logging.

*Boundary Rule Enforced:* The UI layer cannot directly execute raw SQL queries, parse benchmark files, or formulate solver constraints.

---

## 4. Dependencies & Runtime Environment

Dependencies were pinned in [`requirements.txt`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/requirements.txt) and verified in Python 3.13:

- **`streamlit>=1.32.0` (installed: `1.64.0`):** Interactive web dashboard framework.
- **`ortools>=9.9.0` (installed: `9.15.6755`):** Google OR-Tools CP-SAT optimization engine.
- **`sqlalchemy>=2.0.0` (installed: `2.0.54`):** Database ORM and connection pooling.
- **`pymysql>=1.1.0` (installed: `1.2.3`):** Pure-Python MySQL driver (no native C compiler required).
- **`pandas>=2.2.0` (installed: `3.0.6`):** Tabular data processing and export.
- **`python-dotenv>=1.0.0` (installed: `1.2.2`):** Environment configuration management.
- **`pytest>=8.0.0` (installed: `9.1.1`):** Testing framework.

---

## 5. Configuration & Logging Infrastructure

- **Environment Template ([`.env.example`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/.env.example)):** Documents MySQL database settings (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`), connection pool settings, and solver defaults.
- **Settings Module ([`app/config/settings.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/config/settings.py)):** Encapsulates configuration into a frozen, strongly typed dataclass. If `.env` is missing, it falls back to safe default values without raising exceptions.
- **Logging Module ([`app/utils/logger.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/utils/logger.py)):** Configures formatted application logging with timestamps, logger names, and severity levels while avoiding data flooding.

---

## 6. Database Connection Foundation & Resilient Health-Check

- **Engine Factory ([`app/config/database.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/config/database.py)):** Configures SQLAlchemy 2.0 with connection pooling (`pool_size=5`, `max_overflow=10`, `pool_pre_ping=True`).
- **Health-Check Function (`check_db_connection()`):** Connects with a strict 2-second timeout.
  - If connected: returns `(True, "Successfully connected to MySQL...")`.
  - If offline: catches `OperationalError` / timeout and returns `(False, diagnostic_error_message)` **without crashing the application**.
- **CLI Utility ([`scripts/check_db.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/scripts/check_db.py)):** Allows developers to run the health check directly from the command line.

---

## 7. Google OR-Tools CP-SAT Integration Foundation

- **Result Model ([`app/scheduling/result.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/scheduling/result.py)):** Defines `SolverStatus` enum (`OPTIMAL`, `FEASIBLE`, `INFEASIBLE`, `MODEL_INVALID`, `NOT_SOLVED`) and `ScheduleResult` dataclass.
- **Solver Skeleton ([`app/scheduling/solver.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/scheduling/solver.py)):**
  - Confirms runtime availability of `from ortools.sat.python import cp_model`.
  - Defines the `ScheduleSolverSkeleton` interface.
  - Verifies `CpModel()` and `CpSolver()` instantiation.
  - Clearly marked with architectural notices stating real constraints (HC1–HC9, SC1–SC6) will be formulated in Week 6+.

---

## 8. Streamlit Web Application Shell

- **Entry Point ([`streamlit_app.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/streamlit_app.py)):**
  - University of Hail examination branding and header.
  - Sidebar navigation:
    1. *System Overview & Diagnostics:* Real-time cards for Python version, OR-Tools CP-SAT status, dataset readiness, and interactive database health probe button.
    2. *Dataset Inventory:* Tabular summary of processed benchmark and supplemental data.
    3. *Constraint Specifications:* Quick reference to HC1–HC9 and SC1–SC6.
    4. *Schedule Generator:* Explicit development placeholder for Week 6+.

---

## 9. Developer CLI Commands & Workflow

All development commands are documented in [`README.md`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/README.md):

```bash
# 1. Install dependencies:
pip install -r requirements.txt

# 2. Build and validate canonical datasets:
python scripts/build_dataset.py
python scripts/validate_dataset.py

# 3. Test database connectivity (safe non-crashing probe):
python scripts/check_db.py

# 4. Run automated test suite:
python -m pytest tests/ -v

# 5. Launch Streamlit web dashboard:
streamlit run streamlit_app.py
```

---

## 10. Automated Testing & Verification Results

All 50 unit and integration tests across 3 test suites pass with 0 failures:

```
tests/test_inspect_itc_dataset.py ......................                 [ 44%]
tests/test_data_pipeline.py ...............                              [ 74%]
tests/test_week3_foundation.py .............                             [100%]

============================= 50 passed in 3.15s ==============================
```

- **`test_inspect_itc_dataset.py` (22 tests):** Validates raw benchmark readability, immutability, and metrics.
- **`test_data_pipeline.py` (15 tests):** Validates parser dataclasses, raw validation rules, CSV transformers, supplemental data coverage, and relational foreign keys.
- **`test_week3_foundation.py` (13 tests):** Validates default settings, missing `.env` fallback, logger output, database health check diagnostic behavior, OR-Tools skeleton instantiation, and Streamlit compilation.

---

## 11. Readiness for Week 4

With the development environment, architecture, and foundational modules established, the codebase is ready for **Week 4 (Relational Database Design, DDL Migrations, and Database Seeding)**:
1. Define declarative SQLAlchemy ORM models in `app/models/` matching the canonical CSV schemas.
2. Create DDL database migrations and table creation scripts.
3. Build an idempotent database seeder (`scripts/seed_database.py`) to ingest `data/processed/` and `data/supplemental/` into MySQL.
4. Implement data access repositories in `app/repositories/`.
