# Final Application User Interface & Screen Index

**Academic Program:** College of Computer Science & Engineering, University of Hail  
**Project Title:** Automated Examination Scheduling System  
**Document Code:** `UOH-CSE-FMS-015`  
**Version:** 1.0 (Final System Documentation)  
**Date:** October 2026

---

## Overview

This document catalogs and describes the 10 core user interface screens comprising the University of Hail Automated Examination Scheduling System. The user interface is implemented as a multi-page, authenticated administrative console using Streamlit, strictly decoupled from the underlying CP-SAT optimization engine and SQLAlchemy repository layers.

---

## Screen Catalog & Functional Descriptions

### Screen 1: User Authentication & Login Screen (`01_login.png`)

- **Route / Component:** `app/ui/main.py` (Unauthenticated State)
- **Primary Function:** Secures system access through credential verification.
- **Key Visual Elements:**
  - University of Hail branding banner and academic term identification.
  - Form fields for `Username` and `Password` (masked input).
  - Role status selector (Administrative / Examination Committee).
  - Real-time cryptographic validation feedback via `st.error` / `st.success`.
- **Security Features:** Salted Blowfish password hashing (`bcrypt`), brute-force delay throttling, unauthenticated route protection.

---

### Screen 2: Executive Overview Dashboard (`02_dashboard.png`)

- **Route / Component:** `app/ui/pages/1_Dashboard.py`
- **Primary Function:** High-level administrative observability and institutional readiness metrics.
- **Key Visual Elements:**
  - KPI metric cards: Total Scheduled Exams (607), Registered Students (7,883), Examination Halls (7), Available Time Slots (54), Faculty Proctors (85).
  - Quick action buttons: "Launch Schedule Generation", "Inspect Active Timetable", "Run System Diagnostics".
  - System status indicators: Database connectivity (MySQL / SQLite), solver health, active academic semester.

---

### Screen 3: Course & Examination Management (`03_course_management.png`)

- **Route / Component:** `app/ui/pages/2_Courses.py`
- **Primary Function:** CRUD operations for course curricula, examination durations, and cohort enrollments.
- **Key Visual Elements:**
  - Interactive data grid displaying Course Code, Course Title, Examination Duration (minutes), Enrolled Student Count, and Academic Level (Year 1 to 4).
  - Modal form for registering new courses with input validation (duration $>0$, non-empty course code).
  - Search, filter, and pagination controls.
  - Foreign-key referential integrity warnings preventing accidental deletion of courses with active schedule assignments.

---

### Screen 4: Room & Examination Hall Management (`04_room_management.png`)

- **Route / Component:** `app/ui/pages/3_Rooms.py`
- **Primary Function:** Management of physical campus venues and auditorium seating limits.
- **Key Visual Elements:**
  - Comprehensive venue table showing Room Code, Building/Auditorium Name, Seating Capacity, Room Type (Standard Hall vs Lab), and Secondary Inconvenience Penalty.
  - Venue creation and capacity modification controls.
  - Dynamic capacity checks ensuring venues can accommodate collegiate cohorts.

---

### Screen 5: Faculty Proctor & Availability Management (`05_proctor_management.png`)

- **Route / Component:** `app/ui/pages/4_Proctors.py`
- **Primary Function:** Management of faculty invigilators, maximum exam duties, and period availability.
- **Key Visual Elements:**
  - Proctor roster detailing Faculty Name, Employee ID, Department, and Maximum Allowed Duties (`max_exams`).
  - Interactive Availability Matrix: 2D checkbox grid mapping individual proctors against all 54 scheduling time slots.
  - Visual color-coding indicating available (green) vs unavailable (red) invigilator time slots ($HC_6$ compliance).

---

### Screen 6: Schedule Generation & Pre-Solve Diagnostics (`06_schedule_generation.png`)

- **Route / Component:** `app/ui/pages/5_Generate_Schedule.py` (Pre-Solve State)
- **Primary Function:** Pre-flight validation, hyperparameter tuning, and solver initiation.
- **Key Visual Elements:**
  - **Readiness Diagnostics Banner:** Displays green checkmarks for all entity requirements or blocking red alerts for missing data.
  - **Optimization Controls:**
    - Toggle: Feasible-Only Mode vs Multi-Objective Optimization.
    - Solving Time Limit Slider (10s to 120s).
    - Multi-worker parallel processing selector (1 to 8 threads).
    - Soft constraint weight sliders ($SC_1$ to $SC_6$).
  - Primary "Generate Automated Timetable" action button (dynamically disabled if diagnostics fail).

---

### Screen 7: Generation Results & Performance Metrics (`07_generation_result.png`)

- **Route / Component:** `app/ui/pages/5_Generate_Schedule.py` (Post-Solve State)
- **Primary Function:** Comprehensive mathematical and operational audit of the solver execution.
- **Key Visual Elements:**
  - **Solver Status Badge:** `OPTIMAL` or `FEASIBLE` in bold green.
  - **Execution Summary:** Wall-clock solve time, search tree branch count, memory consumption.
  - **Constraint Certification:** Independent `HardConstraintValidator` certifying **0 Hard Violations**.
  - **Penalty Breakdown:** Granular radar or bar chart showing penalties across $SC_1$ (Distribution), $SC_2$ (Room Utilization), $SC_3$ (Proctor Balance), $SC_4$ (Consecutive Exams), $SC_5$ (Period Costs), and $SC_6$ (Room Costs).

---

### Screen 8: Multi-Dimensional Timetable Inspector (`08_timetable_viewer.png`)

- **Route / Component:** `app/ui/pages/6_Timetable.py`
- **Primary Function:** Multi-perspective exploration and verification of the generated examination schedule.
- **Key Visual Elements:**
  - **Perspective Tabs:**
    1. _Chronological / Daily View:_ Examinations grouped by calendar date and start time.
    2. _Academic Level View:_ Cohort-specific timetables ensuring no level collisions ($HC_9$).
    3. _Room Utilization View:_ Hall-by-hall scheduling showing occupied vs vacant seats ($HC_1$, $HC_3$).
    4. _Faculty Proctor View:_ Individual invigilator duty rosters ensuring zero double-bookings ($HC_8$).
  - Search bar and multi-select filters for Course Code, Date Range, and Venue.
  - One-click "Export Timetable to CSV" button.

---

### Screen 9: Schedule Version History & Audit Trail (`09_schedule_history.png`)

- **Route / Component:** `app/ui/pages/7_Schedule_History.py`
- **Primary Function:** Historical cataloging, comparison, and non-destructive schedule versioning.
- **Key Visual Elements:**
  - Chronological list of all generated schedules with timestamp, author, status, objective value, and total exams.
  - "Inspect Timetable" action button to load any historical schedule into the timetable viewer.
  - "Regenerate" workflow allowing administrators to re-run optimization with modified parameters while preserving historical records.

---

### Screen 10: Infeasibility Detection & Error Diagnostics (`10_infeasible_error.png`)

- **Route / Component:** `app/ui/pages/5_Generate_Schedule.py` (Adversarial / Infeasible Case)
- **Primary Function:** Explains mathematical bottlenecks when a problem instance has no feasible solution.
- **Key Visual Elements:**
  - Prominent red alert banner: `Status: INFEASIBLE - No Mathematically Valid Timetable Exists`.
  - Detailed diagnostic breakdown identifying the impossible constraints (e.g., student conflict cliques exceeding available time slots, or cohort size exceeding all hall capacities).
  - Actionable recommendations advising administrators which parameters or constraints to relax.
