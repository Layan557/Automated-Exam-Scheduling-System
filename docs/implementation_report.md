# Comprehensive System Implementation Report

**Academic Program:** College of Computer Science & Engineering, University of Hail  
**Project Title:** Automated Examination Scheduling System  
**Document Code:** `UOH-CSE-FMS-013`  
**Version:** 1.0 (Final Handover Baseline)  
**Date:** October 2026  

---

## 13.1 Introduction

Examination timetabling in higher education institutions is an NP-complete combinatorial optimization problem. At the University of Hail, the manual scheduling of examinations across diverse colleges, multi-department course cohorts, constrained auditorium seating, and faculty invigilator assignments requires weeks of committee effort and remains prone to student exam clashes, venue over-allocations, and unbalanced faculty workloads.

This project delivers a production-grade, mathematically verified Automated Examination Scheduling System. It combines mathematical modeling using Google OR-Tools CP-SAT (Constraint Programming - Satisfiability) with an asynchronous 4-tier web architecture built on Python, SQLAlchemy 2.0, MySQL 8.0, and Streamlit. The system guarantees zero hard-constraint violations while minimizing an aggregate multi-criteria soft penalty objective.

---

## 13.2 Dataset Selection and Preparation

### 13.2.1 Scientific Benchmark: ITC 2007 (Track 1)
To ensure academic rigor, reproducibility, and comparability against published operations research benchmarks, the system adopts the **International Timetabling Competition 2007 (ITC 2007) - Track 1: Examination Timetabling** standard. The benchmark defines:
- **Exams:** Examination IDs, durations, student cohort enrollments.
- **Periods (Time Slots):** Examination dates, session times, operational durations, institutional period penalties.
- **Rooms (Venues):** Examination halls, seating capacities, room penalties.
- **Student Enrollments:** Bipartite mappings between students and registered courses.
- **Institutional Rules:** Period exclusion constraints, exam coincidence requirements, chronological precedence (`AFTER`), and dedicated venue occupancy (`ROOM_EXCLUSIVE`).

### 13.2.2 Synthetic & Supplemental Data Boundaries
The ITC 2007 dataset does not define academic progression cohorts (levels/semesters) or faculty invigilators. To reflect operational reality at the University of Hail, supplemental synthetic datasets were deterministically generated using fixed pseudorandom seeds (`seed=42`):
- **Academic Levels:** 4 progression levels corresponding to undergraduate collegiate years.
- **Faculty Proctors:** Faculty invigilators with maximum exam duty limits (`max_exams`).
- **Proctor Availability:** Slot-by-slot availability matrices supporting Hard Constraint $HC_6$.

Data integrity protocol strictly isolates raw benchmark files in `data/raw/` from normalized, reproducible CSV outputs in `data/processed/` and `data/supplemental/`.

---

## 13.3 Tools and Technologies

| Layer / Subsystem | Technology | Version | Role in Architecture |
|---|---|---|---|
| **Programming Language** | Python | 3.13.12 | Core application runtime and data pipelines |
| **Optimization Solver** | Google OR-Tools CP-SAT | 9.15.6755 | Constraint programming solver engine |
| **Relational Database** | MySQL / SQLite | 8.0 / 3.45 | Persistent storage across 12 normalized tables |
| **Object-Relational Mapping** | SQLAlchemy | 2.0.54 | Unit of Work, repository patterns, eager joins |
| **User Interface Framework** | Streamlit | 1.64.0 | Multi-page administrative web application |
| **Data Manipulation** | Pandas | 3.0.6 | Tabular manipulation and CSV serialization |
| **Password Cryptography** | Bcrypt | 5.0.0 | Salted password hashing (Blowfish cipher) |
| **Testing Harness** | Pytest | 9.1.1 | 279 automated unit, integration, and constraint tests |

---

## 13.4 System Architecture

The software follows a strict **4-tier layered architecture** with unidirectional dependency flow, preventing layer violations:

```
┌─────────────────────────────────────────────────────────────┐
│                 Presentation Layer (Streamlit)              │
│  - Dashboard & Executive Metrics    - Schedule Generation   │
│  - Course & Venue Management        - Timetable Inspector   │
│  - Proctor Roster & Availability    - Run History & Export  │
└──────────────────────────────┬──────────────────────────────┘
                               │ (DTOs & Service Method Calls)
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                       Service Layer                         │
│  - AuthService                      - CourseService         │
│  - RoomService                      - TimeSlotService       │
│  - ProctorService                   - AcademicLevelService  │
│  - DataReadinessService             - ScheduleGenService    │
│  - ScheduleRetrievalService         - ScheduleExportService │
└──────────────┬───────────────────────────────┬──────────────┘
               │                               │
               ▼                               ▼
┌──────────────────────────────┐ ┌─────────────────────────────┐
│     Optimization Engine      │ │      Repository Layer       │
│  - CP-SAT Model Builder      │ │  - UserRepository          │
│  - Decision Variable Mapping │ │  - ExamRepository          │
│  - Domain Pruning Engine     │ │  - RoomRepository          │
│  - Modular Hard Constraints  │ │  - TimeSlotRepository      │
│  - Soft Objective Aggregator │ │  - ProctorRepository       │
│  - Independent Validator     │ │  - ScheduleRepository      │
└──────────────────────────────┘ └──────────────┬──────────────┘
                                                │ (SQLAlchemy ORM)
                                                ▼
                                 ┌─────────────────────────────┐
                                 │     Database Storage        │
                                 │  - MySQL 8.0 (Production)   │
                                 │  - SQLite (Local Dev DB)    │
                                 └─────────────────────────────┘
```

---

## 13.5 Database Implementation

The persistent schema comprises **12 normalized relational tables**:
1. `users`: Administrative user authentication, salted passwords, and roles (`ADMIN`, `ASSISTANT`).
2. `academic_levels`: Undergraduate progression cohorts (Years 1 to 4).
3. `exams`: Course examinations, titles, durations, student counts, and cohort foreign keys.
4. `students`: Enrolled university students.
5. `enrollments`: Bridge table linking students to registered examinations.
6. `rooms`: Examination halls, buildings, seating capacities, and room penalties.
7. `time_slots`: Examination dates, start times, durations, and period penalty weights.
8. `proctors`: Faculty invigilator records and maximum duty limits (`max_exams`).
9. `proctor_availabilities`: Slot-specific proctor availability flags ($Proctor \times TimeSlot$).
10. `benchmark_constraints`: ITC 2007 institutional rules (`COINCIDENCE`, `EXCLUSION`, `AFTER`, `ROOM_EXCLUSIVE`).
11. `exam_schedules`: Master timetable generation sessions, solver statuses, wall times, and objective scores.
12. `schedule_assignments`: Granular bindings of an exam to a room, period, and invigilator.

---

## 13.6 Constraint-Based Scheduling Algorithm

### 13.6.1 Decision Variables & Candidate Domain Pruning
Let $E$ be the set of examinations, $R$ the set of rooms, $T$ the set of time slots, and $P$ the set of proctors.

A naive binary decision variable formulation $X_{e,r,t,p} \in \{0, 1\}$ would yield $|E| \cdot |R| \cdot |T| \cdot |P|$ variables (exceeding 30 million variables for full benchmarks).

To optimize solver efficiency, the system adopts a **decoupled hybrid variable formulation**:
1. **Assignment Variables:** $X_{e,r,t} \in \{0, 1\}$ indicates whether exam $e$ is placed in room $r$ during slot $t$.
2. **Proctor Variables:** $Y_{e,p} \in \{0, 1\}$ indicates whether proctor $p$ invigilates exam $e$.

**Domain Pruning:** Before instantiating variables, candidate domains are filtered:
$$\text{Domain}(e) = \{(r, t) \in R \times T \mid Capacity(r) \ge Students(e) \land Duration(t) \ge Duration(e)\}$$
This prunes over 80% of infeasible variable combinations before search graph construction.

### 13.6.2 Hard Constraints (HC) — Zero Violations Permitted
- **HC0 (Exact Assignment):** Every exam is scheduled exactly once:
  $$\sum_{(r, t) \in \text{Domain}(e)} X_{e,r,t} = 1 \quad \forall e \in E$$
- **HC1 (Room Collision):** A room can host at most one exam per period:
  $$\sum_{e \mid (r,t) \in \text{Domain}(e)} X_{e,r,t} \le 1 \quad \forall r \in R, t \in T$$
- **HC2 (Proctor Collision):** A proctor can invigilate at most one exam per period:
  $$\sum_{e} X_{e,t} \cdot Y_{e,p} \le 1 \quad \forall p \in P, t \in T$$
- **HC3 (Academic Level Isolation):** Courses belonging to the same cohort cannot overlap:
  $$\sum_{e \in Level(L)} \sum_{r} X_{e,r,t} \le 1 \quad \forall L, t \in T$$
- **HC4 & HC5 (Capacity & Duration):** Guaranteed through candidate domain pruning.
- **HC6 (Proctor Availability):** Proctors can only be scheduled into available periods:
  $$Y_{e,p} \le Available(p, t) \quad \text{for any slot } t \text{ where } e \text{ is assigned}$$
- **HC9 (Student Clash-Free Timetabling):** Students cannot have overlapping exams:
  $$\sum_{r} X_{e_1,r,t} + \sum_{r} X_{e_2,r,t} \le 1 \quad \forall t \in T, \forall (e_1, e_2) \in ConflictMatrix$$

### 13.6.3 Soft Constraints (SC) — Penalty Minimization
- **SC1 (Exam Spread):** Minimizes daily exam count deviations from the mean.
- **SC2 (Seating Efficiency):** Minimizes unused auditorium seat slack: $\sum_e (Capacity(r_e) - Students(e))$.
- **SC3 (Proctor Workload Balance):** Minimizes duty variance among active faculty.
- **SC4 (Consecutive Exams):** Penalizes students having two exams in adjacent slots on the same day.
- **SC5 (Period Penalties):** Incorporates institutional period inconvenience weights.
- **SC6 (Room Penalties):** Incorporates secondary venue usage penalties.

### 13.6.4 Objective Function
$$\text{Minimize} \quad Z = \sum_{k=1}^{6} w_k \cdot \text{Penalty}(SC_k)$$
where $w_k \ge 0$ are user-configurable institutional weights.

---

## 13.7 User Interface Implementation

Built on Streamlit, the administrative dashboard comprises 6 specialized interfaces:
1. **Login & Session Management:** Authenticates users, maintains role context in session state, and prevents unauthorized page access.
2. **Executive Overview Dashboard:** Presents live entity counts, recent timetable runs, and database health metrics.
3. **Data Management Screens:** CRUD views for Courses, Venues, TimeSlots, and Proctors, complete with referential integrity safeguards.
4. **Schedule Generation Console:** Pre-solve diagnostics panel, CP-SAT hyperparameter tuning, soft weight sliders, and real-time generation feedback.
5. **Multi-Dimensional Timetable Inspector:** Filterable schedule views grouped by Date, Academic Cohort, Room Venue, and Faculty Proctor, with one-click CSV export.
6. **Schedule Run History:** Chronological audit trail of historical runs, objective scores, and non-destructive regeneration.

---

## 13.8 System Integration

All subsystems communicate through explicit data contracts:
- Raw and supplemental CSVs are ingested via `scripts/import_dataset.py`.
- `SchedulingDataService` queries the database through SQLAlchemy repositories and compiles a decoupled `SchedulingProblemData` DTO.
- `PreSolveDiagnostics` audits the instance before CP-SAT invocation.
- `SchedulingSolver` executes Google OR-Tools CP-SAT and emits a `SchedulingResult`.
- `HardConstraintValidator` audits the output independently of solver variables.
- `ScheduleRepository` saves the schedule atomically, executing `session.rollback()` on any failure.

---

## 13.9 Error Handling and Coding Conventions

- **Centralized Exception Hierarchy:** Base `AppError` and `ServiceError` with subclasses `ValidationError`, `DatabaseError`, `AuthenticationError`, `EntityNotFoundError`, `EntityConflictError`, and `DependencyConflictError`.
- **User vs Technical Separation:** Exceptions supply clean messages for UI alerts and diagnostic metadata for internal logs.
- **Credential Privacy:** Password hashes are salted with Bcrypt; plaintext passwords are never logged or persisted.
- **Windows Terminal Resilience:** Stdout is configured to UTF-8 with character replacement to prevent `cp1256` console crashes.

---

## 13.10 Important Code Examples

### Post-Solution Independent Hard Constraint Validation:
```python
class HardConstraintValidator:
    def validate(self, problem_data: SchedulingProblemData, assignments: List[ExamAssignment]) -> HardConstraintValidationResult:
        violations: List[HardConstraintViolation] = []
        # HC1: Room Collision Check
        slot_room_exams = defaultdict(list)
        for a in assignments:
            slot_room_exams[(a.time_slot_id, a.room_id)].append(a.exam_id)
        for (slot, room), exams in slot_room_exams.items():
            if len(exams) > 1:
                violations.append(HardConstraintViolation("HC1_ROOM_COLLISION", sorted(exams), room=room, time_slot=slot))
        return HardConstraintValidationResult(is_valid=(len(violations) == 0), violations=violations)
```

### Eager Join Optimized Timetable Retrieval (N+1 Elimination):
```python
def get_schedule_with_assignments(self, schedule_id: int) -> Optional[ExamSchedule]:
    stmt = (
        select(ExamSchedule)
        .options(
            joinedload(ExamSchedule.assignments).joinedload(ScheduleAssignment.exam).joinedload(Exam.academic_level),
            joinedload(ExamSchedule.assignments).joinedload(ScheduleAssignment.room),
            joinedload(ExamSchedule.assignments).joinedload(ScheduleAssignment.time_slot),
            joinedload(ExamSchedule.assignments).joinedload(ScheduleAssignment.proctor),
        )
        .where(ExamSchedule.id == schedule_id)
    )
    return self.session.scalars(stmt).unique().first()
```

