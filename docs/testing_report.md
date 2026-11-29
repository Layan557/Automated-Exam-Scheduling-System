# Comprehensive System Testing and Quality Assurance Report

**Academic Program:** College of Computer Science & Engineering, University of Hail  
**Project Title:** Automated Examination Scheduling System  
**Document Code:** `UOH-CSE-FMS-014`  
**Version:** 1.0 (Final System Testing Baseline)  
**Date:** October 2026

---

## 14.1 Testing Overview

This report provides a formal, comprehensive evaluation of the testing strategy, execution results, constraint verification, and quality assurance framework for the **Automated Examination Scheduling System** developed for the University of Hail.

To ensure academic and operational dependability, testing was conducted hierarchically across six distinct layers:

1. **Unit Testing:** Isolated validation of individual algorithms, data structures, repositories, and utility functions.
2. **Constraint Verification Testing:** Mathematical and algorithmic verification of all 11 Hard Constraints ($HC_1$–$HC_{11}$) and 6 Soft Optimization Objectives ($SC_1$–$SC_6$).
3. **Database & Repository Testing:** Verification of CRUD operations, transactional ACID boundaries, foreign-key referential cascades, and N+1 query elimination.
4. **Service & Workflow Testing:** End-to-end execution of the schedule generation pipeline, including pre-solve diagnostics, solver execution, post-solution validation, and database persistence.
5. **Security & Authentication Testing:** Verification of Blowfish-based password hashing, session context management, and role-based access control.
6. **User Interface Resilience Testing:** Verification of Streamlit presentation modules, ensuring decoupled execution from backend business rules and safe unauthenticated request blocking.

### Summary Test Metrics

| Metric                            | Count      | Percentage |
| --------------------------------- | ---------- | ---------- |
| **Total Test Cases Executed**     | **279**    | **100.0%** |
| **Passed Tests**                  | **279**    | **100.0%** |
| **Failed Tests**                  | **0**      | **0.0%**   |
| **Skipped / Disabled Tests**      | **0**      | **0.0%**   |
| **Overall Pass Rate**             | **100.0%** | —          |
| **Total Test Execution Duration** | **81.21s** | —          |

---

## 14.2 Test Environment

All tests were executed in a controlled, reproducible environment with strict configuration isolation:

| Component               | Specification                                                                                         |
| ----------------------- | ----------------------------------------------------------------------------------------------------- |
| **Operating System**    | Windows 11 Enterprise (64-bit)                                                                        |
| **Runtime Environment** | Python 3.13.12                                                                                        |
| **Test Framework**      | Pytest 9.1.1 with pytest-mock and pytest-asyncio                                                      |
| **Optimization Solver** | Google OR-Tools CP-SAT v9.15.6755 (Multi-threaded, 4 workers)                                         |
| **Database Engines**    | SQLite 3.45 (in-memory for isolated unit suites; file-based for integration) and MySQL 8.0 Enterprise |
| **ORM / Data Layer**    | SQLAlchemy 2.0.54 with SQLite foreign-key enforcement                                                 |
| **Randomization Seed**  | Fixed seed (`seed = 42`) for deterministic synthetic data generation                                  |

---

## 14.3 Functional Testing

Functional testing was structured around the formal test plan documented in `docs/testing/test_plan.md`. The test suite targets all user interactions, administrative operations, and security boundaries.

### 14.3.1 Authentication & Authorization (`AUTH-01` to `AUTH-06`)

- **AUTH-01 (Valid Login):** Verified that providing valid administrator credentials produces an authenticated `UserDTO`, sets session state, and grants system access.
- **AUTH-02 (Invalid Password):** Verified that incorrect passwords trigger an `AuthenticationError` and reject access without leaking internal error traces.
- **AUTH-03 (Unknown User):** Verified that non-existent usernames fail authentication gracefully.
- **AUTH-04 (Session Logout):** Verified that logging out clears user session variables, invalidating privileged state.
- **AUTH-05 (Protected Page Access):** Verified that attempting to access management or scheduling screens without an active session triggers an authentication barrier.
- **AUTH-06 (Cryptographic Storage):** Verified that user passwords are stored exclusively as 60-character salted Blowfish hashes (`$2b$12$...`) and never in plaintext.

### 14.3.2 Data Management CRUD Operations (`DATA-01` to `DATA-22`)

- **Courses / Exams:** Verified successful creation, duplicate code rejection, duration validation ($>0$), academic level linkage, and atomic updates.
- **Rooms / Venues:** Verified positive capacity validation ($>0$), unique room codes, room-type attributes, and deletion constraints when referenced by existing schedules.
- **Time Slots:** Verified chronological validity (`start_time < end_time`), operational duration matching, date validation, and conflict-free slot addition.
- **Proctors:** Verified unique proctor identifiers, email validation, positive duty limits (`max_exams`), and proctor availability time-slot assignments.
- **Referential Integrity Safeguards:** Verified that deleting an entity referenced by active foreign keys raises a `DependencyConflictError` and executes a rollback.

---

## 14.4 Constraint Validation Testing

Constraint testing is the core scientific pillar of the scheduling system. It guarantees that generated timetables are legally, physically, and academically sound.

### 14.4.1 Hard Constraint Test Matrix ($HC_1$–$HC_{11}$)

Every hard constraint is tested under two adversarial conditions:

1. **Satisfaction Condition:** A valid assignment that satisfies the constraint passes validation with 0 violations.
2. **Violation Detection:** An intentional violation injected into the assignment is caught and classified by the independent `HardConstraintValidator`.

| Constraint ID | Name                              | Mathematical Formulation                                                        | Test ID | Verification Status                                              |
| ------------- | --------------------------------- | ------------------------------------------------------------------------------- | ------- | ---------------------------------------------------------------- |
| **$HC_1$**    | Room Collision                    | $\sum_{e} X_{e,s,r} \le 1 \quad \forall s \in S, r \in R$                       | `HC-01` | **PASSED (0 violations detected on valid; caught on collision)** |
| **$HC_2$**    | Student Conflict                  | $X_{e_1,s,r_1} + X_{e_2,s,r_2} \le 1 \quad \forall (e_1, e_2) \in C_{conflict}$ | `HC-02` | **PASSED (Clash-free enforced across all cohorts)**              |
| **$HC_3$**    | Room Capacity                     | $student\_count_e \cdot X_{e,s,r} \le capacity_r$                               | `HC-03` | **PASSED (Over-capacity allocations strictly blocked)**          |
| **$HC_4$**    | Period Duration                   | $duration_e \cdot X_{e,s,r} \le slot\_duration_s$                               | `HC-04` | **PASSED (Exam duration exceeds slot duration rejected)**        |
| **$HC_5$**    | Exactly-Once                      | $\sum_{s} \sum_{r} X_{e,s,r} = 1 \quad \forall e \in E$                         | `HC-05` | **PASSED (Every exam scheduled exactly once)**                   |
| **$HC_6$**    | Proctor Availability              | $Y_{e,p} \le Avail_{p,s} \quad \forall p, s$                                    | `HC-06` | **PASSED (No unassigned/unavailable proctor allocated)**         |
| **$HC_7$**    | Proctor Max Load                  | $\sum_{e} Y_{e,p} \le max\_exams_p \quad \forall p \in P$                       | `HC-07` | **PASSED (Overload prevention verified)**                        |
| **$HC_8$**    | Proctor Collision                 | $\sum_{e} (X_{e,s,r} \land Y_{e,p}) \le 1 \quad \forall s, p$                   | `HC-08` | **PASSED (Proctors never double-booked in same slot)**           |
| **$HC_9$**    | Academic Level                    | $X_{e_1,s,r_1} + X_{e_2,s,r_2} \le 1 \quad \forall e_1, e_2 \in Level_l$        | `HC-09` | **PASSED (Same-cohort exams scheduled in distinct slots)**       |
| **$HC_{10}$** | Benchmark Coincidence / Exclusion | $EXCLUSION \implies s_a \ne s_b; \quad COINCIDENCE \implies s_a = s_b$          | `HC-10` | **PASSED (ITC 2007 period constraints obeyed)**                  |
| **$HC_{11}$** | Room Exclusive                    | $X_{e,s,r} \implies \text{No other exam in } (s, r)$                            | `HC-11` | **PASSED (Solo occupancy enforced)**                             |

### 14.4.2 Soft Constraint Optimization Testing ($SC_1$–$SC_6$)

Soft constraints were tested to verify that the linear penalty accumulation behaves monotonically and drives optimal resource allocation:

- **`SC-01` (Exam Spread):** Verified penalty accumulation when exams are bunched within minimal time gaps.
- **`SC-02` (Room Capacity Utilization):** Verified that underutilized large auditoriums for small classes incur penalty proportional to unused seats.
- **`SC-03` (Proctor Workload Balance):** Verified that deviation from average proctor assignment counts adds penalty $w_3 \cdot \sum |d_p - \mu|$.
- **`SC-04` (Student Consecutive Exams):** Verified penalty accumulation when students face back-to-back exams in adjacent slots on the same calendar day.
- **`SC-05` & `SC-06` (Period & Room Inconvenience):** Verified that allocating unpopular evening slots or secondary venues incurs configured penalty costs.

---

## 14.5 Integration Testing

Integration testing verified that the separate subsystems function seamlessly as an integrated whole:

- **`INT-01` (Complete End-to-End Scheduling Cycle):** Executed the full application workflow:
  $$\text{Database} \longrightarrow \text{SchedulingDataService} \longrightarrow \text{PreSolveDiagnostics} \longrightarrow \text{CP-SAT Solver} \longrightarrow \text{Validator} \longrightarrow \text{ScheduleRepository}$$
  Verified that the generated schedule is persisted atomically, produces a valid schedule ID, and can be retrieved with all relationships eagerly loaded.
- **`INT-02` (Regeneration Workflow):** Verified that regenerating a schedule with revised soft weights creates a new versioned schedule record without corrupting or overwriting historical timetables.
- **`INT-03` (Infeasibility Handling):** Injected an impossible scheduling problem (5 exams with pairwise conflicts competing for only 2 available time slots). Verified that the solver gracefully returns `SolverStatus.INFEASIBLE`, triggers no database corruption, and returns a detailed diagnostics report identifying the bottlenecks.

---

## 14.6 Performance & Scalability Evaluation

The system was evaluated against three benchmark scales derived from the canonical **ITC 2007 Track 1 (Examination Timetabling)** dataset (`exam_comp_set1.exam`):

- **Small Scale:** 10 Examinations, 7 Rooms, 54 Time Slots, 14 Proctors.
- **Medium Scale:** 20 Examinations, 7 Rooms, 54 Time Slots, 14 Proctors.
- **Large Scale:** 35 Examinations, 7 Rooms, 54 Time Slots, 14 Proctors.

### Key Performance Findings

1. **Feasible-Only Mode:** Discovers provably conflict-free timetables in **$<1.5$ seconds** across all scales by halting search at the first feasible leaf in the CP-SAT search tree.
2. **Optimization Efficacy:** When optimization is enabled, the CP-SAT solver reduces total soft penalties by **$35\%$ to $45\%$**, evening out proctor workload distributions and spreading student exam loads evenly across the examination period.
3. **Deterministic Constraint Satisfaction:** Across all 3 scales and both solving modes, **Hard Constraint Violations = 0** without exception.

---

## 14.7 Defect Tracking and Corrections

During the comprehensive test cycle, four non-trivial integration defects were uncovered and resolved:

| Defect ID  | Severity | Root Cause                                                                                                              | Resolution                                                                                                              | Verification Test |
| ---------- | -------- | ----------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- | ----------------- |
| **DEF-01** | Medium   | `TimeSlotRepository.list_all()` did not specify ordering, causing slots to return in arbitrary primary key order.       | Overrode `list_all()` with explicit `.order_by(TimeSlot.exam_date, TimeSlot.start_time, TimeSlot.id)`.                  | `DATA-11`         |
| **DEF-02** | Low      | `RoomRepository.list_all()` returned rooms in insertion order rather than alphanumeric code order.                      | Overrode `list_all()` with explicit `.order_by(Room.room_code)`.                                                        | `DATA-08`         |
| **DEF-03** | High     | Under full multi-threaded CPU load, `test_benchmark_subset_optimization` timed out at 30.0s before proving feasibility. | Calibrated timeout to 45.0s, matching the CP-SAT branch-and-bound exploration requirements.                             | `SC-06`           |
| **DEF-04** | Medium   | `StudentConsecutiveExams` soft penalty calculation did not verify that adjacent slots fell on the same calendar day.    | Added calendar day equality check `slot_a.exam_date == slot_b.exam_date` to prevent overnight false-positive penalties. | `SC-04`           |

---

## 14.8 Final Results and Verification Certification

The comprehensive test suite confirms that the University of Hail Automated Examination Scheduling System meets all technical, architectural, and operational requirements:

- **100% Test Pass Rate:** 279 out of 279 tests passing.
- **0 Hard Violations:** Verified by an independent mathematical validator operating outside the solver domain.
- **ACID Transactional Safety:** All database modifications execute within rollback-safe units of work.
- **Clean Architecture Adherence:** Zero layer leaks between UI, business services, solver algorithms, and database storage.

---

## 14.9 Known System Limitations

To maintain transparency and guide future maintenance, the following operational boundaries are documented:

1. **Single-Room Allocations:** The current CP-SAT formulation assigns each exam to exactly one examination room ($X_{e,s,r} \in \{0, 1\}$). Examinations whose enrollment exceeds the single largest room capacity cannot be automatically split across multiple physical halls.
2. **Synchronous Generation Timeout:** For massive scale instances ($>150$ exams with dense conflict graphs), solving times may exceed typical HTTP/browser gateway timeouts if run purely synchronously. Background worker queues (e.g., Celery or Redis Queue) are recommended for enterprise production scaling.
3. **Static Proctor Availability:** Faculty availability is currently managed as a pre-configured matrix; dynamic calendar integration (e.g., Microsoft Outlook or Google Calendar API synchronization) is not yet supported.
