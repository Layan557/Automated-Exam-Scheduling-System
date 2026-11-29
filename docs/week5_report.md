# Week 5 Implementation Report: Data Management and Scheduling Input Services

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail (College of Computer Science & Software Engineering)  
**Phase:** Week 5 — Data Management, CRUD Operations & Scheduling Input Assembly  
**Date:** October 2026  

---

## 1. Executive Summary

During **Week 5**, the system achieved a crucial architectural milestone by bridging persistent database storage (Week 4) with constraint optimization algorithms (Week 6). A modular, decoupled service layer was constructed between future user interfaces and database repositories.

Key achievements include:
- **Comprehensive Service Layer:** 8 dedicated business service classes encapsulating domain validation, referential integrity guards, and transaction management.
- **Full CRUD Support:** Complete Create, Read, Update, and Delete operations for Courses/Exams, Rooms, Time Slots, Proctors, Proctor Availabilities, Students, and Enrollments.
- **Strict Business Validation Rules:** Domain invariants enforced at the service boundary (positive capacities, positive durations, unique codes, foreign key existence, dependency-conflict protection on deletion).
- **Decoupled Scheduling Input Model (`SchedulingProblemData`):** A solver-ready, pure in-memory data representation independent of SQLAlchemy sessions and MySQL connections.
- **Precomputed Conflict & Availability Structures:** High-performance conflict matrix graph generation (9,287 exam-pair conflicts computed in milliseconds) and two-way proctor availability lookups.
- **Pre-Scheduling Data Readiness Service:** Comprehensive automated auditor validating minimum entity thresholds, duration compatibility, resource bounds, and relationship integrity.
- **Data Readiness CLI Tool:** `scripts/check_scheduling_readiness.py` providing instant diagnostic audit reports for administrators and continuous integration.
- **Expanded Test Suite:** 23 new comprehensive unit and integration tests, bringing the total passing test suite from 60 to **83 tests** (100% pass rate).

---

## 2. Objectives & Scope Discipline

| Objective | Status | Implementation Details |
|---|---|---|
| **Data Management Service Layer** | ✅ Completed | Built [`app/services/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/services/) containing 8 service classes and domain exception hierarchy. |
| **CRUD Operations & Validation** | ✅ Completed | Implemented in `AcademicLevelService`, `CourseService`, `RoomService`, `TimeSlotService`, `ProctorService`, `StudentService`, and `EnrollmentService`. |
| **Course & Exam Management** | ✅ Completed | Code uniqueness, duration > 0, academic level validation, and derived student count synchronization. |
| **Room Management** | ✅ Completed | Capacity > 0, penalty >= 0, venue code uniqueness, and assignment dependency protection. |
| **Time-Slot Management** | ✅ Completed | ISO string/date parsing, positive durations, derived `end_time` property (no database redundancy). |
| **Proctor & Availability Management** | ✅ Completed | Canonical domain term `Proctor`, workload limits, time-slot availability matrix upsert and queries. |
| **Enrollment Management** | ✅ Completed | Dedicated repository and service, unique composite constraint enforcement, fast bidirectional queries. |
| **Solver-Ready DTO Model** | ✅ Completed | [`app/scheduling/problem_instance.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/scheduling/problem_instance.py) with typed DTOs and precomputed conflict matrices. |
| **Scheduling Data Assembly Service** | ✅ Completed | [`app/services/scheduling_data_service.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/services/scheduling_data_service.py) compiling complete database state into `SchedulingProblemData`. |
| **Data Readiness Validator** | ✅ Completed | [`app/services/readiness_service.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/app/services/readiness_service.py) providing structured error and warning separation. |
| **Data Readiness CLI Tool** | ✅ Completed | [`scripts/check_scheduling_readiness.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/scripts/check_scheduling_readiness.py) diagnostic console script. |
| **Unit & Integration Testing** | ✅ Completed | 23 new test cases in [`tests/test_week5_services.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/G4-%20مشروع%20تخرج/Final%20Project/tests/test_week5_services.py) covering normal and invalid paths. |

*Strict Scope Boundaries Maintained:* No scheduling solver (CP-SAT constraints HC1–HC9 / SC1–SC6) was prematurely implemented; timetable generation remains deferred to Week 6; full Streamlit UI pages remain deferred to Week 7.

---

## 3. Architecture & Data Flow

```mermaid
flowchart TD
    subgraph UI_Commands [Presentation / CLI Layer]
        CLI[scripts/check_scheduling_readiness.py]
        UI[Future Streamlit Pages]
    end

    subgraph Service_Layer [Week 5 Service Layer]
        AL_S[AcademicLevelService]
        C_S[CourseService / ExamService]
        R_S[RoomService]
        TS_S[TimeSlotService]
        P_S[ProctorService]
        S_S[StudentService]
        E_S[EnrollmentService]
        SDS[SchedulingDataService]
        RDS[DataReadinessService]
    end

    subgraph Repository_Layer [Persistence & Repositories]
        Repo[8 Specialized Repositories]
        DB[(MySQL / In-Memory SQLite)]
    end

    subgraph Solver_Interface [Solver Abstraction Layer]
        SPD[SchedulingProblemData DTO]
        Solver[Google OR-Tools CP-SAT - Week 6]
    end

    UI --> Service_Layer
    CLI --> RDS
    CLI --> SDS
    Service_Layer --> Repo
    Repo --> DB
    SDS --> SPD
    RDS --> SPD
    SPD -.->|Ready for Week 6| Solver
```

---

## 4. Key Engineering Decisions

### 4.1 Canonical Internal Naming: `Proctor`
The system strictly standardizes on the canonical term **`Proctor`** (and `ProctorAvailability`) across all models, repositories, DTOs, and services. No internal alternation between `invigilator` or `supervisor` is permitted.

### 4.2 Derived `student_count` vs. Cached Field
- In ITC 2007 benchmark files and `Exam` relational entities, `student_count` is stored as an integer column for instant O(1) reads.
- However, students are dynamically enrolled via `Enrollment` bridge records.
- **Decision:** The service layer derives exact enrollment counts via `CourseService.derive_student_count(exam_id)` and automatically synchronizes the cached `exam.student_count` whenever `EnrollmentService.add_enrollment` or `EnrollmentService.remove_enrollment` is called.

### 4.3 Derived `end_time` Calculation
- In the `TimeSlot` table, storing redundant `end_time` columns risks data drift when `duration_minutes` is updated.
- **Decision:** The database schema maintains `exam_date`, `start_time`, and `duration_minutes`. The `end_time` is dynamically computed via a `@property` on `TimeSlot` and the `TimeSlotDTO`, calculated as:
  $$\text{end\_time} = \text{start\_time} + \text{duration\_minutes}$$

### 4.4 Decoupled `SchedulingProblemData` DTO
- The constraint solver must never query MySQL during constraint generation or tree exploration.
- **Decision:** `SchedulingDataService.load_problem_data()` retrieves all required entities in single batch queries, compiles them into pure, frozen dataclasses (`ExamDTO`, `RoomDTO`, `TimeSlotDTO`, `ProctorDTO`, etc.), and precomputes:
  - `conflict_matrix`: A bidirectional mapping of $(exam_A, exam_B) \to \text{common students count}$.
  - `proctor_available_slots`: A set mapping of $proctor\_id \to \{\text{time\_slot\_ids}\}$.
  - `slot_available_proctors`: A set mapping of $time\_slot\_id \to \{proctor\_ids\}$.
  - `academic_level_exams`: A set mapping of $level\_id \to \{exam\_ids\}$.

### 4.5 MySQL `NO_AUTO_VALUE_ON_ZERO` Compatibility
- ITC 2007 benchmark datasets use 0-indexed primary keys for exams (0–606), time slots (0–53), rooms (0–6), and students (0–7882).
- Standard MySQL/MariaDB treats `0` as auto-increment trigger unless `NO_AUTO_VALUE_ON_ZERO` is active.
- **Decision:** Enhanced `app/config/database.py` with an automatic `connect_args["init_command"] = "SET sql_mode=CONCAT_WS(',', @@sql_mode, 'NO_AUTO_VALUE_ON_ZERO')"` for all MySQL engines, ensuring zero-indexed primary keys are strictly preserved without collisions.

---

## 5. Verification & Testing

### 5.1 Test Execution Results
The test suite was executed via `pytest`, verifying all 5 test modules:

```text
tests/test_data_pipeline.py ...............                              [ 18%]
tests/test_database.py ..........                                        [ 30%]
tests/test_inspect_itc_dataset.py ......................                 [ 56%]
tests/test_week3_foundation.py .............                             [ 72%]
tests/test_week5_services.py .......................                     [100%]

============================= 83 passed in 29.04s =============================
```

### 5.2 Real Database Readiness Output
Running `python scripts/check_scheduling_readiness.py` against the real imported MySQL database produced:

```text
============================================================
 SCHEDULING DATA READINESS AUDIT
 University of Hail — Automated Exam Scheduling System
============================================================

Loading scheduling dataset from persistence layer...
Executing pre-scheduling readiness validation rules...

------------------------------------------------------------
Scheduling Data Readiness
------------------------------------------------------------
Academic Levels: 4
Exams:           607
Students:        7,883
Enrollments:     32,380
Rooms:           7
Time Slots:      54
Proctors:        85
Availabilities:  4,590
Constraints:     12
Conflict Pairs:  9,287
------------------------------------------------------------
Errors:   0
Warnings: 0

Status:   READY
------------------------------------------------------------
============================================================
```

---

## 6. Readiness for Week 6

The repository is fully primed and architecturally ready for **Week 6 (Constraint-Based Solver Implementation with Google OR-Tools CP-SAT)**:
1. `SchedulingProblemData` provides instant, database-independent access to all variables, capacities, and conflict graphs.
2. Hard Constraints HC1 to HC9 and Soft Constraints SC1 to SC6 can now be translated directly into CP-SAT mathematical variables and constraints without database I/O bottlenecks.
3. Clean service and repository layers guarantee that generated timetables can be validated and persisted cleanly.
