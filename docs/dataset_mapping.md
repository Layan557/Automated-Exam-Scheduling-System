# ITC 2007 to System Domain Mapping Specification

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail — College of Computer Science and Software Engineering  
**Academic Year:** Graduation Project  
**Document Status:** Version 1.0 (Week 1 Foundation)  

---

## 1. Overview of Mapping Methodology

To transform the raw, flat-file benchmark instances from the **ITC 2007 Examination Timetabling Track** into a clean, relational domain model suitable for our MySQL database and Google OR-Tools CP-SAT solver, we classify every concept into one of three mapping categories:

1. **Direct Mapping:** 1-to-1 transfer where source attributes map directly to entity attributes without structural alteration.
2. **Derived Mapping:** Transformations where source structures are split, computed, or normalized into relational entities (e.g., parsing raw token lists into normalized bridge tables).
3. **Supplemental Mapping:** System-critical domain entities not present in the benchmark, introduced through verified synthetic or institutional data pipelines.

---

## 2. Comprehensive Domain Entity Mappings

### 2.1 ITC Exam $\rightarrow$ Project `Course` / `Exam`
- **Mapping Classification:** **Derived**
- **Source Concept:** Each line in `[Exams:<count>]` specifying `<duration>, <student_id_1>, <student_id_2>, ...`.
- **Target Entity:** `Course` / `Exam`
- **Attribute Transformation:**
  - `id`: Implicit 0-based line index (0 to $N-1$) in the raw file.
  - `course_code`: Derived synthetic code (e.g., `CS-000` to `CS-606`).
  - `title`: Derived synthetic name (e.g., `Course 000 Exam`).
  - `duration_minutes`: Direct numeric extraction from first token (`duration`).
  - `student_count`: Derived aggregate count of remaining tokens on the line (`len(tokens) - 1`).
  - `academic_level_id`: Foreign key reference populated via supplemental data.
  - `is_active`: Default `TRUE`.
- **Justification:** While duration is directly extracted, the exam line bundles student enrollments together. The entity separates the course metadata from its student roster, while storing `student_count` as a cached aggregate for rapid capacity checks (**HC4**).

---

### 2.2 ITC Student IDs $\rightarrow$ Project `Student` + `Enrollment`
- **Mapping Classification:** **Derived**
- **Source Concept:** Comma-separated student identifier tokens appearing across all exam lines.
- **Target Entities:**
  1. `Student` table
  2. `Enrollment` bridge table
- **Attribute Transformation:**
  - `Student.id`: Relational primary key.
  - `Student.student_number`: Extracted student identifier string (e.g., `STU-2829`).
  - `Student.name`: Generated student name placeholder (e.g., `Student 2829`).
  - `Enrollment.id`: Relational surrogate key.
  - `Enrollment.student_id`: Foreign key referencing `Student.id`.
  - `Enrollment.exam_id`: Foreign key referencing `Course`/`Exam.id`.
- **Justification:** Normalizing students into an authentic many-to-many relational bridge (`Enrollment`) eliminates flat-file redundancy and allows the constraint solver to construct the student conflict graph (**HC9**) via standard relational queries.

---

### 2.3 ITC Room $\rightarrow$ Project `Room`
- **Mapping Classification:** **Direct & Derived**
- **Source Concept:** Each line in `[Rooms:<count>]` specifying `<capacity>, <penalty>`.
- **Target Entity:** `Room`
- **Attribute Transformation:**
  - `id`: Implicit 0-based line index (0 to $R-1$).
  - `room_number`: Synthesized venue code (e.g., `Room-00`, `Hall-01`).
  - `building`: Synthesized building code (e.g., `Building A`, `Engineering Hall`).
  - `capacity`: Direct numeric extraction from first token.
  - `penalty_weight`: Direct numeric extraction from second token.
  - `is_active`: Default `TRUE`.
- **Justification:** Capacity and penalty are directly preserved. Room identifiers are augmented with friendly academic building/room designations for presentation in the Streamlit administrative interface.

---

### 2.4 ITC Period $\rightarrow$ Project `TimeSlot`
- **Mapping Classification:** **Derived**
- **Source Concept:** Each line in `[Periods:<count>]` specifying `DD:MM:YYYY, HH:MM:SS, duration, penalty`.
- **Target Entity:** `TimeSlot`
- **Attribute Transformation:**
  - `id`: Implicit 0-based line index (0 to $P-1$).
  - `exam_date`: Parsed from `DD:MM:YYYY` into ISO SQL `DATE` (`YYYY-MM-DD`).
  - `start_time`: Parsed from `HH:MM:SS` into standard SQL `TIME`.
  - `duration_minutes`: Direct numeric extraction from third token.
  - `end_time`: Derived computation: `start_time + duration_minutes`.
  - `penalty_weight`: Direct numeric extraction from fourth token.
  - `is_active`: Default `TRUE`.
- **Justification:** Translating flat period entries into typed dates and wall-clock times enables calendar-aware scheduling, distinct day tracking (**SC1**), and consecutive slot penalty calculations (**SC4**).

---

### 2.5 ITC Institutional Constraints $\rightarrow$ Project `InstitutionalConstraint`
- **Mapping Classification:** **Direct**
- **Source Concept:** Entries in `[PeriodHardConstraints]` and `[RoomHardConstraints]`.
- **Target Entity:** `InstitutionalConstraint`
- **Attribute Transformation:**
  - `AFTER` ($Exam_A, AFTER, Exam_B$): $Exam_A$ must be assigned to a period strictly greater than $Exam_B$.
  - `EXAM_COINCIDENCE` ($Exam_A, EXAM_COINCIDENCE, Exam_B$): $Exam_A$ and $Exam_B$ must share the exact same period.
  - `EXCLUSION` ($Exam_A, EXCLUSION, Exam_B$): $Exam_A$ and $Exam_B$ cannot share the same period.
  - `ROOM_EXCLUSIVE` ($Exam_A, ROOM_EXCLUSIVE$): $Exam_A$ cannot share its room with any other examination in that period.
- **Justification:** Preserves the exact benchmark hard constraints so our solver engine can be benchmarked against published academic literature.

---

### 2.6 ITC Solution Output $\rightarrow$ Project `ExamSchedule` & `ScheduleAssignment`
- **Mapping Classification:** **Derived**
- **Source Concept:** The solver assignment vector assigning each exam to a `(Period, Room)` tuple.
- **Target Entity:** `ExamSchedule` (header) and `ScheduleAssignment` (line items).
- **Attribute Transformation:**
  - `ExamSchedule`: Tracks master generation session (`id`, `term_name`, `solver_status`, `objective_score`, `execution_time_seconds`, `created_at`).
  - `ScheduleAssignment`: Explicit tuple mapping (`id`, `schedule_id`, `exam_id`, `room_id`, `time_slot_id`, `proctor_id`).
- **Justification:** ITC benchmarks only solve for `(Period, Room)`. Our system extends this into full institutional schedules by binding the assigned `Proctor` into the tuple.

---

## 3. Project-Specific Supplemental Mappings (No Direct ITC Equivalent)

The entities below have **no equivalent** in the ITC 2007 benchmark files. They are mandatory institutional requirements for the University of Hail and are integrated as **Supplemental Data**.

```mermaid
graph LR
    subgraph ITC 2007 Benchmark (Original)
        A[Exam]
        B[Student Enrollment]
        C[Room & Capacity]
        D[Period & Duration]
        E[Institutional Constraints]
    end

    subgraph Project Supplemental Data Tier (Added)
        F[AcademicLevel] -.->|Enforces HC3| A
        G[Proctor] -.->|Enforces HC2 & SC3| H[Schedule Assignment]
        I[ProctorAvailability] -.->|Enforces HC6| G
    end

    subgraph Solved Schedule
        H --> J[ExamSchedule]
    end
```

### 3.1 `AcademicLevel` (No Direct ITC Equivalent)
- **Mapping Classification:** **Supplemental**
- **Purpose:** Enforces **HC3** (courses of the same academic level cannot collide).
- **Data Source:** Programmatically assigned during Week 2 data preparation.
- **Strategy:** Exams are clustered into 8 discrete academic levels (Level 1 to Level 8, representing a 4-year degree plan). High-enrollment conflict cliques are assigned to distinct levels, ensuring an authentic academic progression.

### 3.2 `Proctor` (No Direct ITC Equivalent)
- **Mapping Classification:** **Supplemental**
- **Purpose:** Enforces **HC2** (no proctor double-booking) and **SC3** (workload equity).
- **Data Source:** Synthetic faculty roster generated during Week 2 data preparation.
- **Strategy:** A pool of faculty members is generated with realistic department affiliations and maximum allowable duties (`max_duties = 6–10`), sized to guarantee sufficient proctoring capacity across concurrent room sessions.

### 3.3 `ProctorAvailability` (No Direct ITC Equivalent)
- **Mapping Classification:** **Supplemental**
- **Purpose:** Enforces **HC6** (proctors only assigned during available slots).
- **Data Source:** Synthetic slot-by-slot availability matrix generated during Week 2 data preparation.
- **Strategy:** Each proctor is assigned availability across the 54 time slots, modeling realistic academic constraints (e.g., morning availability, off days, and research days).

---

## 4. Summary Mapping Verification Matrix

| Target System Entity | ITC 2007 Equivalent | Mapping Type | Source Integrity Check |
| :--- | :--- | :--- | :--- |
| **`Course` / `Exam`** | `[Exams:<count>]` line | Derived | Exact duration & student count verified. |
| **`Student`** | Student ID tokens | Derived | 7,883 unique students mapped. |
| **`Enrollment`** | Student-Exam pairs | Derived | 32,380 enrollment rows mapped. |
| **`Room`** | `[Rooms:<count>]` line | Direct / Derived | 7 rooms, capacities (60–260) verified. |
| **`TimeSlot`** | `[Periods:<count>]` line | Derived | 54 slots across 29 dates verified. |
| **`AcademicLevel`** | *None* | **Supplemental** | To be seeded in Week 2. |
| **`Proctor`** | *None* | **Supplemental** | To be seeded in Week 2. |
| **`ProctorAvailability`** | *None* | **Supplemental** | To be seeded in Week 2. |
| **`ExamSchedule`** | Solver Solution (`.sln`) | Derived | Solution persistent schema ready. |
