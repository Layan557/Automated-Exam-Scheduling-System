#!/usr/bin/env python3
"""
Database Summary & Source Reconciliation CLI Utility
====================================================
Reports record counts from all relational database tables and validates
100% count reconciliation against canonical source CSV datasets.
"""

import csv
from pathlib import Path
import sys
from typing import Dict, Optional, Tuple

# Ensure project root is available in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.config import get_settings, check_db_connection, get_db_engine
from app.models import (
    AcademicLevel,
    Exam,
    Student,
    Enrollment,
    Room,
    TimeSlot,
    Proctor,
    ProctorAvailability,
    BenchmarkConstraint,
    ExamSchedule,
    ScheduleAssignment,
    User,
)
from app.utils.logger import setup_logging, get_logger

logger = get_logger("scripts.database_summary")


def get_source_csv_counts(processed_dir: Path, supplemental_dir: Path) -> Dict[str, int]:
    """Reads record counts directly from canonical CSV files."""
    def _count_csv(filepath: Path) -> int:
        if not filepath.exists():
            return 0
        with open(filepath, mode="r", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if header is None:
                return 0
            return sum(1 for _ in reader)

    return {
        "academic_levels": 4,  # Defined institutional cohorts (Levels 1-4)
        "exams": _count_csv(processed_dir / "exams.csv"),
        "students": _count_csv(processed_dir / "students.csv"),
        "enrollments": _count_csv(processed_dir / "enrollments.csv"),
        "rooms": _count_csv(processed_dir / "rooms.csv"),
        "time_slots": _count_csv(processed_dir / "time_slots.csv"),
        "proctors": _count_csv(supplemental_dir / "proctors.csv"),
        "proctor_availabilities": _count_csv(supplemental_dir / "proctor_availability.csv"),
        "benchmark_constraints": _count_csv(processed_dir / "benchmark_constraints.csv"),
        "exam_schedules": 0,       # No schedule generated yet
        "schedule_assignments": 0, # No assignments generated yet
    }


def get_database_counts(session: Session) -> Dict[str, int]:
    """Queries active database record counts for all registered tables."""
    return {
        "users": int(session.scalar(select(func.count()).select_from(User)) or 0),
        "academic_levels": int(session.scalar(select(func.count()).select_from(AcademicLevel)) or 0),
        "exams": int(session.scalar(select(func.count()).select_from(Exam)) or 0),
        "students": int(session.scalar(select(func.count()).select_from(Student)) or 0),
        "enrollments": int(session.scalar(select(func.count()).select_from(Enrollment)) or 0),
        "rooms": int(session.scalar(select(func.count()).select_from(Room)) or 0),
        "time_slots": int(session.scalar(select(func.count()).select_from(TimeSlot)) or 0),
        "proctors": int(session.scalar(select(func.count()).select_from(Proctor)) or 0),
        "proctor_availabilities": int(session.scalar(select(func.count()).select_from(ProctorAvailability)) or 0),
        "benchmark_constraints": int(session.scalar(select(func.count()).select_from(BenchmarkConstraint)) or 0),
        "exam_schedules": int(session.scalar(select(func.count()).select_from(ExamSchedule)) or 0),
        "schedule_assignments": int(session.scalar(select(func.count()).select_from(ScheduleAssignment)) or 0),
    }


def run_summary(engine=None) -> Tuple[bool, Dict[str, Dict[str, int]]]:
    """
    Executes database summary and reconciliation audit.
    
    Returns:
        (reconciled_ok, comparison_data)
    """
    settings = get_settings()
    active_engine = engine or get_db_engine(settings)

    proc_dir = PROJECT_ROOT / "data" / "processed"
    supp_dir = PROJECT_ROOT / "data" / "supplemental"

    source_counts = get_source_csv_counts(proc_dir, supp_dir)

    with Session(active_engine) as session:
        db_counts = get_database_counts(session)

    print("=" * 78)
    print(" DATABASE SUMMARY & CANONICAL DATASET RECONCILIATION REPORT")
    print(" University of Hail — Automated Exam Scheduling System")
    print("=" * 78)
    print(f"{'Entity Table':<26} | {'Database Count':>15} | {'Source CSV Count':>16} | {'Status':<10}")
    print("-" * 78)

    all_matched = True
    comparison = {}

    for entity, src_cnt in source_counts.items():
        db_cnt = db_counts.get(entity, 0)
        matched = (db_cnt == src_cnt)
        if not matched:
            all_matched = False
        status_str = "MATCH" if matched else "MISMATCH"
        print(f"{entity.replace('_', ' ').title():<26} | {db_cnt:>15,} | {src_cnt:>16,} | {status_str:<10}")
        comparison[entity] = {"db": db_cnt, "source": src_cnt, "match": matched}

    print("-" * 78)
    print(f"Users (Administrative):     {db_counts.get('users', 0):>15,}")
    print(f"Active Schedules (Week 4):  {db_counts.get('exam_schedules', 0):>15,} (Must be 0 in Week 4)")
    print("=" * 78)

    if all_matched:
        print("[SUCCESS] All database table records match canonical CSV source counts exactly!")
    else:
        print("[WARNING] Discrepancies detected between database and source files.")
        if db_counts.get("exams", 0) == 0:
            print("Notice: Database appears empty. Run 'python scripts/import_dataset.py' to populate tables.")

    return all_matched, comparison


def main() -> int:
    setup_logging("INFO")
    settings = get_settings()

    connected, msg = check_db_connection(settings)
    if not connected:
        print("[ERROR] Database is unreachable. Cannot produce database summary.")
        print(f"Diagnosis: {msg}")
        return 1

    matched, _ = run_summary()
    return 0 if matched else 1


if __name__ == "__main__":
    sys.exit(main())
