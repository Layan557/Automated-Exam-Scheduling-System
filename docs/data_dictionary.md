# Project Data Dictionary

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail — College of Computer Science and Software Engineering  
**Academic Year:** Graduation Project  
**Document Status:** Version 1.0 (Week 1 Foundation)  

---

## 1. Source Benchmark Concepts (ITC 2007)

The table below documents every core concept found in the raw ITC 2007 Examination Timetabling `.exam` format, its native data type, its necessity in our system, and the required data transformation for relational storage in MySQL.

| Source Concept | Description | Source Type | Required by System? | Transformation Needed for Target System |
| :--- | :--- | :--- | :--- | :--- |
| **Exam ID** | Implicit 0-indexed position of the exam line in the `[Exams:<count>]` block. | Integer (0 to $N-1$) | **Yes (Mandatory)** | Map to primary key `id` of `Course`/`Exam` entity. Synthesize a readable course code (e.g., `CS-000` to `CS-606`) for UI presentation. |
| **Exam Duration** | Scheduled length of the exam in minutes (first token on each exam line). | Integer (minutes) | **Yes (Mandatory)** | Directly stored as `duration_minutes` (INT) in the `Course`/`Exam` table. Used for **HC5** period duration check. |
| **Student IDs** | Comma-delimited list of unique student identifiers enrolled in the exam (tokens 1..end of exam line). | List of Strings / Integers | **Yes (Mandatory)** | Normalized into two relational tables: `Student` table (`id`, `student_number`) and `Enrollment` bridge table (`student_id`, `exam_id`). Total count mapped to `student_count`. |
| **Period ID** | Implicit 0-indexed position of the period line in the `[Periods:<count>]` block. | Integer (0 to $P-1$) | **Yes (Mandatory)** | Map to primary key `id` of `TimeSlot` table. |
| **Period Date** | Calendar date on which the examination period occurs (first token in period line, formatted as `DD:MM:YYYY`). | String (`DD:MM:YYYY`) | **Yes (Mandatory)** | Parsed into standard SQL `DATE` format (`YYYY-MM-DD`) in `TimeSlot` table. |
| **Start Time** | Daily wall-clock time at which the exam period begins (second token in period line, formatted as `HH:MM:SS`). | String (`HH:MM:SS`) | **Yes (Mandatory)** | Parsed into standard SQL `TIME` format (`HH:MM:SS`) in `TimeSlot` table. |
| **Period Duration** | Operating duration of the time slot in minutes (third token in period line). | Integer (minutes) | **Yes (Mandatory)** | Stored as `duration_minutes` (INT) in `TimeSlot` table. Stored also as derived `end_time` by adding duration to `start_time`. |
| **Period Penalty** | Penalty cost incurred if an exam is assigned to this period (fourth token in period line). | Integer ($\ge 0$) | **Yes (Soft Constraint)** | Stored as `penalty_weight` (INT) in `TimeSlot` table for soft constraint optimization (**SC5**). |
| **Room ID** | Implicit 0-indexed position of the room line in the `[Rooms:<count>]` block. | Integer (0 to $R-1$) | **Yes (Mandatory)** | Map to primary key `id` of `Room` table. Synthesize realistic room labels (e.g., `Hall-101`, `Lab-A`) for UI display. |
| **Room Capacity** | Maximum number of seated students the room can accommodate (first token in room line). | Integer ($> 0$) | **Yes (Mandatory)** | Stored as `capacity` (INT) in `Room` table. Used to enforce **HC4** (room capacity $\ge$ exam cohort size). |
| **Room Penalty** | Penalty weight applied when this room is utilized (second token in room line). | Integer ($\ge 0$) | **Yes (Soft Constraint)** | Stored as `penalty_weight` (INT) in `Room` table for soft constraint optimization (**SC6**). |
| **Constraint Type** | Keyword specifying an institutional relationship (`AFTER`, `EXAM_COINCIDENCE`, `EXCLUSION`, `ROOM_EXCLUSIVE`). | String Enum | **Yes (Mandatory)** | Normalized into an `InstitutionalConstraint` table (`constraint_type`, `exam_a_id`, `exam_b_id`, `room_id`, `time_slot_id`). |
| **Institutional Weightings** | Global penalty weights (`TWOINAROW`, `TWOINADAY`, `PERIODSPREAD`, `NONMIXEDDURATIONS`, `FRONTLOAD`). | Key-Value / Parameters | **Yes (Soft Constraint)** | Stored in system configuration/settings table as default objective function weights. |

---

## 2. Project-Specific Missing Data (Supplemental Data Tier)

The following domain concepts are **strictly required** by the University of Hail graduation project objectives and the system's operational hard constraints (**HC2, HC3, HC6**), but are **not present** anywhere in the ITC 2007 benchmark files.

> [!NOTE]
> All entities below belong to the **Supplemental Data Tier** (`data/supplemental/`) and will be programmatically generated via reproducible seeding scripts during Week 2.

### 2.1 Academic Level (`AcademicLevel`)
- **Description:** Represents the university cohort or academic progression level (e.g., Level 3, Level 4, Level 5, Level 6 / Year 1 through Year 4, Semester 1 & 2).
- **Target Schema:**
  - `id` (INT, Primary Key)
  - `code` (VARCHAR(16), Unique, e.g., `LVL-1`, `LVL-2`)
  - `name` (VARCHAR(64), e.g., `Freshman Year 1`, `Senior Year 4`)
  - `year_number` (INT, 1 to 4)
  - `semester` (INT, 1 or 2)
- **Role in Constraint Solver:** Used to enforce **HC3** (courses belonging to the same academic level cannot be scheduled into the same time slot, preventing student batch collisions).
- **Provenance:** **Supplemental / Synthetic**. Assigned to exams by clustering exams based on curriculum tracks or student enrollment overlaps during Week 2 ETL.

### 2.2 Proctor / Invigilator (`Proctor`)
- **Description:** Represents academic faculty members and teaching assistants responsible for physically proctoring examinations in halls.
- **Target Schema:**
  - `id` (INT, Primary Key)
  - `employee_id` (VARCHAR(32), Unique, e.g., `EMP-1001`)
  - `name` (VARCHAR(128), Faculty member name)
  - `email` (VARCHAR(128))
  - `department` (VARCHAR(64), e.g., `Computer Science`, `Software Engineering`)
  - `max_duties` (INT, Maximum number of exam sessions allowed to proctor)
  - `is_active` (BOOLEAN, default TRUE)
- **Role in Constraint Solver:** Used to enforce **HC2** (a proctor cannot supervise more than one exam at the same time slot) and **SC3** (equitable workload distribution).
- **Provenance:** **Supplemental / Synthetic**. Generated using a faculty roster generator sized proportionally to the required number of concurrent room sessions.

### 2.3 Proctor Availability (`ProctorAvailability`)
- **Description:** Represents the temporal availability matrix declaring which specific time slots a faculty member is eligible and available to proctor.
- **Target Schema:**
  - `id` (INT, Primary Key)
  - `proctor_id` (INT, Foreign Key referencing `Proctor.id`)
  - `time_slot_id` (INT, Foreign Key referencing `TimeSlot.id`)
  - `is_available` (BOOLEAN, TRUE if available, FALSE if unavailable)
- **Role in Constraint Solver:** Used to enforce **HC6** (a proctor may only be scheduled into time slots where `is_available = TRUE`).
- **Provenance:** **Supplemental / Synthetic**. Generated based on realistic faculty schedules (e.g., 85–90% general availability with periodic leave/teaching conflicts) during Week 2.

### 2.4 System User (`User`)
- **Description:** System users authenticated to access the administrative web interface with role-based access control.
- **Target Schema (`users`):**
  - `id` (INT, Primary Key)
  - `username` (VARCHAR(64), Unique, Indexed)
  - `email` (VARCHAR(128), Unique, Indexed)
  - `hashed_password` (VARCHAR(255), Salted bcrypt hash)
  - `full_name` (VARCHAR(128))
  - `role` (VARCHAR(32), `ADMIN` or `ASSISTANT`)
  - `is_active` (BOOLEAN, default TRUE)
  - `created_at`, `updated_at` (DATETIME)
- **Role in System:** Governs authentication, authorization, session management, and audit trailing.

### 2.5 Schedule Sessions & Assignments (`ExamSchedule`, `ScheduleAssignment`)
- **Description:** Solved timetable sessions and itemized exam-room-slot-proctor allocations.
- **Target Schemas:**
  - `exam_schedules`: `id` (PK), `name`, `academic_year`, `term`, `status`, `objective_score`, `wall_time_seconds`, `conflict_count`, `is_valid`, `optimization_enabled`, `notes`, `created_at`.
  - `schedule_assignments`: `id` (PK), `schedule_id` (FK), `exam_id` (FK), `room_id` (FK), `time_slot_id` (FK), `proctor_id` (FK), `created_at`.

---

## 3. Summary of Data Transformation Rules

1. **Deterministic Indexing:** All 0-based indices from ITC 2007 (`exam_index`, `period_index`, `room_index`) are preserved as internal foreign keys or unique integer keys to ensure 100% traceability back to raw benchmark files.
2. **Date/Time Standardisation:** Textual dates (`DD:MM:YYYY`) and times (`HH:MM:SS`) must be parsed and stored as standard ISO SQL types (`DATE`, `TIME`) with calculated `end_time` (`start_time + duration`).
3. **Capacity Constraints:** Every room must satisfy `capacity >= 1`. Every exam duration must satisfy `duration >= 1`.
4. **Referential Integrity:** In Week 2, all student-to-exam enrollments, room constraints, period constraints, and proctor assignments will enforce strict SQL Foreign Key constraints.
