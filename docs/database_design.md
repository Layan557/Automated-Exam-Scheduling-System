# Relational Database Schema & Domain Model Specification

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail (College of Computer Science & Software Engineering)  
**Phase:** Week 4 — Database Design & Persistent Domain Model  
**Date:** September 2026  

---

## 1. Overview and Design Principles

The database layer serves as the single source of truth for all academic, administrative, and timetabling entities in the Automated Exam Scheduling System.

The schema design follows five foundational principles:

1. **Third Normal Form (3NF):** Elimination of data redundancy across student enrollments, proctor availability, and room constraints.
2. **Referential Integrity:** Mandatory foreign key constraints cascading where appropriate to prevent orphaned relationships.
3. **Database-Level Defensive Invariants:** Enforcing sanity constraints (`CheckConstraint`) at the database level (e.g., room capacity $> 0$, exam duration $> 0$, non-negative penalties).
4. **Targeted Query Indexing:** Indexes placed on foreign keys, lookup codes, and composite constraint pairs to optimize solver ingestion and UI rendering.
5. **Decoupled Architecture:** Separation between static academic catalog data (`exams`, `rooms`, `time_slots`, `students`), administrative faculty pools (`proctors`, `proctor_availabilities`), and volatile timetabling sessions (`exam_schedules`, `schedule_assignments`).

---

## 2. Canonical Terminology Standardisation

To prevent architectural drift and conceptual confusion, the following canonical terms are strictly enforced across models, database tables, and repositories:

| Concept | Canonical Term | Table Name | Prohibited Variants |
|---|---|---|---|
| Exam Supervisor | **`Proctor`** | `proctors` | *Invigilator*, *Supervisor*, *Monitor* |
| Course / Exam | **`Exam`** | `exams` | *Paper*, *Test*, *Subject* |
| Exam Room | **`Room`** | `rooms` | *Hall*, *Venue*, *Location* |
| Period / Slot | **`TimeSlot`** | `time_slots` | *Period*, *Session*, *Timeslot* |
| Academic Year Cohort | **`AcademicLevel`** | `academic_levels` | *Grade*, *Year*, *Cohort* |
| Student Registration | **`Enrollment`** | `enrollments` | *Subscription*, *ExamStudent* |
| Faculty Availability | **`ProctorAvailability`** | `proctor_availabilities` | *FreeTime*, *ScheduleSlot* |
| Solved Timetable | **`ExamSchedule`** | `exam_schedules` | *Timetable*, *Roster* |
| Assignment Line Item | **`ScheduleAssignment`** | `schedule_assignments` | *Allocation*, *Booking* |

---

## 3. Entity-Relationship Diagram (ERD)

```mermaid
erDiagram
    AcademicLevel ||--o{ Exam : "groups (1:M)"
    Exam ||--o{ Enrollment : "has (1:M)"
    Student ||--o{ Enrollment : "registers (1:M)"
    
    Proctor ||--o{ ProctorAvailability : "declares (1:M)"
    TimeSlot ||--o{ ProctorAvailability : "applies_to (1:M)"

    Exam ||--o{ BenchmarkConstraint : "subject_a (1:M)"
    Exam ||--o{ BenchmarkConstraint : "subject_b (1:M)"

    ExamSchedule ||--o{ ScheduleAssignment : "contains (1:M)"
    Exam ||--o{ ScheduleAssignment : "scheduled_in (1:M)"
    Room ||--o{ ScheduleAssignment : "hosts (1:M)"
    TimeSlot ||--o{ ScheduleAssignment : "occupies (1:M)"
    Proctor ||--o{ ScheduleAssignment : "supervised_by (1:M)"

    User {
        int id PK
        string username UK
        string email UK
        string hashed_password
        string role
        boolean is_active
    }

    AcademicLevel {
        int id PK
        string code UK
        string name
        int year_number
    }

    Exam {
        int id PK
        string course_code UK
        string title
        int duration_minutes
        int student_count
        int academic_level_id FK
    }

    Student {
        int id PK
        string student_number UK
        string student_name
    }

    Enrollment {
        int id PK
        int exam_id FK
        int student_id FK
    }

    Room {
        int id PK
        string room_code UK
        int capacity
        int penalty
    }

    TimeSlot {
        int id PK
        date exam_date
        time start_time
        int duration_minutes
        int penalty
    }

    Proctor {
        string id PK
        string proctor_name
        int max_exams
        boolean is_active
    }

    ProctorAvailability {
        int id PK
        string proctor_id FK
        int time_slot_id FK
        boolean available
    }

    BenchmarkConstraint {
        int id PK
        string constraint_type
        int exam_a_id FK
        int exam_b_id FK
        string raw_line
    }

    ExamSchedule {
        int id PK
        string name
        string academic_year
        string term
        string status
        float objective_score
        float wall_time_seconds
        int conflict_count
        datetime created_at
    }

    ScheduleAssignment {
        int id PK
        int schedule_id FK
        int exam_id FK
        int room_id FK
        int time_slot_id FK
        string proctor_id FK
    }
```

---

## 4. Comprehensive Table Specifications

### 4.1 `users` Table
Stores authentication and administrative user credentials for the Examination Committee.

| Column | Type | Nullable | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `INTEGER` | No | `PRIMARY KEY AUTOINCREMENT` | Surrogate primary key |
| `username` | `VARCHAR(64)` | No | `UNIQUE, NOT NULL` | Login username |
| `email` | `VARCHAR(128)` | No | `UNIQUE, NOT NULL` | Institutional email |
| `hashed_password` | `VARCHAR(255)` | No | `NOT NULL` | Hashed password string |
| `full_name` | `VARCHAR(128)` | No | `NOT NULL` | User full name |
| `role` | `VARCHAR(32)` | No | `DEFAULT 'committee_member'` | Role (`admin`, `committee_member`, `viewer`) |
| `is_active` | `BOOLEAN` | No | `DEFAULT TRUE` | Account active flag |
| `created_at` | `DATETIME` | No | `DEFAULT CURRENT_TIMESTAMP` | Account creation timestamp |

- **Indexes:** `idx_users_username` on (`username`), `idx_users_email` on (`email`).

---

### 4.2 `academic_levels` Table
Stores undergraduate academic progression cohorts (Levels 1 to 4) required for **HC3**.

| Column | Type | Nullable | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `INTEGER` | No | `PRIMARY KEY` | Explicit cohort ID (1, 2, 3, 4) |
| `code` | `VARCHAR(16)` | No | `UNIQUE, NOT NULL` | Cohort code (`LVL-1` to `LVL-4`) |
| `name` | `VARCHAR(64)` | No | `NOT NULL` | Cohort title (`Academic Level 1`) |
| `year_number` | `INTEGER` | No | `CHECK (year_number BETWEEN 1 AND 4)` | Study year (1 to 4) |

- **Indexes:** `idx_academic_levels_code` on (`code`).

---

### 4.3 `exams` Table
Stores examination courses, duration, student enrollment aggregates, and academic level mapping.

| Column | Type | Nullable | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `INTEGER` | No | `PRIMARY KEY` | Benchmark integer index (0 to 606) |
| `course_code` | `VARCHAR(32)` | No | `UNIQUE, NOT NULL` | Course code (e.g. `CRS-000`) |
| `title` | `VARCHAR(128)` | No | `NOT NULL` | Course examination title |
| `duration_minutes` | `INTEGER` | No | `CHECK (duration_minutes > 0)` | Examination length in minutes |
| `student_count` | `INTEGER` | No | `CHECK (student_count >= 0)` | Total enrolled student count |
| `academic_level_id`| `INTEGER` | No | `FOREIGN KEY (academic_levels.id)` | Associated academic level (HC3) |

- **Indexes:** `idx_exams_course_code` on (`course_code`), `idx_exams_level_id` on (`academic_level_id`).
- **Foreign Keys:** `FOREIGN KEY (academic_level_id) REFERENCES academic_levels(id) ON DELETE RESTRICT`.

---

### 4.4 `students` Table
Stores individual university student records.

| Column | Type | Nullable | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `INTEGER` | No | `PRIMARY KEY` | Benchmark student ID (0 to 7882) |
| `student_number` | `VARCHAR(32)` | No | `UNIQUE, NOT NULL` | University student number (`STU-0`) |
| `student_name` | `VARCHAR(128)` | No | `NOT NULL` | Student display name |

- **Indexes:** `idx_students_number` on (`student_number`).

---

### 4.5 `enrollments` Table
Bridge table storing student-to-exam registrations (many-to-many relationship). Essential for constructing the student conflict graph (**HC9**).

| Column | Type | Nullable | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `INTEGER` | No | `PRIMARY KEY AUTOINCREMENT` | Surrogate primary key |
| `exam_id` | `INTEGER` | No | `FOREIGN KEY (exams.id)` | Reference to enrolled exam |
| `student_id`| `INTEGER` | No | `FOREIGN KEY (students.id)` | Reference to enrolled student |

- **Unique Constraints:** `UNIQUE (exam_id, student_id)` prevents duplicate enrollments.
- **Indexes:** `idx_enrollments_exam` on (`exam_id`), `idx_enrollments_student` on (`student_id`).
- **Foreign Keys:**
  - `FOREIGN KEY (exam_id) REFERENCES exams(id) ON DELETE CASCADE`
  - `FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE`

---

### 4.6 `rooms` Table
Stores examination venue capacities and penalty costs.

| Column | Type | Nullable | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `INTEGER` | No | `PRIMARY KEY` | Benchmark room ID (0 to 6) |
| `room_code` | `VARCHAR(32)` | No | `UNIQUE, NOT NULL` | Room venue identifier (`HALL-00`) |
| `capacity` | `INTEGER` | No | `CHECK (capacity > 0)` | Maximum seated capacity (HC4) |
| `penalty` | `INTEGER` | No | `CHECK (penalty >= 0), DEFAULT 0` | Room assignment penalty (SC6) |

- **Indexes:** `idx_rooms_room_code` on (`room_code`).

---

### 4.7 `time_slots` Table
Stores discrete examination periods across the examination period.

| Column | Type | Nullable | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `INTEGER` | No | `PRIMARY KEY` | Benchmark period ID (0 to 53) |
| `exam_date` | `DATE` | No | `NOT NULL` | Examination calendar date |
| `start_time` | `TIME` | No | `NOT NULL` | Period start time (`09:30:00`) |
| `duration_minutes` | `INTEGER` | No | `CHECK (duration_minutes > 0)` | Period length in minutes (HC5) |
| `penalty` | `INTEGER` | No | `CHECK (penalty >= 0), DEFAULT 0` | Period preference penalty (SC5) |

- **Indexes:** `idx_time_slots_date` on (`exam_date`).

---

### 4.8 `proctors` Table
Stores faculty proctoring identities and workload ceilings.

| Column | Type | Nullable | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `VARCHAR(16)` | No | `PRIMARY KEY` | Proctor ID code (`P001` to `P085`) |
| `proctor_name` | `VARCHAR(128)` | No | `NOT NULL` | Proctor display name |
| `max_exams` | `INTEGER` | No | `CHECK (max_exams > 0)` | Maximum allowable duties (SC3) |
| `is_active` | `BOOLEAN` | No | `DEFAULT TRUE` | Active availability status |

---

### 4.9 `proctor_availabilities` Table
Defines temporal proctoring eligibility across time slots (**HC6**).

| Column | Type | Nullable | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `INTEGER` | No | `PRIMARY KEY AUTOINCREMENT` | Surrogate primary key |
| `proctor_id` | `VARCHAR(16)` | No | `FOREIGN KEY (proctors.id)` | Reference to proctor |
| `time_slot_id`| `INTEGER` | No | `FOREIGN KEY (time_slots.id)` | Reference to time slot |
| `available` | `BOOLEAN` | No | `NOT NULL, DEFAULT TRUE` | Availability flag |

- **Unique Constraints:** `UNIQUE (proctor_id, time_slot_id)` prevents conflicting declarations.
- **Indexes:** `idx_proctor_avail_proctor` on (`proctor_id`), `idx_proctor_avail_slot` on (`time_slot_id`).
- **Foreign Keys:**
  - `FOREIGN KEY (proctor_id) REFERENCES proctors(id) ON DELETE CASCADE`
  - `FOREIGN KEY (time_slot_id) REFERENCES time_slots(id) ON DELETE CASCADE`

---

### 4.10 `benchmark_constraints` Table
Stores raw benchmark constraints (`AFTER`, `EXAM_COINCIDENCE`, `EXCLUSION`, `ROOM_EXCLUSIVE`).

| Column | Type | Nullable | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `INTEGER` | No | `PRIMARY KEY` | Benchmark constraint index (0 to 11) |
| `constraint_type` | `VARCHAR(32)` | No | `NOT NULL` | Constraint keyword |
| `exam_a_id` | `INTEGER` | No | `FOREIGN KEY (exams.id)` | First exam in constraint |
| `exam_b_id` | `INTEGER` | No | `FOREIGN KEY (exams.id)` | Second exam in constraint |
| `raw_line` | `VARCHAR(128)` | No | `NOT NULL` | Original benchmark text line |

- **Foreign Keys:**
  - `FOREIGN KEY (exam_a_id) REFERENCES exams(id) ON DELETE CASCADE`
  - `FOREIGN KEY (exam_b_id) REFERENCES exams(id) ON DELETE CASCADE`

---

### 4.11 `exam_schedules` Table
Stores solver execution sessions, objective scores, and timetable metadata.

| Column | Type | Nullable | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `INTEGER` | No | `PRIMARY KEY AUTOINCREMENT` | Surrogate primary key |
| `name` | `VARCHAR(128)` | No | `NOT NULL` | Schedule session title |
| `academic_year` | `VARCHAR(16)` | No | `NOT NULL` | Academic year (`2025-2026`) |
| `term` | `VARCHAR(16)` | No | `NOT NULL` | Academic term (`Term 1`, `Term 2`) |
| `status` | `VARCHAR(32)` | No | `NOT NULL` | Solver status (`OPTIMAL`, `FEASIBLE`) |
| `objective_score` | `FLOAT` | Yes | `NULL` | Final soft constraint penalty score |
| `wall_time_seconds`| `FLOAT` | No | `DEFAULT 0.0` | Total solver execution time |
| `conflict_count` | `INTEGER` | No | `DEFAULT 0` | Hard constraint conflict count |
| `created_at` | `DATETIME` | No | `DEFAULT CURRENT_TIMESTAMP` | Generation timestamp |

---

### 4.12 `schedule_assignments` Table
Stores individual assignments binding each exam to a room, period, and supervising proctor.

| Column | Type | Nullable | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `INTEGER` | No | `PRIMARY KEY AUTOINCREMENT` | Surrogate primary key |
| `schedule_id` | `INTEGER` | No | `FOREIGN KEY (exam_schedules.id)` | Schedule session reference |
| `exam_id` | `INTEGER` | No | `FOREIGN KEY (exams.id)` | Assigned exam |
| `room_id` | `INTEGER` | No | `FOREIGN KEY (rooms.id)` | Assigned room |
| `time_slot_id` | `INTEGER` | No | `FOREIGN KEY (time_slots.id)` | Assigned time slot |
| `proctor_id` | `VARCHAR(16)` | Yes | `FOREIGN KEY (proctors.id)` | Assigned supervising proctor |

- **Unique Constraints:** `UNIQUE (schedule_id, exam_id)` ensures an exam is scheduled at most once per schedule.
- **Indexes:**
  - `idx_assignments_schedule` on (`schedule_id`)
  - `idx_assignments_room_slot` on (`schedule_id`, `room_id`, `time_slot_id`)
  - `idx_assignments_proctor_slot` on (`schedule_id`, `proctor_id`, `time_slot_id`)
- **Foreign Keys:**
  - `FOREIGN KEY (schedule_id) REFERENCES exam_schedules(id) ON DELETE CASCADE`
  - `FOREIGN KEY (exam_id) REFERENCES exams(id) ON DELETE CASCADE`
  - `FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE RESTRICT`
  - `FOREIGN KEY (time_slot_id) REFERENCES time_slots(id) ON DELETE RESTRICT`
  - `FOREIGN KEY (proctor_id) REFERENCES proctors(id) ON DELETE SET NULL`
