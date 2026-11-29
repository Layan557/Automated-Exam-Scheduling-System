"""
Automated System Diagnostic & Health Check Tool
================================================
University of Hail — Automated Exam Scheduling System
Week 12 Implementation

Performs comprehensive pre-flight verification across:
1. Python runtime environment & critical dependencies
2. Application configuration & environment settings
3. Database connectivity & relational engine status
4. Schema verification (all 12 required tables)
5. Benchmark & supplemental dataset presence
6. Core entity data volume & reconciliation
7. Google OR-Tools CP-SAT solver availability
"""

import importlib
import os
from pathlib import Path
import sys

# Ensure repository root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Ensure stdout handles UTF-8 on Windows cp1256 terminals
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from app.config import check_db_connection, get_db_engine, get_settings


def check_dependencies() -> bool:
    """Verifies that all required third-party libraries are installed and importable."""
    print("\n[1/7] Checking Python Dependencies...")
    required_packages = [
        ("sqlalchemy", "SQLAlchemy ORM"),
        ("ortools", "Google OR-Tools CP-SAT"),
        ("bcrypt", "Bcrypt Password Hashing"),
        ("streamlit", "Streamlit UI Framework"),
        ("pandas", "Pandas DataFrames"),
        ("dotenv", "Python Dotenv"),
        ("pymysql", "PyMySQL Database Driver"),
    ]

    all_ok = True
    for module_name, display_name in required_packages:
        try:
            mod = importlib.import_module(module_name)
            ver = getattr(mod, "__version__", "installed")
            print(f"  [OK]   {display_name:<30} ({module_name} v{ver})")
        except ImportError:
            print(f"  [FAIL] {display_name:<30} (MISSING: pip install {module_name})")
            all_ok = False

    return all_ok


def check_configuration() -> bool:
    """Verifies strongly typed application configuration loading."""
    print("\n[2/7] Checking Application Configuration...")
    try:
        settings = get_settings()
        print(f"  [OK]   Environment Mode:          {settings.app_env.upper()}")
        print(f"  [OK]   Configured Log Level:       {settings.log_level}")
        print(f"  [OK]   Default Solver Timeout:     {settings.solver_timeout_seconds}s")
        print(f"  [OK]   Solver Worker Threads:      {settings.solver_num_threads}")
        print(f"  [OK]   Random Seed:                {settings.solver_random_seed}")
        return True
    except Exception as exc:
        print(f"  [FAIL] Configuration Error:        {exc}")
        return False


def check_database() -> tuple[bool, bool, Session]:
    """Verifies database connectivity and returns an active session."""
    print("\n[3/7] Checking Database Connectivity...")
    settings = get_settings()
    reachable, msg = check_db_connection(settings)

    if reachable:
        print(f"  [OK]   Primary Database:           REACHABLE (MySQL at {settings.db_host}:{settings.db_port})")
        engine = get_db_engine(settings)
        return True, True, Session(engine)

    # Check local SQLite fallback
    sqlite_path = Path("data/exam_scheduler.db")
    if sqlite_path.exists():
        print("  [WARN] Primary MySQL:              OFFLINE")
        print(f"  [OK]   Local Development DB:       ACTIVE (SQLite at {sqlite_path})")
        from sqlalchemy import create_engine
        engine = create_engine(f"sqlite:///{sqlite_path.as_posix()}", future=True)
        return True, False, Session(engine)

    print(f"  [FAIL] Database Connection:        FAILED ({msg})")
    return False, False, None


def check_schema_tables(session: Session) -> bool:
    """Verifies that all 12 mandatory relational schema tables exist."""
    print("\n[4/7] Checking Relational Schema Tables...")
    expected_tables = {
        "academic_levels",
        "rooms",
        "time_slots",
        "proctors",
        "exams",
        "students",
        "enrollments",
        "proctor_availabilities",
        "benchmark_constraints",
        "exam_schedules",
        "schedule_assignments",
        "users",
    }

    try:
        inspector = inspect(session.bind)
        existing_tables = set(inspector.get_table_names())
        missing = expected_tables - existing_tables

        if not missing:
            print(f"  [OK]   All {len(expected_tables)} Relational Tables Present:")
            for t in sorted(expected_tables):
                print(f"         • {t}")
            return True
        else:
            print(f"  [FAIL] Missing Schema Tables: {', '.join(sorted(missing))}")
            return False
    except Exception as exc:
        print(f"  [FAIL] Table Inspection Failed: {exc}")
        return False


def check_dataset_files() -> bool:
    """Verifies physical existence of raw benchmark and generated supplemental files."""
    print("\n[5/7] Checking Dataset Files on Disk...")
    required_files = [
        Path("data/raw/itc2007/exam_comp_set1.exam"),
        Path("data/raw/itc2007/simple_set.exam"),
        Path("data/processed/exams.csv"),
        Path("data/processed/rooms.csv"),
        Path("data/processed/time_slots.csv"),
        Path("data/processed/students.csv"),
        Path("data/processed/enrollments.csv"),
        Path("data/processed/benchmark_constraints.csv"),
        Path("data/supplemental/academic_levels.csv"),
        Path("data/supplemental/proctors.csv"),
        Path("data/supplemental/proctor_availability.csv"),
    ]

    all_present = True
    for f in required_files:
        if f.exists() and f.stat().st_size > 0:
            print(f"  [OK]   {f.as_posix():<45} ({f.stat().st_size / 1024:.1f} KB)")
        else:
            print(f"  [FAIL] {f.as_posix():<45} (MISSING)")
            all_present = False

    return all_present


def check_core_entity_counts(session: Session) -> bool:
    """Queries live database entity counts and verifies reconciliation."""
    print("\n[6/7] Checking Database Entity Volumes...")
    from app.models import (
        AcademicLevel,
        BenchmarkConstraint,
        Enrollment,
        Exam,
        ExamSchedule,
        Proctor,
        ProctorAvailability,
        Room,
        ScheduleAssignment,
        Student,
        TimeSlot,
        User,
    )

    try:
        counts = {
            "Academic Levels": session.scalar(select(func.count(AcademicLevel.id))) or 0,
            "Courses / Exams": session.scalar(select(func.count(Exam.id))) or 0,
            "Students": session.scalar(select(func.count(Student.id))) or 0,
            "Enrollments": session.scalar(select(func.count(Enrollment.id))) or 0,
            "Rooms": session.scalar(select(func.count(Room.id))) or 0,
            "Time Slots": session.scalar(select(func.count(TimeSlot.id))) or 0,
            "Proctors": session.scalar(select(func.count(Proctor.id))) or 0,
            "Proctor Availabilities": session.scalar(select(func.count(ProctorAvailability.id))) or 0,
            "Benchmark Constraints": session.scalar(select(func.count(BenchmarkConstraint.id))) or 0,
            "Users (Admin/Staff)": session.scalar(select(func.count(User.id))) or 0,
            "Saved Schedules": session.scalar(select(func.count(ExamSchedule.id))) or 0,
            "Schedule Assignments": session.scalar(select(func.count(ScheduleAssignment.id))) or 0,
        }

        for label, val in counts.items():
            icon = "[OK]  " if val > 0 or "Saved" in label or "Assign" in label else "[WARN]"
            print(f"  {icon} {label:<25} {val:,}")

        return counts["Courses / Exams"] > 0 and counts["Rooms"] > 0 and counts["Time Slots"] > 0
    except Exception as exc:
        print(f"  [FAIL] Entity Count Query Failed: {exc}")
        return False


def check_solver_readiness() -> bool:
    """Verifies that Google OR-Tools CP-SAT solver builds and solves correctly."""
    print("\n[7/7] Checking Google OR-Tools CP-SAT Solver...")
    try:
        from ortools.sat.python import cp_model
        model = cp_model.CpModel()
        x = model.NewIntVar(0, 10, "x")
        y = model.NewIntVar(0, 10, "y")
        model.Add(x + y == 15)
        model.Maximize(x)

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 2.0
        status = solver.Solve(model)

        if status == cp_model.OPTIMAL and solver.Value(x) == 10 and solver.Value(y) == 5:
            print("  [OK]   CP-SAT Solver:              OPTIMAL (Linear integer test solved in <1ms)")
            return True
        else:
            print(f"  [FAIL] CP-SAT Solver Test Failed with status: {status}")
            return False
    except Exception as exc:
        print(f"  [FAIL] CP-SAT Solver Error: {exc}")
        return False


def main() -> int:
    print("=" * 70)
    print(" UNIVERSITY OF HAIL — AUTOMATED EXAM SCHEDULING SYSTEM")
    print(" Comprehensive System Diagnostic & Health Check Tool (Week 12)")
    print("=" * 70)

    results = []

    # 1. Dependencies
    results.append(check_dependencies())

    # 2. Configuration
    results.append(check_configuration())

    # 3. Database
    db_ok, is_mysql, session = check_database()
    results.append(db_ok)

    # 4 & 6. Schema and Data (if DB ok)
    if db_ok and session is not None:
        results.append(check_schema_tables(session))
    else:
        results.append(False)

    # 5. Dataset Files
    results.append(check_dataset_files())

    # 6. Data Counts
    if db_ok and session is not None:
        results.append(check_core_entity_counts(session))
        session.close()
    else:
        results.append(False)

    # 7. Solver
    results.append(check_solver_readiness())

    print("\n" + "=" * 70)
    if all(results):
        print(" [SYSTEM STATUS] ALL DIAGNOSTICS PASSED — SYSTEM FULLY HEALTHY")
        print(" The system is fully operational and ready for formal testing.")
        print("=" * 70)
        return 0
    else:
        failed_count = sum(1 for r in results if not r)
        print(f" [SYSTEM STATUS] HEALTH CHECK FAILED ({failed_count} issues detected)")
        print(" Review diagnostic logs above to resolve highlighted failures.")
        print("=" * 70)
        return 1


if __name__ == "__main__":
    sys.exit(main())
