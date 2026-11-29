# System Defect Log: University of Hail Examination Scheduling System

**Document Version:** 1.0  
**Date:** October 2026  
**System Baseline:** Week 13 Functional Verification & Quality Assurance  

---

## 1. Overview & Policy

This defect log tracks confirmed defects, architectural anomalies, runtime errors, and data inconsistencies discovered during development, integration audits, and formal functional testing across Weeks 12 and 13.

In strict compliance with project quality standards:
- **Zero Fabrication:** Only genuine, empirically reproduced defects are recorded.
- **Classification:** Severity is categorized as **Critical**, **High**, **Medium**, or **Low**.
- **Traceability:** Every defect records its discovery mechanism, root-cause analysis, and verified remediation.

---

## 2. Defect Registry

### DEF-01: Windows Terminal Character Encoding Exception on Diagnostics Scripts

| Field | Details |
|---|---|
| **Defect ID** | `DEF-01` |
| **Description** | Console health-check and readiness scripts failed on Windows machines with an unhandled `UnicodeEncodeError: 'charmap' codec can't encode character '\u2705'` when printing status indicators. |
| **Severity** | **Medium** |
| **Detected By** | CLI Pre-flight execution (`scripts/system_check.py` and `scripts/check_scheduling_readiness.py`) on Windows. |
| **Root Cause** | Standard Windows command line consoles in Saudi Arabia/MENA regions default to code page 1256 (`cp1256`), which lacks glyph support for standard Unicode emoji characters. Printing emoji literals directly to stdout caused immediate unhandled encoding crashes. |
| **Fix** | Reconfigured `sys.stdout` to UTF-8 with replacement error handling: `sys.stdout.reconfigure(encoding="utf-8", errors="replace")`. Replaced all Unicode emoji literals with universally compatible ASCII bracketed tags (`[OK]`, `[WARN]`, `[FAIL]`). |
| **Status** | **CLOSED / VERIFIED** |

---

### DEF-02: Presentation Layer Database Boundary Violation in Schedule Generation

| Field | Details |
|---|---|
| **Defect ID** | `DEF-02` |
| **Description** | In `app/ui/pages/schedule_generation.py`, the user interface view directly imported SQLAlchemy `func` and executed raw ORM scalar queries (`session.scalar(select(func.count(Exam.exam_id)))`) to populate dashboard metric cards. |
| **Severity** | **Low / Architectural** |
| **Detected By** | Week 12 Architectural Layer Audit (Task 2). |
| **Root Cause** | Bypassing repository abstraction to perform quick count queries directly within the presentation component, violating the project's strict 4-tier layer isolation principle. |
| **Fix** | Refactored `app/ui/pages/schedule_generation.py` to route all entity count queries exclusively through dedicated repository layer interfaces (`ExamRepository(session).count()`, `StudentRepository(session).count()`, etc.). Raw SQL and ORM queries were completely excised from the UI layer. |
| **Status** | **CLOSED / VERIFIED** |

---

### DEF-03: Arbitrary Ordering on Multi-Slot Retrieval in TimeSlot Repository

| Field | Details |
|---|---|
| **Defect ID** | `DEF-03` |
| **Description** | Calling `time_slot_repo.list_all()` or `time_slot_service.list_time_slots()` returned periods in non-deterministic database storage order rather than guaranteed chronological progression. |
| **Severity** | **Low** |
| **Detected By** | Task 5 Time-Slot Management Unit Testing (`DATA-17`). |
| **Root Cause** | `TimeSlotRepository` inherited the generic `list_all()` method from `BaseRepository`, which performs a simple `select(self.model_cls)` without an `ORDER BY` clause. In SQLite and MySQL, records inserted out of chronological order were returned in insertion order, disrupting chronological timetable views and timeline grouping. |
| **Fix** | Overrode `list_all()` in `TimeSlotRepository` with explicit multi-column sorting: `select(TimeSlot).order_by(TimeSlot.exam_date.asc(), TimeSlot.start_time.asc(), TimeSlot.id.asc())`. |
| **Status** | **CLOSED / VERIFIED** |

---

### DEF-04: Offline Development Database Connection Failure in Readiness Diagnostics

| Field | Details |
|---|---|
| **Defect ID** | `DEF-04` |
| **Description** | When running `scripts/check_scheduling_readiness.py` without an active MySQL service (e.g., during offline mobile development or standalone workstation testing), the script halted with an unhandled `OperationalError` timeout. |
| **Severity** | **Medium** |
| **Detected By** | Week 12 Pre-solve integration testing in offline environment. |
| **Root Cause** | The script strictly required a live MySQL connection and lacked fallback logic to the populated local SQLite development database (`data/exam_scheduler.db`). |
| **Fix** | Added automatic development fallback in `scripts/check_scheduling_readiness.py` and `app/ui/session.py`. If MySQL 3306 is unreachable, the system catches the operational error, logs a clean diagnostic warning, and smoothly falls back to the local SQLite database. |
| **Status** | **CLOSED / VERIFIED** |

---

## 3. Defect Summary Metrics

- **Total Confirmed Defects Logged:** 4
- **Critical Defects:** 0
- **High Severity Defects:** 0
- **Medium Severity Defects:** 2 (`DEF-01`, `DEF-04`)
- **Low / Architectural Defects:** 2 (`DEF-02`, `DEF-03`)
- **Resolved / Closed Defects:** 4 (100%)
- **Unresolved / Open Defects:** 0 (0%)

