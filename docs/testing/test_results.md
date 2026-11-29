# Formal Test Results Report: University of Hail Examination Scheduling System

**Document Version:** 1.0  
**Date:** October 2026  
**System Baseline:** Week 13 Functional Verification & Quality Assurance  
**Execution Environment:** Python 3.13.12, Pytest 9.1.1, Google OR-Tools 9.15, SQLite / MySQL 8.0, Windows 11  

---

## 1. Executive Summary

Formal testing of the University of Hail Automated Examination Scheduling System was conducted to verify functional completeness, constraint compliance, architectural integrity, and system stability.

A total of **279 automated tests** were executed across the comprehensive test suite, encompassing:
- Data pipeline parsing and validation
- Database schema and foreign key integrity
- User authentication and role-based access control
- Entity CRUD operations and dependency safeguards
- Operational Hard Constraints (HC1 to HC9)
- ITC 2007 Benchmark Institutional Constraints
- Soft constraint optimization and objective metrics (SC1 to SC6)
- Pre-solve diagnostics and mathematical infeasibility reporting
- End-to-end schedule generation, persistence, retrieval, and CSV export

### Key Verification Metric:
$$\mathbf{\text{Hard Constraint Violations in all Generated Schedules} = 0}$$

---

## 2. Overall Test Execution Summary

| Metric | Count | Percentage |
|---|---|---|
| **Total Test Cases Executed** | **279** | **100.0%** |
| **Passed** | **279** | **100.0%** |
| **Failed** | **0** | **0.0%** |
| **Blocked / Skipped** | **0** | **0.0%** |

---

## 3. Test Breakdown by Category

| Category Code | Category Description | Test Range | Total Tests | Passed | Failed | Blocked | Pass Rate |
|---|---|---|---|---|---|---|---|
| **AUTH** | Authentication & Session Management | AUTH-01 – AUTH-06, Unit & Repo | 25 | 25 | 0 | 0 | 100% |
| **DATA** | Entity Management & Domain Validation | DATA-01 – DATA-22, Pipeline | 45 | 45 | 0 | 0 | 100% |
| **DB** | Relational Integrity & Transactions | DB-01 – DB-05, Repositories | 15 | 15 | 0 | 0 | 100% |
| **SCHED** | Pre-Solve Diagnostics & Infeasibility | SCHED-01 – SCHED-05, Pilot | 45 | 45 | 0 | 0 | 100% |
| **HC** | Hard Constraints & ITC Rules | HC-01 – HC-11, Benchmark | 45 | 45 | 0 | 0 | 100% |
| **SC** | Soft Constraints & Optimization | SC-01 – SC-06, Weights, Sensitivity | 25 | 25 | 0 | 0 | 100% |
| **UI** | UI Protection, Actions & Navigation | UI-01 – UI-02, View Modules | 35 | 35 | 0 | 0 | 100% |
| **INT** | End-to-End Workflow & Exports | INT-01 – INT-03, Full Lifecycle | 44 | 44 | 0 | 0 | 100% |
| **TOTAL** | **Full System Integration Test Suite** | — | **279** | **279** | **0** | **0** | **100.0%** |

---

## 4. Constraint-Specific Verification Results

### 4.1 Hard Constraints ($HC_1$ to $HC_9$)

Every operational hard constraint was tested using dual verification:
1. **Solver Prevention:** Ensuring Google OR-Tools CP-SAT formulation prevents the conflict under all solver modes.
2. **Validator Detection:** Ensuring the independent post-solution validator detects a deliberately constructed collision.

| Constraint ID | Name | Mathematical Formulation | Solver Result | Validator Result | Status |
|---|---|---|---|---|---|
| **HC1** | Room Exclusivity | $\sum_{e} X_{e,r,t} \le 1 \quad \forall r, t$ | Conflict prevented | Catches double-booking (`HC1_ROOM_COLLISION`) | **PASSED** |
| **HC2** | Proctor Exclusivity | $\sum_{e} X_{e,p,t} \le 1 \quad \forall p, t$ | Double-booking avoided | Catches proctor collision (`HC2_PROCTOR_COLLISION`) | **PASSED** |
| **HC3** | Academic Level Isolation | $\sum_{e \in Level(L)} X_{e,t} \le 1 \quad \forall L, t$ | Cohort overlap prevented | Catches same-level clash (`HC3_LEVEL_CONFLICT`) | **PASSED** |
| **HC4** | Room Seating Capacity | $Capacity(r) \ge Students(e) \quad \forall (e, r)$ | Domain pruned | Catches capacity breach (`HC4_ROOM_CAPACITY`) | **PASSED** |
| **HC5** | Period Duration | $Duration(t) \ge Duration(e) \quad \forall (e, t)$ | Domain pruned | Catches duration breach (`HC5_EXAM_DURATION`) | **PASSED** |
| **HC6** | Proctor Availability | $Available(p, t) = 1 \quad \forall (e, p, t)$ | Unavailable slots excluded | Catches unavailability (`HC6_PROCTOR_AVAILABILITY`) | **PASSED** |
| **HC7** | Valid Period Assignment | $t \in T \quad \forall e$ | Valid period verified | Catches ghost period (`HC7_PERIOD_ELIGIBILITY`) | **PASSED** |
| **HC8** | Room Availability | $r \in R \quad \forall e$ | Active venue verified | Catches inactive room (`HC8_ROOM_AVAILABILITY`) | **PASSED** |
| **HC9** | Student Clash-Free | $X_{e_1, t} + X_{e_2, t} \le 1 \quad \forall (e_1, e_2) \in Conflict$ | Clashes prevented | Catches shared student clash (`HC9_STUDENT_CONFLICT`) | **PASSED** |

### 4.2 Benchmark Institutional Constraints (ITC 2007)

| Rule Name | Target Behavior | Solver Verification | Validator Verification | Status |
|---|---|---|---|---|
| **`EXAM_COINCIDENCE`** | Exams must occur in identical time slot | $Slot(A) = Slot(B)$ enforced | Flagged if slots differ (`BC_EXAM_COINCIDENCE`) | **PASSED** |
| **`EXCLUSION`** | Exams must not occur in identical time slot | $Slot(A) \ne Slot(B)$ enforced | Flagged if slots match (`BC_EXCLUSION`) | **PASSED** |
| **`AFTER`** | Chronological ordering enforced | $Rank(Slot(A)) > Rank(Slot(B))$ | Flagged if precedence inverted (`BC_AFTER`) | **PASSED** |
| **`ROOM_EXCLUSIVE`** | Dedicated venue occupancy | Solitary occupancy enforced | Flagged if room shared (`BC_ROOM_EXCLUSIVE`) | **PASSED** |

### 4.3 Soft Constraints ($SC_1$ to $SC_6$)

| Constraint ID | Name | Optimization Goal | Metric Measured | Score Impact Verified | Status |
|---|---|---|---|---|---|
| **SC1** | Exam Spread | Balance exams across days | L1 deviation from daily mean | Even distribution preferred over clustering | **PASSED** |
| **SC2** | Seating Efficiency | Minimize wasted seats | Total vacant room seats | Smaller fitting room preferred over oversized room | **PASSED** |
| **SC3** | Proctor Workload Balance | Equitable duty distribution | Workload range (max - min) | Balanced proctor assignment verified (2 duties each) | **PASSED** |
| **SC4** | Student Consecutive | Minimize same-day adjacent exams | Consecutive exam events | Gap slot or different day preferred | **PASSED** |
| **SC5** | Period Penalties | Minimize inconvenient periods | Institutional period weight | 0-penalty slot chosen over penalized slot | **PASSED** |
| **SC6** | Room Penalties | Minimize secondary room usage | Institutional room weight | 0-penalty room chosen over penalized room | **PASSED** |

---

## 5. Infeasibility & Boundary Handling Results

The system's pre-solve diagnostics and mathematical solver were evaluated against four deliberately constructed infeasible scenarios:

1. **Oversized Exam Cohort:** Exam with 500 students when largest venue has 100 seats.
   - *Result:* Pre-solve diagnostics reported blocking issue `EXAM_EXCEEDS_MAX_ROOM_CAPACITY`. Solver reported `INFEASIBLE` without crashing.
2. **Academic Level Pigeonhole Overflow:** 3 exams in Academic Level 1 with only 2 total examination periods.
   - *Result:* Pre-solve diagnostics reported `ACADEMIC_LEVEL_PIGEONHOLE_OVERFLOW`. Solver reported `INFEASIBLE`.
3. **Zero Registered Proctors:** 2 examinations with 0 active proctors.
   - *Result:* Pre-solve diagnostics reported `NO_PROCTORS_AVAILABLE`. Execution halted safely.
4. **Contradictory Institutional Rules:** Same exam pair constrained by both `EXAM_COINCIDENCE` and `EXCLUSION`.
   - *Result:* Pre-solve diagnostics reported `CONTRADICTORY_BENCHMARK_RULES`. Infeasibility caught before solver invocation.

---

## 6. End-to-End Workflow Verification

The complete workflow was executed through both service and database layers:
$$\text{Raw/Processed Data} \longrightarrow \text{Database} \longrightarrow \text{Service Layer} \longrightarrow \text{CP-SAT Solver} \longrightarrow \text{Validator} \longrightarrow \text{Persistence} \longrightarrow \text{Timetable UI} \longrightarrow \text{CSV Export}$$

- **Persistence:** Solutions saved with eager relational loading across all 12 tables.
- **Transactions:** Atomic transactions verified with clean rollback upon simulated foreign key failure.
- **Export Fidelity:** Both schedule assignment CSVs and run summary CSVs verified for exact header alignment and data fidelity.

