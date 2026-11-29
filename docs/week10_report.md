# Week 10 Progress Report — Authentication and Data Management User Interface

**Project:** Automated Examination Timetabling System Using Constraint-Based Optimization (OR-Tools CP-SAT)  
**Institution:** University of Hail — College of Computer Science and Software Engineering  
**Academic Year:** Senior Graduation Project (Week 10)  
**Document Status:** Complete & Verified

---

## 1. Week 10 Summary

Week 10 delivers the complete authentication layer and administrative data management user interface for the Automated Examination Scheduling Platform. Built using **Streamlit**, the presentation layer strictly preserves clean architecture: no business validation or raw SQL operations reside inside UI pages. All user interactions route directly through the underlying business service layer (`AuthService`, `CourseService`, `RoomService`, `TimeSlotService`, `ProctorService`, `DataReadinessService`, `ScheduleRetrievalService`).

### Core Deliverables

1. **Secure Authentication Backend (`AuthService`, `UserRepository`):**
   - Industry-standard salted `bcrypt` password hashing (with PBKDF2-HMAC-SHA256 fallback).
   - Zero storage or logging of plaintext passwords.
   - Timing-attack-resistant credential verification.
   - Active user status verification (`is_active`).
2. **Simplified Role Authorization Model (`UserRole`):**
   - **`ADMIN` (Head of Examination Committee / System Admin):** Full management access (view, create, update, delete across courses, rooms, slots, proctors, and availability; manage administrators).
   - **`ASSISTANT` (Examination Committee Assistant):** Operational access (view master entities, manage slot-specific proctor availability matrices; prohibited from deleting master entities).
3. **Session Management & Authentication Gate:**
   - Managed via Streamlit `st.session_state` (`authenticated`, `user_id`, `username`, `full_name`, `role`).
   - Unauthenticated users are strictly barred from system navigation and redirected to the login card.
   - Clean logout functionality resets authentication state and triggers immediate session refresh.
4. **Administrative Login Screen:**
   - Branded portal for the University of Hail College of Computer Science.
   - Secure password input masking.
   - Uniform, timing-safe error messaging ("Invalid username or password") to eliminate user enumeration vulnerabilities.
5. **Main Sidebar Navigation:**
   - Active user profile badge showing full name, username, and color-coded role badge.
   - Persistent real-time database connectivity status pill.
   - Unified navigation menu: Dashboard, Courses & Exams, Rooms & Venues, Time Slots, Proctors, Proctor Availability, Schedule Generator _(Week 11 Placeholder)_, Timetable _(Week 11 Placeholder)_, and Reports & Analytics _(Week 12 Placeholder)_.
6. **Executive Dashboard (`app/ui/pages/dashboard.py`):**
   - Live entity metrics querying real database counts (Courses, Students, Rooms, Slots, Proctors).
   - Real-time automated pre-scheduling readiness audit banner (`DataReadinessService`).
   - Latest generated timetable summary card showing solver status, solve time, assignment coverage, and penalty score.
7. **Comprehensive Data Management Screens:**
   - **Course Management:** Filter by academic level, search by code/title, tabular inspection, create form, update form, and delete with assignment protection.
   - **Room Management:** Capacity validation, usage penalty weights, venue creation, capacity editing, and deletion with assignment protection.
   - **Time-Slot Management:** Chronological period list, date filtering, create period, edit period, derived end-time calculation, and assignment protection.
   - **Proctor Management:** Searchable faculty directory, workload limits, active status, clear data provenance notice (supplemental data boundary).
   - **Proctor Availability Matrix:** Dual-mode layout avoiding horizontal table overflow:
     - _By Proctor:_ Date-grouped interactive checklist with batch saving.
     - _By Time Slot:_ Period supervisor headcount audit and deficit warnings (< room count).
8. **Destructive Action Confirmation & Protection:**
   - Two-step confirmation checkboxes for all deletion operations.
   - Relational dependency conflicts (`DependencyConflictError`) intercepted and reported with clear administrative explanations (e.g. course assigned in solved schedules).
9. **Initial Administrator Provisioning Script (`scripts/create_admin.py`):**
   - CLI utility to seed or reset primary admin credentials without hardcoded passwords.
10. **Comprehensive Test Suite (`tests/test_week10_auth_and_ui.py`):**
    - 17 automated tests covering password cryptography, authentication, role authorization, session state lifecycle, and service-layer UI validations.

---

## 2. Authentication Architecture & Security

```mermaid
flowchart LR
    subgraph Client / UI Tier
        A[Login Form: username, password] --> B[AuthService.authenticate]
    end

    subgraph Service Tier
        B --> C[UserRepository.get_by_username]
        C --> D[(User Table)]
        D -->|User Record| E{User Found & Active?}
        E -->|No| F[Perform Dummy Hash Check<br/>Return None]
        E -->|Yes| G[bcrypt.checkpw: password vs hashed_password]
        G -->|Match| H[Return UserDTO<br/>login_user to session_state]
        G -->|Mismatch| I[Return None<br/>Display Generic Error]
    end
```

### Password Hashing Standards

- **Algorithm:** `bcrypt` with salt rounds = 12.
- **Timing Oracle Protection:** If a username does not exist, `authenticate()` executes a dummy bcrypt comparison to ensure uniform execution time, preventing timing-based username enumeration.
- **Generic Error Messaging:** The UI presents _"Invalid username or password. Please try again."_ regardless of whether the username, password, or active status failed.

---

## 3. User Role & Permission Matrix

| Operation / Feature              | Head of Committee (`ADMIN`) | Committee Assistant (`ASSISTANT`) | Technical Protection Mechanism            |
| :------------------------------- | :-------------------------: | :-------------------------------: | :---------------------------------------- |
| **View Dashboard & Metrics**     |         ✅ Allowed          |            ✅ Allowed             | Read-only repository queries              |
| **Search & View Courses**        |         ✅ Allowed          |            ✅ Allowed             | `CourseService.list_exams()`              |
| **Create / Edit Courses**        |         ✅ Allowed          |           ❌ Restricted           | `is_admin()` conditional form gating      |
| **Delete Courses**               |      ✅ Allowed (Safe)      |           ❌ Restricted           | `is_admin()` + `DependencyConflictError`  |
| **View & Filter Rooms**          |         ✅ Allowed          |            ✅ Allowed             | `RoomService.list_rooms()`                |
| **Create / Edit Rooms**          |         ✅ Allowed          |           ❌ Restricted           | `is_admin()` conditional form gating      |
| **Delete Rooms**                 |      ✅ Allowed (Safe)      |           ❌ Restricted           | `is_admin()` + `DependencyConflictError`  |
| **View & Filter Time Slots**     |         ✅ Allowed          |            ✅ Allowed             | `TimeSlotService.list_time_slots()`       |
| **Create / Edit Time Slots**     |         ✅ Allowed          |           ❌ Restricted           | `is_admin()` conditional form gating      |
| **Delete Time Slots**            |      ✅ Allowed (Safe)      |           ❌ Restricted           | `is_admin()` + `DependencyConflictError`  |
| **View Proctor Directory**       |         ✅ Allowed          |            ✅ Allowed             | `ProctorService.list_proctors()`          |
| **Create / Edit Proctors**       |         ✅ Allowed          |           ❌ Restricted           | `is_admin()` conditional form gating      |
| **Delete Proctors**              |         ✅ Allowed          |           ❌ Restricted           | `is_admin()` check                        |
| **Manage Proctor Availability**  |         ✅ Allowed          |            ✅ Allowed             | `ProctorService.batch_set_availability()` |
| **Generate Schedules (Week 11)** |         ✅ Allowed          |           ❌ Restricted           | Role verification                         |

---

## 4. UI Structure & Clean Architecture

The UI is structured cleanly within `app/ui/` and is fully decoupled from the database and solver engines:

```text
app/ui/
├── __init__.py           # UI package exports
├── session.py            # Streamlit session state and role helpers
└── pages/
    ├── login.py          # Branded sign-in portal
    ├── dashboard.py      # Real-time metrics and readiness audit
    ├── courses.py        # Course & examination CRUD
    ├── rooms.py          # Venue & hall CRUD
    ├── time_slots.py     # Period & slot CRUD
    ├── proctors.py       # Faculty proctor CRUD
    ├── proctor_availability.py # Dual-view availability manager
    └── placeholders.py   # Week 11 & 12 preview screens
```

---

## 5. Test Suite Verification

A total of **204 automated tests** pass with 100% success rate across the entire repository:

| Test File                                 | Test Count | Focus Area                                           | Status          |
| :---------------------------------------- | :--------- | :--------------------------------------------------- | :-------------- |
| `tests/test_week3_foundation.py`          | 13         | Core entity models and domain invariants             | ✅ Passed       |
| `tests/test_database.py`                  | 24         | Schema migrations and SQLite/MySQL ORM               | ✅ Passed       |
| `tests/test_inspect_itc_dataset.py`       | 14         | ITC-2007 benchmark file inspection                   | ✅ Passed       |
| `tests/test_data_pipeline.py`             | 15         | Parsing, validation, and dataset generation          | ✅ Passed       |
| `tests/test_week5_services.py`            | 33         | Repositories, readiness, and data services           | ✅ Passed       |
| `tests/test_week6_solver.py`              | 20         | Model builder and CP-SAT solver engine               | ✅ Passed       |
| `tests/test_week7_hard_constraints.py`    | 22         | Hard constraint engines (HC1–HC9)                    | ✅ Passed       |
| `tests/test_week8_soft_constraints.py`    | 17         | Multi-objective soft constraint optimization         | ✅ Passed       |
| `tests/test_week9_schedule_generation.py` | 29         | Schedule generation service, diagnostics, export     | ✅ Passed       |
| `tests/test_week10_auth_and_ui.py`        | **17**     | Password hashing, authentication, roles, UI services | ✅ Passed       |
| **Total**                                 | **204**    | **Entire Project Automated Suite**                   | **100% Passed** |
