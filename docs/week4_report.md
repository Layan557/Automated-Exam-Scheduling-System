# Week 4 Implementation Report: Relational Database & Domain Model Implementation

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail (College of Computer Science & Software Engineering)  
**Phase:** Week 4 — MySQL Database & Persistent Domain Model Implementation  
**Date:** September 2026  

---

## 1. Executive Summary

During **Week 4**, the project transitioned from architectural foundations into relational database persistence and domain model engineering. The canonical CSV datasets prepared in Week 2 were mapped to a fully normalized relational schema, implemented using modern **SQLAlchemy 2.0** declarative ORM mappings.

A complete data access layer was constructed, consisting of:
- **12 Declarative ORM Domain Models** covering all university and benchmark entities.
- **8 Dedicated Repositories** isolating database queries behind a type-safe generic repository pattern.
- **Database-Level Defensive Invariants** enforcing physical constraints (capacities, durations, uniqueness) directly at the database engine level.
- **Composite Performance Indexes** optimizing high-frequency scheduling lookup and collision-detection paths.
- **Transactional Import and Initialization Pipelines** with automatic transaction rollback on failure.
- **Side-by-Side Database Reconciliation Tooling** ensuring exact 1:1 data parity between source files and database records.

All existing pipelines and test suites from Weeks 1–3 remain 100% functional, and the automated test suite expanded to **60 passing tests** with zero regressions.

---

## 2. Objectives & Scope Discipline

| Objective | Status | Implementation Details |
|---|---|---|
| **Relational Database Design** | ✅ Completed | Designed normalized schema and documented ERD in [`docs/database_design.md`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/docs/database_design.md). |
| **Domain Models & Relationships** | ✅ Completed | Implemented 12 typed SQLAlchemy 2.0 models in [`app/models/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/). |
| **Database Constraints & Invariants** | ✅ Completed | Enforced check constraints (`capacity > 0`, `duration > 0`) and unique composite constraints. |
| **Targeted Query Indexing** | ✅ Completed | Added composite indexes for room-slot, proctor-slot, course code, and schedule assignments. |
| **Schema Initialization Utility** | ✅ Completed | Built [`scripts/init_db.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/scripts/init_db.py) supporting fresh creation and `--drop` rebuilds. |
| **Transactional CSV Import Pipeline** | ✅ Completed | Built [`scripts/import_dataset.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/scripts/import_dataset.py) with dependency ordering and transactional rollback. |
| **Repository Layer** | ✅ Completed | Implemented generic `BaseRepository` and 8 specialized repositories in [`app/repositories/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/repositories/). |
| **Reconciliation & Summary Tool** | ✅ Completed | Built [`scripts/database_summary.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/scripts/database_summary.py) verifying 1:1 database parity against source CSVs. |
| **Automated Integration Testing** | ✅ Completed | 10 new integration tests in [`tests/test_database.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/tests/test_database.py) (60 total tests passing). |

*Strict Scope Boundaries Maintained:* No solver constraints (HC1–HC9 / SC1–SC6), timetable generation, or administrative CRUD UI pages were implemented ahead of schedule. Persisted timetable tables (`exam_schedules`, `schedule_assignments`) remain completely empty (0 fake schedules).

---

## 3. Relational Schema Architecture & Domain Modeling

The database design adheres to 3NF normalization and is comprehensively documented in [`docs/database_design.md`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/docs/database_design.md).

### 3.1 Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    ACADEMIC_LEVELS ||--o{ EXAMS : groups
    EXAMS ||--o{ ENROLLMENTS : registers
    STUDENTS ||--o{ ENROLLMENTS : takes
    ROOMS ||--o{ SCHEDULE_ASSIGNMENTS : hosts
    TIME_SLOTS ||--o{ SCHEDULE_ASSIGNMENTS : slots
    PROCTORS ||--o{ SCHEDULE_ASSIGNMENTS : invigilates
    PROCTORS ||--o{ PROCTOR_AVAILABILITY : submits
    TIME_SLOTS ||--o{ PROCTOR_AVAILABILITY : spans
    EXAMS ||--o{ SCHEDULE_ASSIGNMENTS : assigned_in
    EXAM_SCHEDULES ||--o{ SCHEDULE_ASSIGNMENTS : contains
    EXAMS ||--o{ BENCHMARK_CONSTRAINTS : constrains_primary
    EXAMS ||--o{ BENCHMARK_CONSTRAINTS : constrains_secondary
```

### 3.2 Canonical Terminology Standardized
- **`Proctor` (strictly standardized):** Represents examination invigilators and supervisors. Avoids confusing synonyms across database tables, code models, and documentation.
- **`Exam` (unified identity):** Unifies course and exam identity, carrying both `course_code` (e.g., `CS101`) and `title` (e.g., `Exam CS101`) alongside duration and student enrollment counts.

---

## 4. SQLAlchemy 2.0 Declarative Domain Models (`app/models/`)

All models inherit from a common base [`app/models/base.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/base.py) using SQLAlchemy 2.0 `Mapped` and `mapped_column` type annotations:

| Model | File Path | Table Name | Core Columns & Description |
|---|---|---|---|
| **`User`** | [`app/models/user.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/user.py) | `users` | `id`, `username`, `email`, `password_hash`, `role`, `is_active`. System authentication. |
| **`AcademicLevel`** | [`app/models/academic_level.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/academic_level.py) | `academic_levels` | `id`, `level_code`, `name`, `order_index`. Cohort isolation (Levels 1–4). |
| **`Exam`** | [`app/models/exam.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/exam.py) | `exams` | `id`, `itc_exam_id`, `course_code`, `title`, `duration_minutes`, `academic_level_id`. |
| **`Student`** | [`app/models/student.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/student.py) | `students` | `id`, `student_number`, `name`, `email`. Registered university students. |
| **`Enrollment`** | [`app/models/enrollment.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/enrollment.py) | `enrollments` | `id`, `exam_id`, `student_id`. Student exam registrations. |
| **`Room`** | [`app/models/room.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/room.py) | `rooms` | `id`, `itc_room_id`, `name`, `capacity`, `penalty_per_seat`. Exam rooms. |
| **`TimeSlot`** | [`app/models/time_slot.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/time_slot.py) | `time_slots` | `id`, `itc_period_id`, `exam_date`, `start_time`, `end_time`, `duration_minutes`. |
| **`Proctor`** | [`app/models/proctor.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/proctor.py) | `proctors` | `id`, `name`, `email`, `department`, `max_duties`. Faculty proctors. |
| **`ProctorAvailability`** | [`app/models/proctor_availability.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/proctor_availability.py) | `proctor_availability` | `id`, `proctor_id`, `time_slot_id`, `is_available`. Proctor time slots. |
| **`BenchmarkConstraint`** | [`app/models/benchmark_constraint.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/benchmark_constraint.py) | `benchmark_constraints` | `id`, `constraint_type`, `primary_exam_id`, `secondary_exam_id`. ITC-2007 rules. |
| **`ExamSchedule`** | [`app/models/schedule.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/schedule.py) | `exam_schedules` | `id`, `academic_year`, `semester`, `status`, `fitness_score`. Timetable meta. |
| **`ScheduleAssignment`** | [`app/models/schedule.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/models/schedule.py) | `schedule_assignments` | `id`, `schedule_id`, `exam_id`, `room_id`, `time_slot_id`, `proctor_id`. Assignments. |

---

## 5. Defensive Invariants & Indexing Strategy

### 5.1 Database-Level Constraints
To guarantee data integrity even outside the application boundary, explicit check constraints and unique constraints were embedded in table definitions:
1. **Physical Capacities & Durations:**
   - `rooms.capacity > 0`
   - `exams.duration_minutes > 0`
   - `time_slots.duration_minutes > 0`
   - `rooms.penalty_per_seat >= 0`
   - `time_slots.penalty >= 0`
   - `proctors.max_duties >= 0`
2. **Referential Uniqueness:**
   - `UNIQUE (exam_id, student_id)` on `enrollments` (prevents double registrations).
   - `UNIQUE (proctor_id, time_slot_id)` on `proctor_availability` (prevents duplicate slot declarations).
   - `UNIQUE (schedule_id, exam_id)` on `schedule_assignments` (ensures an exam is scheduled at most once per schedule).

### 5.2 Performance-Optimized Indexes
- `idx_schedule_room_slot`: Composite index on `(schedule_id, room_id, time_slot_id)` for instantaneous HC1 room collision checks.
- `idx_schedule_proctor_slot`: Composite index on `(schedule_id, proctor_id, time_slot_id)` for instantaneous HC2 proctor collision checks.
- `idx_exam_course_code`: Single-column index for rapid course code filtering and student timetable lookups.
- `idx_student_number`: Single-column index for fast individual student lookups.
- `idx_slot_date`: Single-column index for calendar and timetable grid rendering.

---

## 6. Repository Layer Architecture (`app/repositories/`)

A clean repository pattern isolates all SQLAlchemy session handling and database queries from the UI and scheduling engine:

- **[`BaseRepository[T]`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/repositories/base.py):** Abstract generic base providing type-safe CRUD operations: `get_by_id`, `get_all`, `create`, `update`, `delete`, and `count`.
- **[`AcademicLevelRepository`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/repositories/academic_level_repo.py):** Cohort retrieval and code lookup.
- **[`ExamRepository`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/repositories/exam_repo.py):** Course code lookup, eager-loading of enrollments and student counts.
- **[`StudentRepository`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/repositories/student_repo.py):** Student number lookups and exam registration associations.
- **[`RoomRepository`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/repositories/room_repo.py):** Capacity filtering and ITC room ID lookups.
- **[`TimeSlotRepository`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/repositories/time_slot_repo.py):** Chronological ordering by `exam_date` and `start_time`.
- **[`ProctorRepository`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/repositories/proctor_repo.py):** Proctor queries and slot-specific availability lookups (`get_available_for_slot`).
- **[`BenchmarkConstraintRepository`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/repositories/benchmark_constraint_repo.py):** Filtering by constraint type (`AFTER`, `EXAM_COINCIDENCE`).
- **[`ScheduleRepository`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/repositories/schedule_repo.py):** Eager loading of schedule assignments, room assignments, proctor assignments, and conflict queries.

---

## 7. Data Pipelines & Operational Scripts

Three dedicated CLI tools were added in [`scripts/`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/scripts/):

1. **Schema Initializer ([`scripts/init_db.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/scripts/init_db.py)):**
   - Creates all tables defined in `Base.metadata`.
   - Supports `--drop` to tear down existing tables cleanly in correct foreign-key reverse dependency order.
2. **Transactional CSV Importer ([`scripts/import_dataset.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/scripts/import_dataset.py)):**
   - Ingests canonical CSVs in dependency order:
     `academic_levels` $\to$ `rooms` $\to$ `time_slots` $\to$ `proctors` $\to$ `proctor_availability` $\to$ `exams` $\to$ `students` $\to$ `enrollments` $\to$ `benchmark_constraints`.
   - Uses `session.bulk_save_objects()` for high-volume entities (32,380 enrollments, 4,590 proctor availabilities) to finish in < 2 seconds.
   - Enclosed within an atomic transaction with automatic rollback if any validation fails.
   - Supports `--reset` to clear and re-import existing data.
3. **Database Reconciliation Summary ([`scripts/database_summary.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/scripts/database_summary.py)):**
   - Connects to the database and prints a side-by-side reconciliation audit against canonical CSVs.

---

## 8. Source Data vs Database Reconciliation Results

The database import was verified to achieve 100% data fidelity against canonical source datasets:

| Entity Table | Database Count | Source CSV Count | Status | Notes |
|---|---|---|---|---|
| **`academic_levels`** | 4 | 4 | ✅ MATCH | Levels 1, 2, 3, 4 |
| **`exams`** | 607 | 607 | ✅ MATCH | Benchmark courses |
| **`students`** | 7,883 | 7,883 | ✅ MATCH | Unique enrolled students |
| **`enrollments`** | 32,380 | 32,380 | ✅ MATCH | Student-course links |
| **`rooms`** | 7 | 7 | ✅ MATCH | Capacities 155 to 400 |
| **`time_slots`** | 54 | 54 | ✅ MATCH | 54 discrete periods |
| **`proctors`** | 85 | 85 | ✅ MATCH | Proctors 001 to 085 |
| **`proctor_availability`**| 4,590 | 4,590 | ✅ MATCH | 85 proctors × 54 slots |
| **`benchmark_constraints`**| 12 | 12 | ✅ MATCH | Institutional rules |
| **`exam_schedules`** | 0 | 0 | ✅ MATCH | Empty (no fake schedules) |
| **`schedule_assignments`**| 0 | 0 | ✅ MATCH | Empty (no fake schedules) |

---

## 9. Automated Testing & Verification Results

All **60 tests** across 4 test suites passed in 12.66s with zero failures:

```
============================= test session starts =============================
platform win32 -- Python 3.13.12, pytest-9.1.1, pluggy-1.6.0
rootdir: d:\StudentsKSAProjects\Students Final Year Projects\مشروع تخرج - G4\Final Project

tests/test_data_pipeline.py ...............                              [ 25%]
tests/test_database.py ..........                                       [ 41%]
tests/test_inspect_itc_dataset.py ......................                 [ 78%]
tests/test_week3_foundation.py .............                             [100%]

============================= 60 passed in 12.66s =============================
```

### Database Integration Test Suite Breakdown ([`tests/test_database.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/tests/test_database.py)):
1. `test_schema_creation`: Validates creation of all 12 tables and foreign-key integrity.
2. `test_relationships`: Validates ORM bidirectional relationships (exam $\to$ level, room $\to$ assignments, proctor $\to$ availability).
3. `test_foreign_key_enforcement`: Asserts that orphan enrollments or invalid foreign keys are rejected.
4. `test_uniqueness_constraints`: Asserts duplicate enrollment pairs and proctor-slot pairings raise `IntegrityError`.
5. `test_check_constraints`: Asserts negative room capacities or zero exam durations are rejected.
6. `test_repository_crud`: Tests create, read, update, delete, and count across all repositories.
7. `test_repository_specialized_queries`: Validates `get_available_for_slot`, `get_by_course_code`, etc.
8. `test_transaction_rollback`: Validates that failing operations roll back cleanly without leaving partial records.
9. `test_import_dataset_and_reconciliation`: Executes end-to-end import pipeline and audits all 11 tables against CSV counts.
10. `test_no_fake_schedules`: Confirms timetable tables remain empty after import.

---

## 10. Developer CLI Commands & Workflow

All development commands for Week 4 have been added to [`README.md`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/README.md):

```bash
# 1. Initialize or rebuild MySQL database schema:
python scripts/init_db.py
python scripts/init_db.py --drop

# 2. Transactionally import canonical CSV datasets:
python scripts/import_dataset.py
python scripts/import_dataset.py --reset

# 3. Print side-by-side database reconciliation audit:
python scripts/database_summary.py

# 4. Run full automated test suite (all 60 tests):
python -m pytest tests/ -v
```

---

## 11. Readiness for Week 5

With the relational database schema, declarative models, and repository layer fully tested and reconciled, the system is ready for **Week 5 (Application Services Layer & Streamlit Administration UI)**:
1. Implement business service layer (`app/services/`) coordinating multi-repository transactions.
2. Connect Streamlit dashboard to the repository/service layer to view and browse Courses, Rooms, Time Slots, Students, and Proctors.
3. Build administrative data inspection views and basic filter/search capabilities.
4. Prepare Data Transfer Objects (DTOs) converting database entities into clean mathematical structures for the upcoming OR-Tools CP-SAT solver engine.
