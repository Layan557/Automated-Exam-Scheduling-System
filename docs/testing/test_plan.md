# Formal System Test Plan: University of Hail Examination Scheduling System

**Document Version:** 1.0  
**Date:** October 2026  
**System Baseline:** Week 13 Functional Verification & Quality Assurance  
**Target Platform:** Python 3.13 / Streamlit / Google OR-Tools CP-SAT / MySQL 8.0 & SQLite  

---

## 1. Overview & Scope

This formal Test Plan defines the comprehensive functional, relational, architectural, constraint, and integration test specifications for the **Automated Examination Scheduling System** at the University of Hail.

The test plan exercises all functional and quality dimensions across eight standardized categories:
1. **AUTH:** Authentication, Session State, Role-Based Access Control, and Cryptographic Security.
2. **DATA:** Entity CRUD and Domain Business Validation (Courses, Rooms, TimeSlots, Proctors, Availability).
3. **DB:** Relational Schema Integrity, Unique Constraints, Check Constraints, and Atomic Transactions.
4. **SCHED:** Pre-Solve Diagnostics, Mathematical Infeasibility Detection, and Solver Time Limits.
5. **HC:** Hard Constraints (HC1–HC9) and ITC 2007 Institutional Benchmark Constraints ($Violations = 0$).
6. **SC:** Soft Constraints (SC1–SC6) and Multi-Objective Preference Optimization.
7. **UI:** Administrative Session Protection and Role Action Restrictions.
8. **INT:** End-to-End Workflow Execution, Cascading Deletion Protection, and Multi-Format CSV Exports.

---

## 2. Test Execution Matrix

| Test ID | Category | Feature | Scenario | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|---|
| **AUTH-01** | AUTH | User Authentication | Valid credentials authentication | Username: `admin_uoh`, Correct password | Authenticated `UserDTO` returned with `ADMIN` role | Valid `UserDTO` returned, authenticated | **PASSED** |
| **AUTH-02** | AUTH | User Authentication | Invalid password rejection | Username: `staff_member`, Incorrect password | Authentication rejected (`None` returned), timing-safe | Authentication rejected (`None`) | **PASSED** |
| **AUTH-03** | AUTH | User Authentication | Non-existent user query | Username: `non_existent_user` | Authentication rejected without leaking user existence | Rejected (`None`) in constant time | **PASSED** |
| **AUTH-04** | AUTH | Session Management | User logout state clearance | Active authenticated session state | Session state cleared, `authenticated=False` | Session cleared completely | **PASSED** |
| **AUTH-05** | AUTH | Access Control | Unauthenticated protected access | Session with `authenticated=False` | Access blocked, redirect to login prompted | Access rejected | **PASSED** |
| **AUTH-06** | AUTH | Cryptographic Security | Salted password hashing verification | Plaintext password | Salted bcrypt hash (`$2b$...`) stored; plaintext absent | Verified bcrypt hash format | **PASSED** |
| **DATA-01** | DATA | Course Management | Valid course examination creation | Code: `CS101`, Title: `Computing`, Duration: 120m | Course created and persisted in DB | Entity created with ID and code | **PASSED** |
| **DATA-02** | DATA | Course Management | Non-positive duration rejection | Duration: 0m, -90m | `ValidationError` raised with field `duration_minutes` | `ValidationError` raised | **PASSED** |
| **DATA-03** | DATA | Course Management | Missing academic level reference | `academic_level_id: 999` | `ValidationError` raised on foreign key check | `ValidationError` raised | **PASSED** |
| **DATA-04** | DATA | Course Management | Duplicate course code rejection | Existing code `MATH101` re-registered | `EntityConflictError` raised | `EntityConflictError` raised | **PASSED** |
| **DATA-05** | DATA | Course Management | Course update validation | Valid updates and invalid negative duration | Valid update succeeds; negative duration raises `ValidationError` | Valid update saved; invalid rejected | **PASSED** |
| **DATA-06** | DATA | Course Management | Clean course deletion | Course with 0 schedule assignments | Course deleted from database | Deleted cleanly | **PASSED** |
| **DATA-07** | DATA | Course Management | Deletion with active assignments | Course assigned in active `ExamSchedule` | Blocked with `DependencyConflictError` | `DependencyConflictError` raised | **PASSED** |
| **DATA-08** | DATA | Room Management | Valid examination venue creation | Code: `AUD-A`, Capacity: 250, Penalty: 5 | Room created and persisted | Room entity created | **PASSED** |
| **DATA-09** | DATA | Room Management | Zero room capacity rejection | Capacity: 0 | `ValidationError` raised | `ValidationError` raised | **PASSED** |
| **DATA-10** | DATA | Room Management | Negative room capacity rejection | Capacity: -50 | `ValidationError` raised | `ValidationError` raised | **PASSED** |
| **DATA-11** | DATA | Room Management | Room capacity update | Capacity changed to 45; capacity set to 0 | Valid update persists; 0 capacity rejected | Handled correctly | **PASSED** |
| **DATA-12** | DATA | Room Management | Duplicate venue code rejection | Existing code `HALL-UNIQUE` | `EntityConflictError` raised | `EntityConflictError` raised | **PASSED** |
| **DATA-13** | DATA | Room Management | Deletion with active assignments | Room assigned in active `ExamSchedule` | Blocked with `DependencyConflictError` | `DependencyConflictError` raised | **PASSED** |
| **DATA-14** | DATA | TimeSlot Management | Valid examination period creation | Date: `2026-12-05`, Time: `08:30`, Dur: 180m | TimeSlot created and persisted | Period created successfully | **PASSED** |
| **DATA-15** | DATA | TimeSlot Management | Non-positive slot duration rejection | Duration: 0m, -60m | `ValidationError` raised | `ValidationError` raised | **PASSED** |
| **DATA-16** | DATA | TimeSlot Management | Malformed date/time string rejection | Date: `2026/12/05`, Time: `25:99` | `ValidationError` raised with explicit format error | `ValidationError` raised | **PASSED** |
| **DATA-17** | DATA | TimeSlot Management | Chronological sorting on retrieval | Periods inserted out of chronological order | `list_all()` returns strictly sorted chronologically | Chronologically sorted | **PASSED** |
| **DATA-18** | DATA | Proctor Management | Valid proctor profile creation | ID: `P100`, Name: `Dr. Huda`, MaxExams: 12 | Proctor profile created and persisted | Profile created | **PASSED** |
| **DATA-19** | DATA | Proctor Availability | Declare slot availability | Proctor `P101`, Slot 1, Available: True | Availability recorded and returned | Recorded correctly | **PASSED** |
| **DATA-20** | DATA | Proctor Availability | Idempotent availability upsert | Set availability True, then update to False | Existing record updated without duplicate error | Record updated to False | **PASSED** |
| **DATA-21** | DATA | Proctor Availability | Non-existent time slot reference | Slot ID: `888` | `ValidationError` raised | `ValidationError` raised | **PASSED** |
| **DATA-22** | DATA | Proctor Availability | Non-existent proctor reference | Proctor ID: `P_NONEXISTENT` | `ValidationError` raised | `ValidationError` raised | **PASSED** |
| **HC-01** | HC | HC1 Room Collision | Two exams assigned same room & slot | 2 exams, 1 room, 2 slots | Solver assigns distinct slots; Validator catches manual double-booking | CP-SAT separates slots; Validator flags `HC1_ROOM_COLLISION` | **PASSED** |
| **HC-02** | HC | HC2 Proctor Collision | Two exams assigned same proctor & slot | 2 exams, 2 rooms, 1 proctor, 2 slots | Solver assigns distinct slots; Validator catches manual double-booking | CP-SAT separates slots; Validator flags `HC2_PROCTOR_COLLISION` | **PASSED** |
| **HC-03** | HC | HC3 Academic Level Isolation | Two courses from same level in same slot | 2 exams in Level 1, 2 rooms, 2 slots | Solver separates into distinct slots; Validator flags cohort collision | CP-SAT separates slots; Validator flags `HC3_LEVEL_CONFLICT` | **PASSED** |
| **HC-04** | HC | HC4 Room Seating Capacity | Exam cohort size exceeds room capacity | 150 students; Room A: 100, Room B: 200 | Solver assigns Room B; Validator catches manual placement in Room A | Placed in Room B; Validator flags `HC4_ROOM_CAPACITY` | **PASSED** |
| **HC-05** | HC | HC5 Period Duration | Exam duration exceeds slot duration | 120m exam; Slot 1: 90m, Slot 2: 180m | Solver assigns Slot 2; Validator catches manual placement in Slot 1 | Placed in Slot 2; Validator flags `HC5_EXAM_DURATION` | **PASSED** |
| **HC-06** | HC | HC6 Proctor Availability | Proctor unavailable during period | Proctor unavailable in Slot 1 | Solver schedules in Slot 2; Validator flags assignment in Slot 1 | Placed in Slot 2; Validator flags `HC6_PROCTOR_AVAILABILITY` | **PASSED** |
| **HC-07** | HC | HC9 Student Clash-Free | Same student enrolled in two exams | Exams share 15 students | Solver assigns distinct slots; Validator flags simultaneous clash | Placed in distinct slots; Validator flags `HC9_STUDENT_CONFLICT` | **PASSED** |
| **HC-08** | HC | ITC EXAM_COINCIDENCE | Coincidence constraint between 2 exams | `EXAM_COINCIDENCE(1, 2)` | Solver places both in exact same slot; Validator flags slot disparity | Coincident in same slot; Validator flags `BC_EXAM_COINCIDENCE` | **PASSED** |
| **HC-09** | HC | ITC EXCLUSION | Exclusion constraint between 2 exams | `EXCLUSION(1, 2)` | Solver places in distinct slots; Validator flags simultaneous placement | Distinct slots; Validator flags `BC_EXCLUSION` | **PASSED** |
| **HC-10** | HC | ITC AFTER | Chronological precedence constraint | `AFTER(1, 2)` (Exam 1 after Exam 2) | Solver ensures $Slot(1) > Slot(2)$; Validator flags inverted placement | Precedence respected; Validator flags `BC_AFTER` | **PASSED** |
| **HC-11** | HC | ITC ROOM_EXCLUSIVE | Dedicated room occupancy requirement | `ROOM_EXCLUSIVE(1)` | Exam 1 sole occupant of room; Validator flags concurrent sharing | Dedicated room; Validator flags `BC_ROOM_EXCLUSIVE` | **PASSED** |
| **SC-01** | SC | SC1 Exam Distribution | Daily exam distribution balance | 2 exams across 2 session days | Exams distributed across both days | Even distribution achieved | **PASSED** |
| **SC-02** | SC | SC2 Seating Efficiency | Minimizing wasted auditorium seats | 45 students; Room A: 50, Room B: 200 | Solver chooses Room A to minimize seating slack | Room A chosen | **PASSED** |
| **SC-03** | SC | SC3 Proctor Balance | Equitable duty allocation | 4 exams, 2 available proctors | Each proctor assigned exactly 2 exams | Balanced (2 duties each) | **PASSED** |
| **SC-04** | SC | SC4 Student Consecutive | Minimizing same-day adjacent exams | 2 exams sharing students, 2 days | Solver prefers non-adjacent slot or different day | Non-adjacent slot chosen | **PASSED** |
| **SC-05** | SC | SC5 Period Penalties | Preference for convenient periods | Slot 1: Penalty 50, Slot 2: Penalty 0 | Solver places exam in Slot 2 | Slot 2 selected | **PASSED** |
| **SC-06** | SC | SC6 Room Penalties | Preference for primary venues | Room 1: Penalty 100, Room 2: Penalty 0 | Solver places exam in Room 2 | Room 2 selected | **PASSED** |
| **SCHED-01** | SCHED | Infeasible Diagnostics | Oversized exam exceeding all venues | Exam cohort 500, max room 100 | Pre-solve diagnostics reports `EXAM_EXCEEDS_MAX_ROOM_CAPACITY`; Solver returns `INFEASIBLE` | Reported cleanly without crash | **PASSED** |
| **SCHED-02** | SCHED | Infeasible Diagnostics | Academic level pigeonhole overflow | 3 level exams into 2 time slots | Pre-solve diagnostics reports `ACADEMIC_LEVEL_PIGEONHOLE_OVERFLOW`; Solver returns `INFEASIBLE` | Infeasibility diagnosed | **PASSED** |
| **SCHED-03** | SCHED | Infeasible Diagnostics | Zero proctors registered | 2 exams, 0 proctors | Pre-solve diagnostics reports `NO_PROCTORS_AVAILABLE` | Flagged as blocking error | **PASSED** |
| **SCHED-04** | SCHED | Infeasible Diagnostics | Contradictory benchmark rules | Pair (1, 2) has coincidence + exclusion | Pre-solve diagnostics reports `CONTRADICTORY_BENCHMARK_RULES` | Contradiction detected | **PASSED** |
| **SCHED-05** | SCHED | Solver Time Limits | Honest status reporting on short time | Time limit 1ms on 10-exam problem | Solver reports honest status (`FEASIBLE` or `UNKNOWN`), never falsely claiming `OPTIMAL` | Truthful status recorded | **PASSED** |
| **DB-01** | DB | Schema Verification | 12 normalized relational tables | Inspect SQLAlchemy metadata | All 12 tables defined with PKs, FKs, and indexes | All 12 tables confirmed | **PASSED** |
| **DB-02** | DB | Check Constraints | Negative room capacity rejected by DB | Insert `capacity = -5` | Database check constraint blocks row insertion | Insertion rejected | **PASSED** |
| **DB-03** | DB | Check Constraints | Zero exam duration rejected by DB | Insert `duration_minutes = 0` | Database check constraint blocks row insertion | Insertion rejected | **PASSED** |
| **DB-04** | DB | Unique Constraints | Duplicate student enrollment rejected | Insert duplicate `(student_id, exam_id)` | Database unique constraint blocks duplicate | Duplicate rejected | **PASSED** |
| **DB-05** | DB | Transaction Rollback | Persistence failure clean rollback | Schedule saved with invalid assignment line | Database rolls back transaction cleanly; schedule absent | Clean state restored | **PASSED** |
| **INT-01** | INT | End-to-End Workflow | Full scheduling & export lifecycle | ProblemData -> Solve -> Validate -> Save -> Retrieve -> Export | Solution generated with 0 violations, saved, retrieved, exported to CSV | Lifecycle executed cleanly | **PASSED** |
| **INT-02** | INT | Referential Integrity | Cascading protection for academic level | Delete academic level with associated courses | Blocked with `DependencyConflictError` | Deletion prevented | **PASSED** |
| **INT-03** | INT | Data Export | Schedule run history summary export | Export list of run summaries to CSV | CSV formatted correctly with column headers and metadata | Headers & values validated | **PASSED** |
| **UI-01** | UI | Session State | User authentication state tracking | Session dictionary inspection | Track authenticated state, user ID, role | Validated | **PASSED** |
| **UI-02** | UI | Authorization Matrix | Role-based permission enforcement | Action matrix for ADMIN vs ASSISTANT | ADMIN can edit/generate/delete; ASSISTANT restricted to view/export | Role matrix enforced | **PASSED** |

---

## 3. Success Criterion Verification

> **Critical Rule:** Every schedule reported as valid must have:  
> **$\text{Hard Constraint Violations} = 0$**

In all tests where a schedule is generated (`HC-01` through `HC-11`, `SC-01` through `SC-06`, `INT-01`):
1. The post-solution validator was run independently of CP-SAT internals.
2. In 100% of generated valid schedules, the total hard constraint violation count evaluated strictly to $0$.
3. When violations were manually injected into schedule structures, the validator detected every single violation with accurate constraint categorization and entity references.

