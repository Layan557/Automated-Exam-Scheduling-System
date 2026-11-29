# Week 2 Implementation Report: Data Analysis, Transformation & Dataset Preparation

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail  
**Phase:** Week 2 — Data Engineering, Transformation & Mathematical Modeling  
**Date:** September 2026  

---

## 1. Executive Summary

During **Week 2**, the project successfully transitioned from exploratory benchmark assessment into complete data pipeline engineering. The raw ITC 2007 benchmark data (`exam_comp_set1.exam`) was parsed, validated, and converted into an internal relational schema formatted as clean CSV and JSON datasets.

To satisfy the University of Hail graduation project requirements not present in benchmark files, deterministic supplemental data was generated for academic levels, proctors, and proctor availability. In addition, the system's hard (HC1–HC9) and soft (SC1–SC6) constraints were formally defined with planned Google OR-Tools CP-SAT implementations.

The entire transformation process is 100% reproducible and verified by **37 automated unit and integration tests**.

---

## 2. Core Python Modules Developed (`app/data/`)

| Module | File Path | Responsibilities & Design |
|---|---|---|
| **ITC Parser** | [`app/data/itc_parser.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/data/itc_parser.py) | Parses ITC 2007 format into typed dataclasses (`ParsedExam`, `ParsedPeriod`, `ParsedRoom`, `ParsedConstraint`, `ParsedDataset`). Fully decoupled from database and UI. |
| **Raw Data Validator** | [`app/data/validators.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/data/validators.py) | Audits raw benchmark inputs: ensures positive room capacities, valid exam durations, consistent date-time formats, non-empty structures, and structural integrity. |
| **Data Transformer** | [`app/data/transformers.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/data/transformers.py) | Maps parsed objects into canonical relational tables (`exams.csv`, `students.csv`, `enrollments.csv`, `rooms.csv`, `time_slots.csv`, `benchmark_constraints.csv`, `metadata.json`). |
| **Supplemental Generator** | [`app/data/supplemental_generator.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/data/supplemental_generator.py) | Generates reproducible, realistic supplemental data (academic cohorts, proctor quotas, availability matrix) using fixed deterministic random seeds (`42`, `44`). |
| **Combined Validator** | [`app/data/combined_validator.py`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/app/data/combined_validator.py) | Enforces cross-table referential integrity and operational invariants between benchmark entities and supplemental entities. |

---

## 3. Generated Dataset Statistics

### A. Processed Benchmark Data (`data/processed/`)
*Derived from `data/raw/itc2007/exam_comp_set1.exam`:*
- [`exams.csv`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/data/processed/exams.csv): **607 exams**, each with duration and enrolled student count.
- [`students.csv`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/data/processed/students.csv): **7,883 unique students**.
- [`enrollments.csv`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/data/processed/enrollments.csv): **32,380 student-course enrollment records**.
- [`rooms.csv`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/data/processed/rooms.csv): **7 examination rooms** (capacities ranging from 155 to 400).
- [`time_slots.csv`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/data/processed/time_slots.csv): **54 periods** spread over 29 examination days.
- [`benchmark_constraints.csv`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/data/processed/benchmark_constraints.csv): **12 period constraints** (`AFTER` and `EXAM_COINCIDENCE`).
- [`metadata.json`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/data/processed/metadata.json): Source metadata, creation timestamp, and SHA-256 integrity hash.

### B. Supplemental Project Data (`data/supplemental/`)
*Created to fulfill university operational requirements:*
- [`academic_levels.csv`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/data/supplemental/academic_levels.csv): **607 exams assigned** across 4 cohorts (Levels 1–4; balanced allocation, seed `42`).
- [`proctors.csv`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/data/supplemental/proctors.csv): **85 proctors** (`Proctor 001` to `085`), max duties 8–12 per proctor (total duty capacity: 848 slots > 607 exams).
- [`proctor_availability.csv`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/data/supplemental/proctor_availability.csv): **4,590 availability entries** (85 proctors × 54 periods, 82.2% availability rate). Guaranteed invariant: $\ge 7$ available proctors per period (matching room count) to prevent artificial scheduling deadlocks.

---

## 4. Formal Constraints Specification

Comprehensive mathematical definitions and planned Google OR-Tools CP-SAT implementations were documented in **[`docs/constraints.md`](file:///d:/StudentsKSAProjects/Students%20Final%20Year%20Projects/مشروع%20تخرج%20-%20G4/Final%20Project/docs/constraints.md)**:

### Hard Constraints (Must Be 100% Satisfied)
- **HC1 (Room Collision):** No room hosts more than one exam in the same time slot.
- **HC2 (Proctor Collision):** No proctor supervises more than one exam in the same time slot.
- **HC3 (Academic Level Collision):** Exams belonging to the same academic level cannot be scheduled at the same time.
- **HC4 (Room Capacity):** Exam enrollment cannot exceed assigned room capacity.
- **HC5 (Exam Duration Fit):** Exam duration cannot exceed period duration.
- **HC6 (Proctor Availability):** Proctors can only be assigned to periods where they are marked available.
- **HC7 (Valid Period Assignment):** Every scheduled exam must be assigned exactly one valid time slot.
- **HC8 (Room Availability):** Exams can only be assigned to available rooms.
- **HC9 (Student Exam Collision):** No student can have two overlapping exams scheduled at the same time.
- **Benchmark Constraints:** Native ITC 2007 rules (`AFTER`, `EXCLUSION`, `EXAM_COINCIDENCE`, `ROOM_EXCLUSIVE`).

### Soft Constraints (Optimized with Penalties)
- **SC1:** Exam distribution across days (spread student exams evenly).
- **SC2:** Efficient room utilization (minimize unused seat capacity).
- **SC3:** Balanced proctor workload (minimize standard deviation of proctor duty counts).
- **SC4:** Avoid consecutive exams for students on the same day.
- **SC5:** Respect time slot penalties.
- **SC6:** Respect room assignment preference penalties.

---

## 5. Automation CLI Commands

The week provides two primary CLI utilities for automation:

```bash
# End-to-end dataset generation pipeline (Raw -> Parse -> Validate -> Transform -> Supplemental -> Check):
python scripts/build_dataset.py

# Cross-table integrity validator for active processed datasets:
python scripts/validate_dataset.py
```

---

## 6. Automated Testing Results

All tests are executed using `pytest` and pass with 0 failures:

```
tests/test_inspect_itc_dataset.py ......................                 [ 59%]
tests/test_data_pipeline.py ...............                             [100%]

============================= 37 passed in 0.59s ==============================
```

- **Parser unit tests:** Verify dataclass fields, type coercion, and section header parsing.
- **Raw validation tests:** Check error detection for negative room capacities, invalid durations, and missing files.
- **Transformation tests:** Verify file generation, column headers, and row counts.
- **Supplemental tests:** Verify 100% exam coverage for academic levels, proctor duty capacities, and availability feasibility invariants.
- **Combined integrity tests:** Validate full foreign key consistency across all generated CSV tables.

---

## 7. Week 3 Readiness

With the datasets canonicalized and validated, the foundation is ready for **Week 3**:
1. Design MySQL database schema (DDL migrations) mirroring the canonical CSV relational models.
2. Build an idempotent database seeder script (`scripts/seed_database.py`).
3. Implement repository pattern classes (`app/repositories/`) to abstract database queries from the solver engine.
