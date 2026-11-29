# Software Architecture & System Design Document

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail  
**Phase:** Week 3 — Development Environment, Architecture & Project Foundation  
**Authors:** Senior Software Engineering Implementation Team  
**Date:** September 2026  

---

## 1. Architectural Principles & Objectives

The Automated Exam Scheduling System is engineered as a modular, academic-grade decision support platform designed to automate university examination timetabling for the Examination Committee.

The architecture adheres to four foundational design principles:

1. **Strict Layer Separation of Concerns:**  
   The User Interface (UI), Business Service Layer, Data Access Layer (Repositories), and Scheduling Engine are strictly decoupled. No layer bypasses its adjacent layer.
2. **Solver Backend Agnosticism:**  
   The constraint solver (Google OR-Tools CP-SAT) interacts with pure domain objects (DTOs / dataclasses) and has zero dependency on Streamlit UI or MySQL tables.
3. **Resilient Failure Modes:**  
   Database or network unavailability returns clean diagnostic error structures rather than unhandled application crashes.
4. **Reproducibility & Testability:**  
   Every data transformation, business validation, and configuration loading routine is covered by automated unit and integration tests.

---

## 2. Layered Architecture Diagram

```
+-----------------------------------------------------------------------------------+
|                            PRESENTATION LAYER (UI)                                |
|  - Streamlit Application Shell (streamlit_app.py)                                 |
|  - Authentication Guard & Session State Management (app/ui/session.py)           |
|  - UI Views & Dashboards (app/ui/pages/):                                         |
|    • Dashboard, Courses, Rooms, Time Slots, Proctors, Proctor Availability        |
|    • Schedule Generator, Timetable Inspector, Schedule History                    |
|  - Strictly Forbidden: Direct SQL queries, ITC file parsing, Solver formulations  |
+-----------------------------------------+-----------------------------------------+
                                          | Calls
                                          v
+-----------------------------------------------------------------------------------+
|                               APPLICATION SERVICES                                |
|  - ScheduleGenerationService: Orchestrates end-to-end generation & persistence    |
|  - ScheduleRetrievalService: Queries runs, eager joins, multi-dimensional grouping|
|  - ScheduleExportService: Standardized CSV serialization (full & filtered views)  |
|  - AuthService: Salted bcrypt verification, RBAC (ADMIN vs ASSISTANT)             |
|  - CourseService, RoomService, TimeSlotService, ProctorService                    |
|  - DataReadinessService: Pre-scheduling integrity & capacity audit               |
+-------------------+---------------------+--------------------+--------------------+
                    |                     |                    |
         Uses       |        Calls        |     Evaluates      |     Uses
                    v                     v                    v
+-----------------------+ +-----------------------+ +-----------------------+
|  REPOSITORIES & DATA  | |   SCHEDULING ENGINE   | |   VALIDATION LAYER    |
|  - ExamRepository     | |  - Google OR-Tools    | |  - HardConstraint     |
|  - RoomRepository     | |    CP-SAT Model       | |    Validator (HC1–HC9)|
|  - TimeSlotRepository | |  - ModelBuilder       | |  - PreSolveDiagnostics|
|  - ProctorRepository  | |  - Hybrid Variables   | |  - SoftConstraintScore|
|  - ScheduleRepository | |    (Bool & Int)       | |    Auditor (SC1–SC6)  |
|  - UserRepository     | |  (app/scheduling/)    | |  (app/scheduling/)    |
|  (app/repositories/)  | |                       | |                       |
+-----------+-----------+ +-----------+-----------+ +-----------------------+
            |                         |
     Uses   v                  Emits  v
+-----------------------+ +-----------------------+
|  DATABASE FOUNDATION  | |    SCHEDULE RESULT    |
|  - SQLAlchemy 2.0     | |  - SolverStatus       |
|  - PyMySQL Driver     | |  - Objective Value    |
|  - Multi-engine:      | |  - ExamAssignment     |
|    MySQL (Production) | |  - Presentation DTOs  |
|    SQLite (Dev/Test)  | |  (ScheduleGeneration- |
|  (app/config/database)| |   Result)             |
+-----------------------+ +-----------------------+
```

---

## 3. Layer Responsibilities & Strict Boundaries

### A. Presentation Layer (`app/ui/` & `streamlit_app.py`)
- **Role:** Displays information, collects user choices, triggers scheduling jobs, and visualizes timetables.
- **Rules & Boundaries:**
  - ❌ **MUST NOT** execute raw SQL queries (`SELECT`, `INSERT`, `UPDATE`).
  - ❌ **MUST NOT** parse raw ITC benchmark files (`.exam`).
  - ❌ **MUST NOT** import Google OR-Tools or define `cp_model` constraints directly.
  - ✅ **MUST** delegate all business actions to Application Services.

### B. Application Services Layer (`app/services/`)
- **Role:** Orchestrates workflows and use cases.
- **Responsibilities:**
  - Coordinates between Repositories (data loading), the Scheduling Engine (optimization), and the Validation Layer (solution quality checks).
  - Handles transaction management across multiple repository calls.
  - Converts data between database models and solver input DTOs.

### C. Scheduling Engine (`app/scheduling/`)
- **Role:** Houses mathematical constraint programming logic using Google OR-Tools CP-SAT.
- **Responsibilities:**
  - Formulates decision variables: $X_{e,p,r} \in \{0, 1\}$ (Exam $e$ in Period $p$ and Room $r$) and $Y_{e,k} \in \{0, 1\}$ (Exam $e$ supervised by Proctor $k$).
  - Implements Hard Constraints (HC1–HC9) and Soft Constraints (SC1–SC6).
  - Solves the model within configured time limits and thread counts.
  - Returns a pure `ScheduleResult` object containing status, objective value, conflict counts, and assignment dictionaries.
  - ❌ **Has zero knowledge of MySQL or Streamlit.**

### D. Repositories Layer (`app/repositories/`)
- **Role:** Encapsulates data access and persistence using SQLAlchemy 2.0.
- **Responsibilities:**
  - Provides CRUD methods for domain entities (`get_all_exams()`, `get_available_rooms()`, `save_timetable()`).
  - Shields higher layers from database dialect differences, connection management, and table joins.

### E. Domain Models Layer (`app/models/`)
- **Role:** Pure representations of core business entities:
  - `Exam` / `Course`: ID, duration, enrolled student list.
  - `Room`: ID, seating capacity, penalty.
  - `TimeSlot` / `Period`: Date, start time, duration, penalty.
  - `Student` & `Enrollment`: Student ID, registered courses.
  - `Proctor` & `Availability`: Proctor ID, max duty quota, available periods.
  - `AcademicLevel`: Exam-to-level mapping.
  - `Timetable`: Complete solution of assigned slots and rooms.

### F. Validation Layer (`app/validation/` & `app/data/validators.py`)
- **Role:** Enforces operational integrity before and after scheduling:
  - **Pre-solving validation:** Verifies that total room capacity and proctor availability meet minimum feasibility thresholds.
  - **Post-solving verification:** Independent auditor verifying that generated schedules violate zero hard constraints (HC1–HC9) and calculating objective penalty breakdowns.

### G. Configuration & Utilities (`app/config/` & `app/utils/`)
- **Role:** Centralized configuration (`Settings` via `python-dotenv`), connection factories (`app/config/database.py`), and structured logging (`app/utils/logger.py`).

---

## 4. Data Flow: End-to-End Scheduling Run

1. **User Action:** The Examination Committee configures parameters and clicks "Generate Examination Schedule" in the Streamlit UI.
2. **Service Request:** The UI invokes `ScheduleGenerationService.generate_schedule(config)`.
3. **Data Retrieval:** `SchedulingDataService` queries active exams, rooms, time slots, proctors, and constraints via SQLAlchemy repositories and compiles an in-memory `SchedulingProblemData` container.
4. **Feasibility Pre-check:** `DataReadinessService` and `PreSolveDiagnostics` verify dataset sanity (capacity bounds, duration bounds, proctor availability, and academic level pigeonhole limits).
5. **Optimization:** `SchedulingModelBuilder` constructs hybrid boolean and channeled integer decision variables in Google OR-Tools CP-SAT; `SchedulingSolver` invokes `CpSolver.Solve()`.
6. **Result Packaging:** The solver produces assignments and soft constraint penalty breakdowns.
7. **Post-audit:** `HardConstraintValidator` independently audits assignments against mandatory constraints (HC1–HC9).
8. **Persistence:** If and only if the schedule is verified valid, `ScheduleGenerationService` transactionally commits the run to `ExamSchedule` and `ScheduleAssignment`.
9. **UI Display & Export:** `ScheduleRetrievalService` hydrates presentation DTOs for multi-dimensional timetable grids (Master, By Date, By Cohort, By Room, By Proctor) and `ScheduleExportService` generates standardized CSV files.

---

## 5. Technology Stack Decisions & Justifications

| Component | Technology Selected | Rationale |
|---|---|---|
| **Programming Language** | Python 3.13 | Official modern Python release with enhanced performance, typing support, and broad optimization ecosystem. |
| **Optimization Engine** | Google OR-Tools CP-SAT (v9.15+) | Premier constraint programming solver capable of handling large-scale combinatorial discrete optimization problems with integer linear constraints and boolean satisfiability. |
| **Database & ORM** | SQLAlchemy 2.0 + PyMySQL | Industry standard Python ORM providing connection pooling, declarative schemas, migration flexibility, and pure-Python MySQL connectivity. |
| **Web Interface** | Streamlit (v1.64+) | Python-native reactive web framework allowing rapid, clean UI development for decision support tools without complex JavaScript build pipelines. |
| **Testing Framework** | pytest (v9.1+) | Fast, modular test runner with rich assertion introspection and fixture management. |
