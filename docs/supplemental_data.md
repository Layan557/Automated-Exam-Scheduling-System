# Supplemental Project Data Documentation

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail — College of Computer Science and Software Engineering  
**Academic Year:** Graduation Project  
**Document Status:** Version 1.0 (Week 2 Data Pipeline Foundation)  

---

## 1. Context & Data Provenance Statement

> [!IMPORTANT]
> **Strict Academic Provenance Policy:**  
> The raw benchmark dataset (**ITC 2007 Examination Timetabling - Track 1**) models examinations, students, rooms, periods, and native institutional constraints. It **does not contain** academic level classifications, proctoring personnel, or proctor availability schedules.
>
> All data described in this document and stored under `data/supplemental/` are **synthetic project-specific extensions** designed to fulfill the graduation project requirements for the University of Hail. They are generated via deterministic, reproducible algorithms and must never be misrepresented as original benchmark records.

---

## 2. Academic Levels (`data/supplemental/academic_levels.csv`)

### 2.1 Purpose & Motivation
The University of Hail examination guidelines require that:
> **Hard Constraint 3 (HC3):** Examinations belonging to courses of the same academic level (cohort/year) must not be scheduled at the exact same time slot.

Because ITC 2007 courses do not carry academic level tags, we synthesize a realistic multi-level undergraduate progression to enable the mathematical modeling and testing of **HC3**.

### 2.2 Schema Specification
| Column Name | Data Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `exam_id` | Integer | Primary Key, references `exams.csv(exam_id)` | Unique identifier of the examination. |
| `academic_level` | Integer | `1 <= academic_level <= 4` | Cohort year level (Level 1: Freshman, Level 2: Sophomore, Level 3: Junior, Level 4: Senior). |

### 2.3 Generation Methodology & Determinism
- **Algorithm:** Deterministic round-robin allocation over a seeded pseudorandom permutation of all examination IDs.
- **Fixed Random Seed:** `42`
- **Number of Levels:** `4` (representing a standard 4-year bachelor's degree program).
- **Cohort Balance:** For the 607 examinations in `exam_comp_set1.exam`:
  - **Level 1 (Freshman):** 152 exams
  - **Level 2 (Sophomore):** 152 exams
  - **Level 3 (Junior):** 152 exams
  - **Level 4 (Senior):** 151 exams
- **Reproducibility:** Executing `python scripts/build_dataset.py` with `--seed 42` produces identical level assignments on every run.

---

## 3. Proctor / Invigilator Roster (`data/supplemental/proctors.csv`)

### 3.1 Purpose & Motivation
University examinations require physical supervision by faculty proctors:
> **Hard Constraint 2 (HC2):** A proctor cannot supervise more than one exam in the same time slot.  
> **Soft Constraint 3 (SC3):** Proctor workloads must be distributed equitably across the faculty roster.

### 3.2 Sizing & Capacity Derivation
To ensure mathematical feasibility:
1. **Total Exam Duties:** In `exam_comp_set1.exam`, there are 607 examinations. Assuming 1 proctor per examination session, exactly 607 proctor duty allocations are required.
2. **Maximum Workload (`max_exams`):** Faculty members are subject to workload limits. Individual duty caps are set between 8 and 12 exams per faculty member across the 29-day examination window (average: 10 exams).
3. **Proctor Pool Size:**
   $$\text{Required Minimum Proctors} = \left\lceil \frac{607 \text{ exams}}{10 \text{ duties/proctor}} \right\rceil \approx 61 \text{ proctors}$$
   To guarantee scheduling flexibility and accommodate availability constraints without solver bottlenecks, a pool of **85 proctors** (`P001` through `P085`) is generated.
4. **Aggregate Capacity:**
   $$\sum_{p \in \text{Proctors}} \text{max\_exams}(p) = 848 \text{ duty slots} \gg 607 \text{ required slots}$$
   This ensures a safe 40% capacity margin over the required 607 duties.

### 3.3 Schema Specification
| Column Name | Data Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `proctor_id` | String (VARCHAR(8)) | Primary Key, format `P###` | Unique proctor code (e.g., `P001` to `P085`). |
| `proctor_name` | String (VARCHAR(64)) | Not Null | Synthetic identity (e.g., `Proctor 001`). No real names used. |
| `max_exams` | Integer | `8 <= max_exams <= 12` | Maximum allowable exam sessions the proctor can supervise. |

---

## 4. Proctor Slot Availability (`data/supplemental/proctor_availability.csv`)

### 4.1 Purpose & Motivation
Faculty members have teaching, research, and administrative commitments that prevent them from proctoring at all times:
> **Hard Constraint 6 (HC6):** A proctor may only be scheduled into a time slot where their availability flag is active (`available = 1`).

### 4.2 Feasibility Invariant & Generation Strategy
If availability is drawn purely at random, certain time slots could accidentally have fewer available proctors than the physical rooms operating in that period, rendering the schedule mathematically impossible.

To prevent this:
1. **Baseline Availability Rate:** Each proctor is assigned an independent baseline availability probability of $p = 0.85$ (85% available).
2. **Fixed Random Seed:** `44` (derived as `seed + 2`).
3. **Feasibility Invariant Guarantee:**
   $$\forall t \in \text{TimeSlots}: \quad \sum_{p \in \text{Proctors}} \text{available}(p, t) \ge \text{Total Rooms} = 7$$
   For every time slot $t$, the generator verifies that the number of available proctors is $\ge 7$. If fewer than 7 proctors are available, additional proctors in that slot are deterministically promoted from 0 to 1 until the threshold is satisfied.
4. **Empirical Distribution in `exam_comp_set1.exam`:**
   - Total slots: 54
   - Total proctors: 85
   - Total matrix entries: $85 \times 54 = 4,590$ records
   - Available slots: 3,923 (85.5% overall availability)
   - Minimum proctors available in any single slot: **65 proctors** (far exceeding the 7 rooms required).

### 4.3 Schema Specification
| Column Name | Data Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `proctor_id` | String (VARCHAR(8)) | Foreign Key referencing `proctors.csv` | Proctor identifier. |
| `time_slot_id` | Integer | Foreign Key referencing `time_slots.csv` | Period/time slot identifier (0 to 53). |
| `available` | Integer (0 or 1) | In `{0, 1}` | 1 if proctor is available; 0 if unavailable. |

---

## 5. Verification Commands
To regenerate and validate all supplemental datasets deterministically:
```powershell
# Rebuild all datasets using default seed 42
python scripts/build_dataset.py --instance data/raw/itc2007/exam_comp_set1.exam --seed 42

# Verify cross-table referential integrity
python scripts/validate_dataset.py
```
