# Dataset Evaluation and Selection Report

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail — College of Computer Science and Software Engineering  
**Academic Year:** Graduation Project  
**Phase:** Week 1 — Dataset Selection and Initial Exploration  

---

## 1. Project Dataset Requirements

The objective of this project is to develop an automated examination scheduling system for the University of Hail that eliminates hard scheduling conflicts, optimizes soft constraints, and assigns rooms, time slots, and proctors. To achieve this, the underlying dataset must supply comprehensive examination scheduling dimensions.

### 1.1 Mandatory System Data Requirements Checklist

| Requirement Dimension | Description | System Usage |
| :--- | :--- | :--- |
| **Examinations / Courses** | Unique identifiers for exams/courses needing scheduling. | Fundamental scheduling entity ($Exam$). |
| **Student Enrollments / Conflicts** | Direct student enrollments per exam or a pre-computed student conflict matrix. | Enforcement of **HC9** (no student has overlapping exams) and soft spread metrics. |
| **Academic Levels** | Cohort classification (e.g., Level 3, Level 4, Level 5 / Year 1–4). | Enforcement of **HC3** (courses of the same academic level cannot collide). |
| **Exam Durations** | Specific time length required for each exam (e.g., 60, 120, 180 min). | Enforcement of **HC5** (exam duration $\le$ time slot duration). |
| **Examination Dates & Times** | Calendar dates and designated daily start times. | Real-world timetable generation and date-based spread optimization (**SC1**, **SC4**). |
| **Examination Periods / Slots** | Discrete time intervals with defined operational lengths. | Time dimension assignment ($TimeSlot$). |
| **Rooms / Halls** | Physical venues available for conducting examinations. | Resource allocation dimension ($Room$). |
| **Room Capacities** | Seating capacity per examination hall. | Enforcement of **HC4** (room capacity $\ge$ student cohort count). |
| **Proctors / Invigilators** | Faculty members designated to supervise examinations. | Personnel supervision assignment ($Proctor$). |
| **Proctor Availability** | Slot-by-slot availability declarations for each proctor. | Enforcement of **HC6** (proctor scheduled only when available) and **HC2**. |
| **Hard Scheduling Constraints** | Inviolable institutional rules (e.g., exclusions, ordering, exclusivity). | Mathematical constraint formulation in the solver engine. |
| **Soft Scheduling Constraints** | Quality metrics (exam spread, consecutive exam penalties, room utilization). | Multi-objective penalty minimization in the solver. |

---

## 2. Comparison of Candidate Academic Datasets

Three primary candidate benchmarks in the academic timetabling literature were evaluated:
1. **ITC 2007 Examination Timetabling Dataset (Track 1):** Developed for the Second International Timetabling Competition (McCollum et al., 2007), derived from real institutional data from universities in the UK and internationally.
2. **Purdue / UniTime Examination Timetabling Dataset:** Benchmark data from Purdue University managed through the open-source UniTime academic scheduling system.
3. **University of Toronto Examination Timetabling Benchmark:** Historic benchmark compiled by Michael Carter et al. (1996), widely used for basic graph-coloring timetabling problems.

### 2.1 Benchmark Comparison Matrix

| Evaluation Criterion | ITC 2007 (Track 1) | Purdue / UniTime | Toronto Benchmark (Carter et al.) |
| :--- | :--- | :--- | :--- |
| **Primary Focus** | University Examination Timetabling | Comprehensive University Scheduling | Academic Exam Conflict Benchmarking |
| **Data Realism** | Real university instances (anonymized) | Real university semester data | Real university instances (1980s/1990s) |
| **Course / Exam Identifiers** | **Yes** (explicit exam list & IDs) | **Yes** (detailed course catalog) | **Yes** (exam index numbers) |
| **Student Enrollment Data** | **Yes** (individual student IDs per exam) | **Yes** (course enrollments & curriculum) | **Yes** (student enrollment lines) |
| **Exam Durations** | **Yes** (individual minutes per exam) | **Yes** (course credit & period lengths) | **No** (all exams assumed uniform length) |
| **Period Dates & Times** | **Yes** (explicit `DD:MM:YYYY`, `HH:MM:SS`) | **Yes** (exact academic calendar dates) | **No** (only abstract integer period IDs) |
| **Period Durations** | **Yes** (explicit minutes per period) | **Yes** (variable period slots) | **No** (abstract slots, no duration in min) |
| **Rooms & Venues** | **Yes** (explicit room index & list) | **Yes** (comprehensive campus rooms) | **No** (no physical rooms defined) |
| **Room Capacities** | **Yes** (exact seating counts per room) | **Yes** (classroom capacities & layouts) | **No** (capacities not modeled in base set) |
| **Period Penalties** | **Yes** (explicit penalty per slot) | **Yes** (time preferences) | **No** |
| **Room Penalties** | **Yes** (explicit room usage penalties) | **Yes** (room preferences) | **No** |
| **Institutional Constraints** | **Yes** (`AFTER`, `EXCLUSION`, `EXAM_COINCIDENCE`, `ROOM_EXCLUSIVE`) | **Yes** (extensive complex distribution constraints) | **No** (only clash graph from enrollments) |
| **Soft Constraint Objectives** | **Yes** (Spread, 2-in-a-row, 2-in-a-day, mixed durations, front-loading) | **Yes** (student conflicts, instructor preferences, room travel) | **Partial** (only consecutive period clash penalties) |
| **Academic Level Data** | **Missing** (Not provided in raw benchmark) | **Partial** (curriculum data in some sets) | **Missing** |
| **Proctor / Invigilator Data**| **Missing** (Not provided in raw benchmark) | **Missing** (exam proctoring separate) | **Missing** |
| **Proctor Availability** | **Missing** (Not provided in raw benchmark) | **Missing** | **Missing** |
| **Standard File Format** | Structured `.exam` files with bracketed headers | Complex XML formats (UniTime schema) | Multiple split files (`.exm`, `.stu`, `.slo`) |
| **Implementation Complexity** | **Balanced / Optimal** for graduation scope | **Excessively Complex** (huge XML schema) | **Insufficient** (lacks rooms and durations) |

---

## 3. Dataset Selection Decision

### 3.1 Selected Dataset
**ITC 2007 Examination Timetabling Benchmark Dataset (Track 1)**

### 3.2 Technical Justification for Selection
1. **Direct Alignment with Examination Scheduling:** ITC 2007 was formulated specifically by operational research experts to evaluate exam timetabling algorithms, capturing the exact trade-offs faced by university examination committees.
2. **Complete Resource Modeling:** Unlike the Carter/Toronto benchmark, ITC 2007 includes physical rooms and explicit room capacities. This enables the direct implementation and testing of **HC4** (room capacity limits) and **HC1** (room exclusivity).
3. **Temporal Heterogeneity:** Real exams have varying lengths (e.g., 60, 120, 180 minutes), and exam slots often have differing lengths. ITC 2007 models both exam duration and period duration in minutes, allowing verification of **HC5** (period duration limits).
4. **Authentic Student Conflict Graph:** ITC 2007 provides individual student IDs enrolled in each examination. This allows the system to construct realistic conflict graphs where thousands of students have overlapping exam commitments (**HC9**).
5. **Rich Benchmark Constraints:** The inclusion of institutional constraints (`AFTER`, `EXCLUSION`, `EXAM_COINCIDENCE`, `ROOM_EXCLUSIVE`) provides a rigorous benchmark for our constraint-satisfaction engine (Google OR-Tools CP-SAT).
6. **Feasible Academic Scope:** UniTime/Purdue datasets, while rich, introduce overwhelming enterprise complexity (e.g., departmental ownership, specialized seating distances, instructor travel times) that would distract from the core graduation project objectives. The Carter/Toronto dataset is overly simplistic and cannot support room or duration constraints. ITC 2007 strikes the ideal balance between academic rigor and practical implementability.

---

## 4. Transparent Identification of Missing Project Data

> [!IMPORTANT]
> **Data Provenance & Project Boundary Statement:**
> ITC 2007 was designed for international solver competition benchmarking and does **not** natively contain:
> 1. **Academic Levels (Study Years/Semesters):** The dataset does not label whether an exam belongs to Year 1, 2, 3, or 4.
> 2. **Proctors / Invigilators:** The dataset models exams, rooms, and students, but omits faculty proctoring rosters.
> 3. **Proctor Availability:** Time-slot-specific availability matrices for proctors do not exist in the benchmark.
>
> **Project Resolution:**
> In accordance with project engineering rules, we will **never** claim that academic levels or proctors originate from ITC 2007. Instead, these dimensions will be generated deterministically as **Supplemental Project-Specific Data** in `data/supplemental/` during Week 2 and integrated cleanly into the relational database.

---

## 5. Selected Initial Development Instance

To facilitate iterative development, testing, and debugging, an initial development instance was selected from the downloaded ITC 2007 instances.

### 5.1 Evaluated Instances in `data/raw/itc2007/`

| Instance File | Exams | Students | Enrollments | Periods | Rooms | Total Seats | Period Constraints | Room Constraints |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`simple_set.exam`** | 7 | 706 | 925 | 5 | 6 | 769 | 4 | 1 |
| **`exam_comp_set1.exam`** | 607 | 7,883 | 32,380 | 54 | 7 | 802 | 12 | 0 |
| **`exam_comp_set2.exam`** | 870 | 12,484 | 37,379 | 40 | 49 | 4,076 | 12 | 2 |
| **`exam_comp_set3.exam`** | 934 | 16,365 | 61,150 | 36 | 48 | 5,212 | 170 | 15 |
| **`exam_comp_set4.exam`** | 273 | 4,421 | 21,740 | 21 | 1 | 1,200 | 40 | 0 |

### 5.2 Selection Rationale: `exam_comp_set1.exam`
`exam_comp_set1.exam` was selected as our **Primary Initial Development Instance** for the following technical reasons:
1. **Realistic Scale:** 607 examinations and 7,883 unique students represent a full-sized university semester examination session, ensuring our solver architecture is designed for real-world academic loads from Day 1.
2. **Manageable Room Topology:** With 7 distinct rooms (capacities ranging from 60 to 260 seats), room assignment involves meaningful capacity checks and exclusivity constraints without the computational explosion of 49 distinct rooms found in Set 2.
3. **Rich Temporal Distribution:** 54 examination periods spread over 29 calendar days provide ample room to test daily spread (**SC1**) and consecutive exam avoidance (**SC4**).
4. **Presence of Diverse Hard Constraints:** Contains 12 explicit institutional constraints across three distinct types (9 `AFTER`, 2 `EXAM_COINCIDENCE`, and 1 `EXCLUSION`), allowing full verification of constraint logic.
5. **Micro-Testing Companion:** `simple_set.exam` (7 exams, 5 periods, 6 rooms) is retained as a rapid automated test fixture for `pytest` unit tests, ensuring instantaneous test suite feedback during development cycles.

---

## 6. Conclusion
The ITC 2007 Examination Timetabling Dataset fulfills all structural requirements for our constraint-based scheduling engine, with missing academic-level and proctor attributes cleanly segregated into supplemental data layers. `exam_comp_set1.exam` provides the benchmark baseline for development, backed by `simple_set.exam` for rapid continuous integration testing.
