# University of Hail — Automated Examination Scheduling System
## Week 11 Engineering & UI Report: Exam Schedule Generation and Timetable User Interface

**Date:** June 2026 / Academic Year 2025–2026  
**Author:** Examination Committee Automation Team  
**Institution:** University of Hail, College of Computer Science & Software Engineering  
**Milestone:** Week 11 — Schedule Generation and Timetable User Interface  

---

### 1. Executive Summary
Week 11 successfully delivers the operational user interface connecting the Examination Committee to the mathematical optimization backend. Built entirely within Streamlit, this interface exposes the Google OR-Tools CP-SAT scheduling engine while strictly maintaining architectural decoupling: **zero solver or database logic resides inside UI views**.

Every interaction routes through verified service-layer boundaries:
- Schedule generation is orchestrated by `ScheduleGenerationService`.
- Timetable queries, hydrate presentation DTOs, and grouping are executed by `ScheduleRetrievalService`.
- Standardized CSV exports are produced by `ScheduleExportService`.
- Pre-solve diagnostics and feasibility validation are governed by `DataReadinessService` and `PreSolveDiagnostics`.

---

### 2. Architectural Overview & Decoupling Invariants
The Week 11 interface preserves clean separation between the presentation tier, service layer, mathematical solver, and persistence database:

```
[ Streamlit Web Interface ]
       │
       ├── app/ui/pages/schedule_generation.py
       ├── app/ui/pages/timetable.py
       └── app/ui/pages/schedule_history.py
       │
       ▼ (Pure DTOs & Service Calls Only)
[ Domain Application Service Tier ]
       ├── ScheduleGenerationService
       ├── ScheduleRetrievalService
       ├── ScheduleExportService
       └── DataReadinessService
       │
       ├──► [ Google OR-Tools CP-SAT Solver ] (app/scheduling/solver.py)
       ├──► [ Independent Validator ] (app/scheduling/validators.py)
       └──► [ Transactional Persistence ] (app/repositories/schedule_repo.py)
```

**Key Architectural Invariants:**
1. **No Solver Logic in UI:** The Streamlit views never import or instantiate CP-SAT model objects, decision variables, or constraint builders.
2. **Independent Validation Guard:** The interface displays "Hard Violations: 0" **only after** the independent post-solution validator (`HardConstraintValidator`) examines the extracted timetable and confirms zero infractions across HC1–HC9.
3. **Never Persist Corrupt Schedules:** Infeasible or invalid solver solutions are strictly rejected; no invalid schedule record is ever saved as a valid timetable.
4. **Historical Immutability:** Timetable regeneration creates a brand-new schedule run in the database with a unique Run ID. Previous historical schedules are permanently preserved and remain accessible in the Schedule History view.

---

### 3. Schedule Generation Screen (`schedule_generation.py`)
The Schedule Generation screen provides a guided 4-step administrative workflow:

#### Step 1: Pre-Scheduling Dataset Audit
- Real-time metric cards querying live database counts: Total Courses, Registered Students, Examination Rooms, Total Capacity, Time Slots, Proctors.
- Theoretical capacity bound calculation: $\text{Max Theoretical Capacity} = \text{Rooms} \times \text{Slots}$.
- Pre-solve diagnostic inspection: Detects dataset completeness and mathematically impossible configurations before invoking the solver.

#### Step 2: Solver Configuration & Scope Control
- **Scope Selection:**
  - *Pilot / Cohort Scope (Recommended):* Allows administrators to schedule a selected subset of examinations (e.g. 5–30 courses) to rapidly verify room-period allocations.
  - *Full Catalog Scope:* Schedules all courses registered in the database. If total courses exceed theoretical room-slot capacity under institutional room exclusivity (HC1), generation is blocked with explicit diagnostic warnings.
- **Optimization Mode:**
  - *🚀 Optimization Enabled:* Solves hard constraints and optimizes soft quality criteria (SC1–SC6).
  - *⚡ Rapid Feasible Search:* Finds the first clash-free, valid timetable without soft constraint penalty minimization.
- **Time Limit:** Configurable timeout slider (5 to 180 seconds, default 30s).
- **Run Metadata:** Academic year, term label, schedule name, and administrative notes.

#### Step 3: Optimization Preferences (Soft-Constraint Weights)
Administrators can fine-tune soft-constraint weights via an expandable preferences drawer:
- **SC1: Day Distribution Penalty** (Default: 1)
- **SC2: Room Utilization / Seat Conservation Penalty** (Default: 1)
- **SC3: Faculty Proctor Workload Balance Weight** (Default: 2)
- **SC4: Student Consecutive Exam Fatigue Penalty** (Default: 5)
- **SC5: Period Inconvenience Penalty** (Default: 1)
- **SC6: Secondary Room Usage Penalty** (Default: 1)

#### Step 4: Generation Status Feedback & Truthful Progress
On clicking *Generate Examination Schedule*, truthful progress stages are rendered using `st.status()`:
1. `Loading scheduling data and constructing problem instance...`
2. `Running pre-solve readiness validation and diagnostic audit...`
3. `Precomputing candidate assignments & building Google OR-Tools CP-SAT model...`
4. `Solving constraint model (Time limit: Xs, Mode: Optimized/Feasible)...`
5. `Executing independent post-solution hard constraint validator (HC1–HC9)...`
6. `Calculating soft-constraint penalty breakdown and quality metrics...`
7. `Persisting validated schedule to database...`

---

### 4. Solver Result Summary & Diagnostic Feedback
Upon completion, the interface renders a structured outcome card adhering strictly to project wording specifications:
- **Optimal Result:** `"Optimal solution found according to the configured objective."`
- **Feasible Result:** `"Feasible solution generated. (Feasible timetable verified; not proven mathematically optimal within the configured time limit)."`
- **Infeasible Result:** `"Solver reports the current problem as infeasible. No assignment combination satisfies all mandatory hard constraints."`
- **Timeout Result:** `"No conclusive solution was obtained within configured time limits. Consider increasing time limit or relaxing soft constraints."`
- **Invalid Input:** `"Input data rejected by pre-solve diagnostics. Correct the data issues below before attempting to solve."`

#### Metric Cards
- Solver Status (OPTIMAL / FEASIBLE / INFEASIBLE / TIMEOUT)
- Wall-Clock Execution Time (seconds)
- Examinations Scheduled
- Hard Constraint Violations (0 ✅ verified by independent validator)
- Objective Penalty Score (lower is better)
- Engine Mode (Optimized vs Feasible Only)

#### Penalty Breakdown Grid (Optimized Schedules)
- Total Penalty (Raw sum and weighted total)
- SC1 Day Distribution Penalty
- SC2 Room Utilization Penalty (wasted seats metric)
- SC3 Proctor Workload Balance Penalty (min/max duties range)
- SC4 Student Consecutive Exam Penalty (fatigue events count)
- SC5 Period Penalties (unfavored slot count)
- SC6 Room Penalties (secondary venue count)

---

### 5. Examination Timetable Inspector (`timetable.py`)
The Timetable Inspector provides comprehensive examination committee review views:

#### Schedule Selector & Summary
- Dropdown selector querying `ScheduleRetrievalService.list_recent_schedules()`.
- Displays academic year, term, solver status badge, and independent validation confirmation pill.

#### Multi-Dimensional Filtering
- **Date Filter:** All dates or specific examination calendar day.
- **Academic Level Filter:** All levels or specific student cohort (e.g. `LVL-1`).
- **Room Filter:** All venues or specific examination hall.
- **Proctor Filter:** All faculty members or specific invigilator.
- **Search Query:** Text search filtering by course code or title.
- Real-time match counter: *"Displaying X of Y total scheduled examinations"*.

#### Multi-Projection Timetable Views (Tabs)
1. **📋 Master Timetable:** Complete chronological view ordered by Date and Start Time. Columns: Course Code, Course Title, Level, Date, Start Time, Duration, Venue, Capacity, Students, Proctor.
2. **📆 By Date & Session:** Expanders per examination date showing morning and afternoon examination sessions.
3. **🎓 By Academic Level:** Cohort spacing view grouped by year level, allowing the committee to verify that students of the same cohort have no simultaneous exams (HC3).
4. **🏛️ By Examination Venue:** Hall allocation view grouped by venue code, showing venue utilization and room capacity compliance.
5. **👨‍🏫 By Faculty Proctor:** Duty roster grouped by faculty member, showing assigned dates, venues, and student counts.

---

### 6. Schedule History & Audit Trail (`schedule_history.py`)
- Lists all previous solver runs: Run ID, Schedule Name, Academic Year & Term, Solver Status, Validation Status, Scheduled Exams, Hard Violations, Objective Score, Solve Time, and Generation Timestamp.
- Single-click action: **"Open in Timetable Inspector"** instantly hydrates any historical valid schedule into the Timetable view.
- Export Run History: Download complete run history audit table as CSV.

---

### 7. CSV Exporting
Two standardized export modalities are provided:
1. **Full Timetable Export:** Serializes the complete active schedule into standard CSV (`exam_id`, `course_code`, `course_title`, `academic_level`, `exam_date`, `start_time`, `duration`, `room`, `room_capacity`, `student_count`, `proctor`).
2. **Filtered View Export:** Generates CSV reflecting only the active search, date, cohort, or venue filters.

---

### 8. Automated Test Suite
A dedicated automated test suite (`tests/test_week11_schedule_ui_and_integration.py`) comprising 15 integration and unit tests validates:
- Solver workflow in optimal and feasible modes.
- Soft-constraint weights configuration and penalty score extraction.
- Pre-solve diagnostic detection and blocking of mathematical capacity overflows.
- Presentation DTO assembly and multi-dimensional grouping (by Date, Level, Room, Proctor).
- Filtering logic across multiple dimensions.
- CSV export formatting and header reconciliation.
- Non-destructive regeneration and history preservation.
- Streamlit UI view imports and syntax validity.

