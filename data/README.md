# Data Architecture & Storage Layout

This directory houses all benchmark datasets, derived datasets, and project-specific supplemental data for the **Automated Exam Scheduling System Using Constraint-Based Algorithm**.

---

## 1. Directory Structure

```text
data/
├── raw/
│   └── itc2007/              # Immutable raw benchmark instances (.exam files)
│       ├── exam_comp_set1.exam
│       ├── exam_comp_set2.exam
│       ├── exam_comp_set3.exam
│       ├── exam_comp_set4.exam
│       └── simple_set.exam
├── processed/                # Normalized, validated, and transformed data (CSVs/JSON/DB dumps)
└── supplemental/             # Project-specific synthetic/institutional extensions
    ├── academic_levels/      # Academic level mappings (Years, Semesters)
    ├── proctors/             # Faculty and invigilator rosters, workload limits
    └── proctor_availability/ # Slot-by-slot proctor availability matrices
```

---

## 2. Directory Purpose and Roles

### `data/raw/itc2007/`
- **Purpose:** Stores the pristine, unmodified benchmark files from the **International Timetabling Competition 2007 (ITC 2007) - Track 1 (Examination Timetabling)**.
- **Data Contained:** Examinations, student enrollments, exam durations, examination periods (dates, times, durations, penalties), rooms (capacities, penalties), and institutional constraints (`EXAM_COINCIDENCE`, `EXCLUSION`, `AFTER`, `ROOM_EXCLUSIVE`).
- **Access Rule:** **READ-ONLY**. Under no circumstances should these files be modified, formatted, or overwritten.

### `data/processed/`
- **Purpose:** Houses intermediate and transformed data artifacts generated programmatically by parser and ETL scripts from `scripts/`.
- **Data Contained:** Cleaned tables, standardized relational mappings (e.g., CSV or SQLite staging tables), and pre-processed enrollment conflict matrices.
- **Access Rule:** Fully reproducible. Every artifact in this folder must be recreatable from raw data using deterministic transformation scripts.

### `data/supplemental/`
- **Purpose:** Stores project-specific extensions required by the University of Hail graduation project requirements that are **not** present in the ITC 2007 benchmark.
- **Data Contained:**
  1. **Academic Levels:** Curriculum year and semester assignments for courses.
  2. **Proctors (Invigilators):** Faculty rosters, departments, and maximum assigned duties.
  3. **Proctor Availability:** Slot-by-slot availability declarations.
- **Access Rule:** Explicitly labeled as supplemental/synthetic data. Never conflated with original benchmark data.

---

## 3. Data Governance & Integrity Rules

1. **Immutability of Benchmark Data:** The files in `data/raw/` represent established scientific benchmarks. They must be preserved in their authentic byte-exact form.
2. **Clear Provenance:** All documentation and database seeds must transparently indicate whether each entity originates from the benchmark or is an institutional extension.
3. **Reproducibility:** No manual data editing is permitted in `processed/`. All transformations must be executed via documented scripts in `scripts/`.
4. **Validation-First:** Any transformation must validate foreign keys, non-negative capacities, positive durations, and enrollment counts before saving.
