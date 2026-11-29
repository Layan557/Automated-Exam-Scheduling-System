#!/usr/bin/env python3
"""
Dataset Importer CLI Utility
============================
Imports canonical processed and supplemental CSV datasets into the relational database.
Enforces transactional integrity, dependency ordering, and validation before insert.

Import Pipeline:
raw ITC -> parse -> validate -> canonical CSV -> relational database
"""

import argparse
import csv
from datetime import datetime
from pathlib import Path
import sys
from typing import Dict, List, Optional, Tuple

# Ensure project root is available in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy.orm import Session
from app.config import get_settings, check_db_connection, get_db_engine
from app.models import (
    Base,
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
)
from app.utils.logger import setup_logging, get_logger

logger = get_logger("scripts.import_dataset")


def validate_source_files(processed_dir: Path, supplemental_dir: Path) -> List[str]:
    """Verifies that all required CSV files exist and are non-empty before initiating database insert."""
    required = [
        processed_dir / "exams.csv",
        processed_dir / "students.csv",
        processed_dir / "enrollments.csv",
        processed_dir / "rooms.csv",
        processed_dir / "time_slots.csv",
        processed_dir / "benchmark_constraints.csv",
        supplemental_dir / "academic_levels.csv",
        supplemental_dir / "proctors.csv",
        supplemental_dir / "proctor_availability.csv",
    ]
    missing = []
    for filepath in required:
        if not filepath.exists():
            missing.append(f"Missing file: {filepath}")
        elif filepath.stat().st_size == 0:
            missing.append(f"Empty file: {filepath}")
    return missing


def import_dataset(
    engine=None,
    reset: bool = False,
    processed_dir: Optional[Path] = None,
    supplemental_dir: Optional[Path] = None,
) -> Tuple[bool, Dict[str, int]]:
    """
    Executes transactional import of processed and supplemental datasets into database.
    
    Args:
        engine: SQLAlchemy engine to use (defaults to global engine).
        reset: If True, deletes existing table records before importing.
        processed_dir: Path to data/processed directory.
        supplemental_dir: Path to data/supplemental directory.
        
    Returns:
        (True, counts_dict) if import succeeded, (False, {}) otherwise.
    """
    settings = get_settings()
    active_engine = engine or get_db_engine(settings)
    
    proc_dir = processed_dir or (PROJECT_ROOT / "data" / "processed")
    supp_dir = supplemental_dir or (PROJECT_ROOT / "data" / "supplemental")

    # Step 1: Pre-import file validation
    file_errors = validate_source_files(proc_dir, supp_dir)
    if file_errors:
        print("[ERROR] Pre-import file validation failed:")
        for err in file_errors:
            print(f"  - {err}")
        return False, {}

    # Ensure schema exists
    Base.metadata.create_all(bind=active_engine)

    counts: Dict[str, int] = {}

    with Session(active_engine) as session:
        try:
            with session.begin():
                if reset:
                    logger.info("Reset requested: cleaning existing table records...")
                    # Delete in reverse dependency order
                    session.query(ScheduleAssignment).delete()
                    session.query(ExamSchedule).delete()
                    session.query(BenchmarkConstraint).delete()
                    session.query(ProctorAvailability).delete()
                    session.query(Enrollment).delete()
                    session.query(Exam).delete()
                    session.query(Student).delete()
                    session.query(Room).delete()
                    session.query(TimeSlot).delete()
                    session.query(Proctor).delete()
                    session.query(AcademicLevel).delete()
                    session.flush()

                # 1. Academic Levels
                logger.info("Importing academic levels...")
                levels_map = {
                    1: ("LVL-1", "Academic Level 1", 1),
                    2: ("LVL-2", "Academic Level 2", 2),
                    3: ("LVL-3", "Academic Level 3", 3),
                    4: ("LVL-4", "Academic Level 4", 4),
                }
                for lvl_id, (code, name, yr) in levels_map.items():
                    existing = session.get(AcademicLevel, lvl_id)
                    if not existing:
                        session.add(AcademicLevel(id=lvl_id, code=code, name=name, year_number=yr))
                session.flush()
                counts["academic_levels"] = session.query(AcademicLevel).count()

                # Read exam-level mapping
                exam_to_level: Dict[int, int] = {}
                with open(supp_dir / "academic_levels.csv", mode="r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        exam_to_level[int(row["exam_id"])] = int(row["academic_level"])

                # 2. Exams
                logger.info("Importing exams...")
                with open(proc_dir / "exams.csv", mode="r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        eid = int(row["exam_id"])
                        if not session.get(Exam, eid):
                            session.add(
                                Exam(
                                    id=eid,
                                    course_code=row["course_code"],
                                    title=row["title"],
                                    duration_minutes=int(row["duration_minutes"]),
                                    student_count=int(row["student_count"]),
                                    academic_level_id=exam_to_level.get(eid, 1),
                                )
                            )
                session.flush()
                counts["exams"] = session.query(Exam).count()

                # 3. Students
                logger.info("Importing students...")
                with open(proc_dir / "students.csv", mode="r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        sid = int(row["student_id"])
                        if not session.get(Student, sid):
                            session.add(
                                Student(
                                    id=sid,
                                    student_number=row["student_number"],
                                    student_name=row["student_name"],
                                )
                            )
                session.flush()
                counts["students"] = session.query(Student).count()

                # 4. Enrollments (bulk insert)
                logger.info("Importing enrollments...")
                enrollments_to_add = []
                with open(proc_dir / "enrollments.csv", mode="r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        enrollments_to_add.append(
                            Enrollment(
                                id=int(row["enrollment_id"]),
                                exam_id=int(row["exam_id"]),
                                student_id=int(row["student_id"]),
                            )
                        )
                # If reset or table empty, bulk add
                if session.query(Enrollment).count() == 0:
                    session.bulk_save_objects(enrollments_to_add)
                session.flush()
                counts["enrollments"] = session.query(Enrollment).count()

                # 5. Rooms
                logger.info("Importing rooms...")
                with open(proc_dir / "rooms.csv", mode="r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        rid = int(row["room_id"])
                        if not session.get(Room, rid):
                            session.add(
                                Room(
                                    id=rid,
                                    room_code=row["room_code"],
                                    capacity=int(row["capacity"]),
                                    penalty=int(row["penalty"]),
                                )
                            )
                session.flush()
                counts["rooms"] = session.query(Room).count()

                # 6. Time Slots
                logger.info("Importing time slots...")
                with open(proc_dir / "time_slots.csv", mode="r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        ts_id = int(row["time_slot_id"])
                        if not session.get(TimeSlot, ts_id):
                            d = datetime.strptime(row["exam_date"], "%Y-%m-%d").date()
                            t = datetime.strptime(row["start_time"], "%H:%M:%S").time()
                            session.add(
                                TimeSlot(
                                    id=ts_id,
                                    exam_date=d,
                                    start_time=t,
                                    duration_minutes=int(row["duration_minutes"]),
                                    penalty=int(row["penalty"]),
                                )
                            )
                session.flush()
                counts["time_slots"] = session.query(TimeSlot).count()

                # 7. Proctors
                logger.info("Importing proctors...")
                with open(supp_dir / "proctors.csv", mode="r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        pid = row["proctor_id"]
                        if not session.get(Proctor, pid):
                            session.add(
                                Proctor(
                                    id=pid,
                                    proctor_name=row["proctor_name"],
                                    max_exams=int(row["max_exams"]),
                                    is_active=True,
                                )
                            )
                session.flush()
                counts["proctors"] = session.query(Proctor).count()

                # 8. Proctor Availability (bulk insert)
                logger.info("Importing proctor availability...")
                avail_to_add = []
                with open(supp_dir / "proctor_availability.csv", mode="r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for idx, row in enumerate(reader):
                        avail_to_add.append(
                            ProctorAvailability(
                                proctor_id=row["proctor_id"],
                                time_slot_id=int(row["time_slot_id"]),
                                available=(row["available"] == "1"),
                            )
                        )
                if session.query(ProctorAvailability).count() == 0:
                    session.bulk_save_objects(avail_to_add)
                session.flush()
                counts["proctor_availabilities"] = session.query(ProctorAvailability).count()

                # 9. Benchmark Constraints
                logger.info("Importing benchmark constraints...")
                with open(proc_dir / "benchmark_constraints.csv", mode="r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        cid = int(row["constraint_id"])
                        if not session.get(BenchmarkConstraint, cid):
                            session.add(
                                BenchmarkConstraint(
                                    id=cid,
                                    constraint_type=row["constraint_type"],
                                    exam_a_id=int(row["exam_a_id"]),
                                    exam_b_id=int(row["exam_b_id"]),
                                    raw_line=row["raw_line"],
                                )
                            )
                session.flush()
                counts["benchmark_constraints"] = session.query(BenchmarkConstraint).count()

                # 10. Schedules count check (must be 0)
                counts["exam_schedules"] = session.query(ExamSchedule).count()
                counts["schedule_assignments"] = session.query(ScheduleAssignment).count()

            logger.info("Transaction committed successfully. Dataset import complete.")
            return True, counts

        except Exception as exc:
            logger.exception("Database import failed, transaction rolled back: %s", exc)
            print(f"[ERROR] Import failed and transaction was rolled back: {exc}")
            return False, {}


def main() -> int:
    parser = argparse.ArgumentParser(description="Import processed and supplemental datasets into MySQL.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Purge existing records before importing new dataset (controlled replacement).",
    )
    args = parser.parse_args()

    setup_logging("INFO")
    settings = get_settings()

    print("=" * 70)
    print(" CANONICAL DATASET IMPORT PIPELINE")
    print(" University of Hail — Automated Exam Scheduling System")
    print("=" * 70)
    print(f" Target: {settings.db_name} at {settings.db_host}:{settings.db_port}")
    print(f" Reset Mode: {'ENABLED (Purging existing records)' if args.reset else 'IDEMPOTENT (Skip existing PKs)'}")
    print("-" * 70)

    # Pre-check database connection
    connected, msg = check_db_connection(settings)
    if not connected:
        print("[ERROR] Cannot import: Database is currently unreachable.")
        print(f"Diagnosis: {msg}")
        return 1

    success, counts = import_dataset(reset=args.reset)

    print("-" * 70)
    if success:
        print("[SUCCESS] Dataset imported into relational database successfully!")
        print("\nSummary of Imported Records:")
        for entity, count in counts.items():
            print(f"  - {entity.replace('_', ' ').title():<26}: {count:,}")
        print("=" * 70)
        return 0
    else:
        print("[FAILURE] Dataset import failed.")
        print("=" * 70)
        return 1


if __name__ == "__main__":
    sys.exit(main())
