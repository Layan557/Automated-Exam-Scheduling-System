#!/usr/bin/env python3
"""
Pre-Scheduling Data Readiness Diagnostic CLI
============================================
University of Hail — Automated Exam Scheduling System
Week 5 Implementation

Audits the database or an in-memory instance to verify that all courses,
rooms, time slots, proctors, and student enrollments satisfy all prerequisites
for Google OR-Tools CP-SAT solver execution.
"""

import sys
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy.orm import Session

from app.config.database import check_db_connection, get_db_engine
from app.config.settings import get_settings
from app.services.readiness_service import DataReadinessService
from app.services.scheduling_data_service import SchedulingDataService


def run_readiness_check(session: Session = None) -> int:
    """
    Connects to database, compiles problem data, validates readiness, and prints summary.
    Returns 0 if READY (or warnings only), 1 if errors or unreachable.
    """
    settings = get_settings()

    print("=" * 60)
    print(" SCHEDULING DATA READINESS AUDIT")
    print(" University of Hail — Automated Exam Scheduling System")
    print("=" * 60)

    # 1. Check DB connectivity
    if session is None:
        reachable, msg = check_db_connection(settings)
        if not reachable:
            from pathlib import Path
            sqlite_file = Path("data/exam_scheduler.db")
            if sqlite_file.exists():
                print(f"[NOTE] MySQL unreachable. Falling back to local development database ({sqlite_file}).")
                from sqlalchemy import create_engine
                engine = create_engine(f"sqlite:///{sqlite_file.as_posix()}", future=True)
                active_session = Session(engine)
            else:
                print("\n[ERROR] Database is unreachable. Cannot inspect scheduling data.")
                print(f"Details: {msg}")
                print("\nStatus: FAILED")
                return 1
        else:
            engine = get_db_engine(settings)
            active_session = Session(engine)
    else:
        active_session = session

    try:
        # 2. Compile problem data
        print("\nLoading scheduling dataset from persistence layer...")
        data_svc = SchedulingDataService(active_session)
        problem_data = data_svc.load_problem_data()

        # 3. Validate readiness
        print("Executing pre-scheduling readiness validation rules...")
        readiness_svc = DataReadinessService(active_session)
        report = readiness_svc.validate_problem_data(problem_data)

        # 4. Print structured summary
        print("\n" + "-" * 60)
        print("Scheduling Data Readiness")
        print("-" * 60)
        print(f"Academic Levels: {report.counts.get('academic_levels', 0):,}")
        print(f"Exams:           {report.counts.get('exams', 0):,}")
        print(f"Students:        {report.counts.get('students', 0):,}")
        print(f"Enrollments:     {report.counts.get('enrollments', 0):,}")
        print(f"Rooms:           {report.counts.get('rooms', 0):,}")
        print(f"Time Slots:      {report.counts.get('time_slots', 0):,}")
        print(f"Proctors:        {report.counts.get('proctors', 0):,}")
        print(f"Availabilities:  {report.counts.get('proctor_availabilities', 0):,}")
        print(f"Constraints:     {report.counts.get('benchmark_constraints', 0):,}")
        print(f"Conflict Pairs:  {len(problem_data.conflict_matrix):,}")
        print("-" * 60)
        print(f"Errors:   {report.error_count}")
        print(f"Warnings: {report.warning_count}")
        print(f"\nStatus:   {report.status_label()}")
        print("-" * 60)

        # Print details if any
        if report.errors:
            print("\nCRITICAL ERRORS (Must resolve before solving):")
            for idx, err in enumerate(report.errors, start=1):
                print(f"  [{idx}] {err}")

        if report.warnings:
            print("\nOPERATIONAL WARNINGS (Advisory):")
            for idx, warn in enumerate(report.warnings, start=1):
                print(f"  [{idx}] {warn}")

        print("=" * 60)

        return 0 if report.is_ready else 1

    finally:
        if session is None:
            active_session.close()


if __name__ == "__main__":
    exit_code = run_readiness_check()
    sys.exit(exit_code)
