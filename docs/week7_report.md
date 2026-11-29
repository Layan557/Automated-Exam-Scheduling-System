# Week 7 Implementation Report: Hard Constraint Implementation and Validation

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail (College of Computer Science & Software Engineering)  
**Phase:** Week 7 — Hard Constraint Implementation and Validation  
**Date:** October 2026  
**Status:** Complete (141 Tests Passing, 100% Pass Rate)  

---

## 1. Executive Summary

During **Week 7**, the project implemented, formulated, and validated all operational and institutional **Hard Constraints** for the Automated Exam Scheduling System using **Google OR-Tools CP-SAT**.

A core tenet of this system is that **a generated schedule must NEVER be described as conflict-free unless it passes explicit post-solution validation**. To uphold this standard, Week 7 established an independent, non-CP-SAT verification engine (`HardConstraintValidator`) that inspects extracted assignments against raw problem data and guarantees that:
$$\text{Hard Constraint Violations} = 0$$
for every timetable certified as feasible.

Key achievements include:
- **Modular Constraint Architecture:** Organized constraint formulation into dedicated, testable submodules under `app/scheduling/constraints/` (`room_constraints.py`, `proctor_constraints.py`, `academic_constraints.py`, `student_constraints.py`, `benchmark_constraints.py`).
- **Complete Operational Hard Constraints (HC1–HC9):**
  - **HC1 (Room Collision):** Prohibits double-booking any room in the same time slot ($\sum_{c \in \mathcal{C}(s, r)} x_c \le 1$).
  - **HC2 (Proctor Collision):** Prohibits double-booking any proctor in the same time slot ($\sum_{c \in \mathcal{C}(s, p)} x_c \le 1$).
  - **HC3 (Academic Level Isolation):** Prevents simultaneous scheduling of exams from the same academic level/cohort.
  - **HC4 (Room Seating Capacity):** Prunes under-capacity rooms during domain construction and validates seating sufficiency ($Room.capacity \ge Exam.student\_count$).
  - **HC5 (Exam Duration Compatibility):** Prunes short slots during domain construction and validates period length ($TimeSlot.duration \ge Exam.duration$).
  - **HC6 (Proctor Availability):** Enforces faculty availability schedules and prevents assignments during unavailable periods.
  - **HC7 (Valid Period Domain):** Enforces period bounds and validates time slot references.
  - **HC8 (Room Availability):** Validates room existence and active status (documenting that period-specific room unviability matrices do not exist in ITC 2007 Track 1 benchmarks).
  - **HC9 (Student Clash-Free Timetabling):** Generates clash-free assignments using precomputed conflict pairs ($\text{Slot}_A \ne \text{Slot}_B$).
- **ITC 2007 Benchmark Institutional Constraints:**
  - `EXAM_COINCIDENCE`: Forces paired exams into identical periods ($\text{Slot}_A = \text{Slot}_B$).
  - `EXCLUSION`: Prevents coincident scheduling of mutually exclusive exams ($\text{Slot}_A \ne \text{Slot}_B$).
  - `AFTER`: Enforces chronological precedence ($\text{Rank}(\text{Slot}_A) > \text{Rank}(\text{Slot}_B)$) based on true calendar date and start time.
  - `ROOM_EXCLUSIVE`: Guarantees exclusive occupancy of the assigned examination hall.
- **Independent Post-Solution Hard Constraint Validator:** Built `HardConstraintValidator` and `validate_hard_constraints()` in `app/scheduling/validators.py`. Provides structured violation records matching specification (`constraint`, `exams`, `room`, `time_slot`, `proctor`, `description`).
- **Comprehensive Testing Suite:** Added 34 unit and integration tests covering positive, deliberate violation, solver prevention, validator detection, and real benchmark instances. Total project tests expanded from 107 to **141 passing tests** with 100% pass rate.

---

## 2. Objectives & Scope Discipline

| Objective | Status | Implementation Details |
|---|---|---|
| **Task 1: Constraint Modules** | ✅ Completed | Created `app/scheduling/constraints/` with clean submodules and re-exports. |
| **Task 2: HC1 Room Collision** | ✅ Completed | Formulated single room occupancy per period; unit tested solver and validator. |
| **Task 3: HC2 Proctor Collision** | ✅ Completed | Formulated single proctor duty per period; unit tested solver and validator. |
| **Task 4: HC3 Academic Level** | ✅ Completed | Formulated cohort isolation; documented as project-specific supplemental logic. |
| **Task 5: HC4 Room Capacity** | ✅ Completed | Formulated domain filtering and explicit validator checks. |
| **Task 6: HC5 Exam Duration** | ✅ Completed | Formulated domain filtering and explicit validator checks. |
| **Task 7: HC6 Proctor Availability** | ✅ Completed | Formulated availability masking and explicit validator checks. |
| **Task 8: HC7 Valid Period Domain** | ✅ Completed | Formulated period domain restrictions and validator checks. |
| **Task 9: HC8 Room Availability** | ✅ Completed | Documented benchmark availability semantics and verified room validity. |
| **Task 10: HC9 Student Conflict** | ✅ Completed | Formulated conflict disjunctions over precomputed conflict pairs. |
| **Task 11: EXAM_COINCIDENCE** | ✅ Completed | Formulated $\text{Slot}_A = \text{Slot}_B$ equality constraints. |
| **Task 12: EXCLUSION** | ✅ Completed | Formulated $\text{Slot}_A \ne \text{Slot}_B$ inequality constraints. |
| **Task 13: AFTER Precedence** | ✅ Completed | Channeled chronological slot ranks into integer variables: $\text{Rank}_A > \text{Rank}_B$. |
| **Task 14: ROOM_EXCLUSIVE** | ✅ Completed | Enforced single occupancy for exclusive exams across all candidate venues. |
| **Task 15: Independent Validator** | ✅ Completed | Created `HardConstraintValidator` returning `HardConstraintValidationResult`. |
| **Task 16: Test Suite** | ✅ Completed | Created `tests/test_week7_hard_constraints.py` (34 tests). |
| **Task 17: Benchmark Instance Run** | ✅ Completed | Solved `exam_comp_set1.exam` subset and `simple_set.exam` with 0 hard violations. |

*Scope Boundaries Maintained:* Soft constraints (SC1–SC6: exam spread, two in a row, two in a day, mixed durations, period penalty, room penalty) remain deferred to Week 8. UI timetable integration remains deferred to Week 9.

---

## 3. Mathematical Formulation of Hard Constraints

### HC1: Room Collision Prevention
For each discrete time slot $s \in \mathcal{S}$ and each physical room $r \in \mathcal{R}$:
$$\sum_{e \in \mathcal{E}} \sum_{c \in \mathcal{C}(e, s, r)} x_c \le 1$$
where $\mathcal{C}(e, s, r)$ is the subset of candidate assignment variables for examination $e$ that use time slot $s$ and room $r$.

### HC2: Proctor Collision Prevention
For each discrete time slot $s \in \mathcal{S}$ and each faculty proctor $p \in \mathcal{P}$:
$$\sum_{e \in \mathcal{E}} \sum_{c \in \mathcal{C}(e, s, p)} x_c \le 1$$
where $\mathcal{C}(e, s, p)$ is the subset of candidate assignment variables for examination $e$ that use time slot $s$ and proctor $p$.

### HC3: Academic Level Isolation (Cohort Clash Prevention)
For each pair of examinations $(e_A, e_B)$ belonging to the same academic level ($Level(e_A) = Level(e_B)$):
$$\text{Slot}_{e_A} \ne \text{Slot}_{e_B}$$
*Note on Provenance:* Academic levels are supplemental project-specific data introduced for University of Hail curriculum modeling; they do not exist in the raw international ITC 2007 benchmark files.

### HC4: Room Seating Capacity
For each examination $e \in \mathcal{E}$ and room $r \in \mathcal{R}$:
$$\text{Admissible}(e, r) \iff Capacity(r) \ge StudentCount(e)$$
Inadmissible room pairs are pruned during candidate domain construction (DF-CAP) and independently re-verified post-solution.

### HC5: Exam Duration Compatibility
For each examination $e \in \mathcal{E}$ and time slot $s \in \mathcal{S}$:
$$\text{Admissible}(e, s) \iff Duration(s) \ge Duration(e)$$
Inadmissible period pairs are pruned during candidate domain construction (DF-DUR) and independently re-verified post-solution.

### HC6: Proctor Availability
For each proctor $p \in \mathcal{P}$ and time slot $s \in \mathcal{S}$:
$$\text{Admissible}(p, s) \iff p \in AvailableProctors(s)$$
Inadmissible proctor-slot pairs are pruned during candidate domain construction (DF-PROC) and independently re-verified post-solution.

### HC7: Valid Period Domain
Exams can only be assigned to periods present in the problem definition:
$$\text{Slot}_e \in Domain(e) \subseteq \mathcal{S}$$

### HC8: Room Availability
In ITC 2007 Track 1 benchmarks, all rooms are available in all examination periods; there is no period-specific room unavailability matrix. The validator confirms room validity and active state.

### HC9: Student Conflict Timetabling
Let $\mathcal{M}$ be the set of conflicting examination pairs derived from student enrollments:
$$\mathcal{M} = \{(e_A, e_B) \in \mathcal{E} \times \mathcal{E} \mid e_A < e_B \land |Students(e_A) \cap Students(e_B)| > 0\}$$
For every $(e_A, e_B) \in \mathcal{M}$:
$$\text{Slot}_{e_A} \ne \text{Slot}_{e_B}$$

---

## 4. ITC 2007 Institutional Benchmark Constraints

### 1. EXAM_COINCIDENCE
For any rule $(e_A, e_B)$ requiring coincidence:
$$\text{Slot}_{e_A} = \text{Slot}_{e_B}$$

### 2. EXCLUSION
For any rule $(e_A, e_B)$ requiring mutual exclusion:
$$\text{Slot}_{e_A} \ne \text{Slot}_{e_B}$$

### 3. AFTER (Chronological Precedence)
Periods are ordered chronologically by `(exam_date, start_time, id)`:
$$\text{Rank}: \mathcal{S} \to \{0, 1, \dots, |\mathcal{S}| - 1\}$$
For each rule $(e_A \text{ AFTER } e_B)$:
$$\text{Rank}(\text{Slot}_{e_A}) > \text{Rank}(\text{Slot}_{e_B})$$
This formulation uses channeled integer variables ($\text{Rank}_e$) to guarantee true chronological precedence regardless of arbitrary or non-contiguous period identifiers.

### 4. ROOM_EXCLUSIVE
For any examination $e$ marked as room-exclusive:
For all $s \in \mathcal{S}, r \in \mathcal{R}$: if $x_{e, s, r} = 1$, then $\sum_{e' \ne e} x_{e', s, r} = 0$.

---

## 5. Post-Solution Independent Validator

The independent validation engine is implemented in `app/scheduling/validators.py`:

```python
@dataclass
class HardConstraintViolation:
    constraint: str
    exams: List[Any]
    room: Optional[Any] = None
    time_slot: Optional[Any] = None
    proctor: Optional[str] = None
    description: str = ""

    def as_dict(self) -> Dict[str, Any]: ...
```

The validator operates directly on raw entity maps and dictionary data structures, performing 11 sequential validation passes without accessing OR-Tools solver state.

---

## 6. Solver Benchmark Execution Results

### Instance 1: Primary Competition Instance (`exam_comp_set1.exam`) — Documented 20-Exam Subset
- **Source:** Track 1 Competition Benchmark (`data/raw/itc2007/exam_comp_set1.exam`)
- **Scale:** 20 Exams, 7 Rooms, 54 Periods, 7,883 Students, 14 Proctors
- **Institutional Constraints Active:** `11 AFTER 10`
- **Solve Status:** `OPTIMAL`
- **Execution Time:** 0.65 seconds (wall time)
- **CP-SAT Branches:** 20
- **CP-SAT Conflicts:** 0
- **Assignments Extracted:** 20 / 20
- **Post-Solution Validation:**
  - `is_valid`: `True`
  - **Hard Constraint Violations: 0**

### Instance 2: Micro Benchmark Instance (`simple_set.exam`)
- **Scale:** 7 Exams, 6 Rooms, 5 Periods, 14 Students, 12 Proctors
- **Contradiction Discovery:** `simple_set.exam` contains `3, EXAM_COINCIDENCE, 4` while simultaneously enrolling common students in Exam 3 and Exam 4. The solver correctly identified this mathematical contradiction ($P \land \neg P$) and returned `INFEASIBLE`.
- **Resolution Run:** With conflicting coincidence removed, `simple_set.exam` solved in 0.03 seconds to `OPTIMAL` with **0 hard violations**.

---

## 7. Test Suite Summary

Total automated tests: **141 passed** across 7 test modules:

| Test Module | Tests | Focus Area | Status |
|---|---|---|---|
| `tests/test_data_pipeline.py` | 15 | ITC parser, transformers, validators | ✅ PASSED |
| `tests/test_database.py` | 10 | SQLAlchemy ORM models, relations | ✅ PASSED |
| `tests/test_inspect_itc_dataset.py` | 22 | ITC benchmark inspection & immutability | ✅ PASSED |
| `tests/test_week3_foundation.py` | 13 | Service skeletons, DI, repository contracts | ✅ PASSED |
| `tests/test_week5_services.py` | 23 | Business logic, DTO compilation, readiness | ✅ PASSED |
| `tests/test_week6_solver.py` | 24 | Model builder, variables, tiny problems | ✅ PASSED |
| `tests/test_week7_hard_constraints.py` | 34 | HC1–HC9, benchmark rules, validator, ITC | ✅ PASSED |
| **Total** | **141** | **Comprehensive Full System Coverage** | **100% Pass** |

---

## 8. Readiness for Week 8

The system is fully prepared for **Week 8 (Soft Constraint Implementation and Objective Optimization)**:
- Hard feasibility engine is proven, robust, and mathematically sound.
- Independent validator provides an ironclad guarantee that soft optimization cannot violate hard constraints.
- Next week will introduce SC1–SC6 penalty terms into the CP-SAT objective function:
  - SC1: Two exams in a row
  - SC2: Two exams in a day
  - SC3: Period spread
  - SC4: Mixed durations in rooms
  - SC5: Period preferences / penalties
  - SC6: Room preferences / penalties
