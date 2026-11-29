"""Combined cross-entity relational validator for the processed examination dataset.

Verifies end-to-end relational consistency, foreign keys, and operational constraints across:
- Processed benchmark entities (exams, students, enrollments, rooms, time_slots, constraints)
- Supplemental project entities (academic_levels, proctors, proctor_availability)

University of Hail — Graduation Project
Automated Exam Scheduling System Using Constraint-Based Algorithm
"""

import csv
import json
import os
from typing import Any, Dict, List, Optional, Set
from app.data.validators import ValidationIssue, ValidationReport


class CombinedDatasetValidator:
    """Validates relational and constraint consistency across all CSV files in processed/ and supplemental/."""

    def __init__(
        self,
        processed_dir: str = "data/processed",
        supplemental_dir: str = "data/supplemental",
    ) -> None:
        self.processed_dir = processed_dir
        self.supplemental_dir = supplemental_dir

    def validate_all(self, raise_on_error: bool = False) -> ValidationReport:
        """Run comprehensive cross-table integrity checks.
        
        Args:
            raise_on_error: If True, raises ValueError upon failure.
            
        Returns:
            ValidationReport detailing all checks and issues.
        """
        report = ValidationReport(target_name="Combined Project Dataset", is_valid=True)

        # 1. Verify existence of all required files
        req_processed = ["exams.csv", "students.csv", "enrollments.csv", "rooms.csv", "time_slots.csv", "benchmark_constraints.csv", "metadata.json"]
        req_supplemental = ["academic_levels.csv", "proctors.csv", "proctor_availability.csv"]

        for f in req_processed:
            p = os.path.join(self.processed_dir, f)
            if not os.path.exists(p):
                report.add_error("FILE_MISSING", f"Required processed file '{f}' missing from {self.processed_dir}.")
        for f in req_supplemental:
            p = os.path.join(self.supplemental_dir, f)
            if not os.path.exists(p):
                report.add_error("FILE_MISSING", f"Required supplemental file '{f}' missing from {self.supplemental_dir}.")

        if not report.is_valid:
            if raise_on_error:
                raise ValueError(report.summary())
            return report

        # 2. Load entity sets and maps
        exams = self._load_exams(report)
        students = self._load_students(report)
        rooms = self._load_rooms(report)
        time_slots = self._load_time_slots(report)
        academic_levels = self._load_academic_levels(report)
        proctors = self._load_proctors(report)

        # 3. Validate Enrollments (Foreign keys & bounds)
        self._validate_enrollments(exams, students, report)

        # 4. Validate Academic Levels (100% 1-to-1 coverage)
        self._validate_academic_level_coverage(exams, academic_levels, report)

        # 5. Validate Proctor Availability (Foreign keys & slot coverage)
        self._validate_proctor_availability(proctors, time_slots, len(rooms), report)

        # 6. Validate Benchmark Constraints (Foreign keys & logic)
        self._validate_benchmark_constraints(exams, report)

        # 7. Global Capacity & Feasibility Invariants
        self._validate_feasibility_invariants(exams, rooms, time_slots, proctors, report)

        if raise_on_error and not report.is_valid:
            raise ValueError(report.summary())

        return report

    def _load_exams(self, report: ValidationReport) -> Dict[int, Dict[str, Any]]:
        path = os.path.join(self.processed_dir, "exams.csv")
        exams: Dict[int, Dict[str, Any]] = {}
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    eid = int(row["exam_id"])
                    dur = int(row["duration_minutes"])
                    scnt = int(row["student_count"])
                    if dur <= 0:
                        report.add_error("EXAM", f"Exam {eid} has non-positive duration: {dur}m.")
                    if scnt < 0:
                        report.add_error("EXAM", f"Exam {eid} has negative student count: {scnt}.")
                    exams[eid] = {"duration": dur, "student_count": scnt}
                except (ValueError, KeyError) as e:
                    report.add_error("EXAM", f"Malformed row in exams.csv: {row} ({e})")
        return exams

    def _load_students(self, report: ValidationReport) -> Set[str]:
        path = os.path.join(self.processed_dir, "students.csv")
        students: Set[str] = set()
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                sid = row.get("student_id", "").strip()
                if not sid:
                    report.add_error("STUDENT", "Empty student_id found in students.csv.")
                if sid in students:
                    report.add_error("STUDENT", f"Duplicate student_id '{sid}' in students.csv.")
                students.add(sid)
        return students

    def _load_rooms(self, report: ValidationReport) -> Dict[int, Dict[str, Any]]:
        path = os.path.join(self.processed_dir, "rooms.csv")
        rooms: Dict[int, Dict[str, Any]] = {}
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    rid = int(row["room_id"])
                    cap = int(row["capacity"])
                    pen = int(row["penalty"])
                    if cap <= 0:
                        report.add_error("ROOM", f"Room {rid} has non-positive capacity: {cap}.")
                    if pen < 0:
                        report.add_error("ROOM", f"Room {rid} has negative penalty: {pen}.")
                    rooms[rid] = {"capacity": cap, "penalty": pen}
                except (ValueError, KeyError) as e:
                    report.add_error("ROOM", f"Malformed row in rooms.csv: {row} ({e})")
        return rooms

    def _load_time_slots(self, report: ValidationReport) -> Dict[int, Dict[str, Any]]:
        path = os.path.join(self.processed_dir, "time_slots.csv")
        slots: Dict[int, Dict[str, Any]] = {}
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    tid = int(row["time_slot_id"])
                    dur = int(row["duration_minutes"])
                    pen = int(row["penalty"])
                    if dur <= 0:
                        report.add_error("TIME_SLOT", f"TimeSlot {tid} has non-positive duration: {dur}m.")
                    if pen < 0:
                        report.add_error("TIME_SLOT", f"TimeSlot {tid} has negative penalty: {pen}.")
                    slots[tid] = {"duration": dur, "penalty": pen}
                except (ValueError, KeyError) as e:
                    report.add_error("TIME_SLOT", f"Malformed row in time_slots.csv: {row} ({e})")
        return slots

    def _load_academic_levels(self, report: ValidationReport) -> Dict[int, int]:
        path = os.path.join(self.supplemental_dir, "academic_levels.csv")
        levels: Dict[int, int] = {}
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    eid = int(row["exam_id"])
                    lvl = int(row["academic_level"])
                    if lvl <= 0:
                        report.add_error("ACADEMIC_LEVEL", f"Exam {eid} has non-positive academic level: {lvl}.")
                    levels[eid] = lvl
                except (ValueError, KeyError) as e:
                    report.add_error("ACADEMIC_LEVEL", f"Malformed row in academic_levels.csv: {row} ({e})")
        return levels

    def _load_proctors(self, report: ValidationReport) -> Dict[str, Dict[str, Any]]:
        path = os.path.join(self.supplemental_dir, "proctors.csv")
        proctors: Dict[str, Dict[str, Any]] = {}
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    pid = row["proctor_id"].strip()
                    max_e = int(row["max_exams"])
                    if max_e <= 0:
                        report.add_error("PROCTOR", f"Proctor '{pid}' has non-positive max_exams: {max_e}.")
                    proctors[pid] = {"max_exams": max_e}
                except (ValueError, KeyError) as e:
                    report.add_error("PROCTOR", f"Malformed row in proctors.csv: {row} ({e})")
        return proctors

    def _validate_enrollments(
        self, exams: Dict[int, Dict[str, Any]], students: Set[str], report: ValidationReport
    ) -> None:
        path = os.path.join(self.processed_dir, "enrollments.csv")
        actual_counts: Dict[int, int] = {eid: 0 for eid in exams}
        seen_pairs: Set[tuple] = set()

        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    eid = int(row["exam_id"])
                    sid = row["student_id"].strip()
                    if eid not in exams:
                        report.add_error("ENROLLMENT", f"Enrollment references non-existent exam_id: {eid}.")
                    if sid not in students:
                        report.add_error("ENROLLMENT", f"Enrollment references non-existent student_id: '{sid}'.")

                    pair = (eid, sid)
                    if pair in seen_pairs:
                        report.add_warning("ENROLLMENT", f"Duplicate enrollment pair: exam {eid}, student {sid}.")
                    seen_pairs.add(pair)

                    if eid in actual_counts:
                        actual_counts[eid] += 1
                except (ValueError, KeyError) as e:
                    report.add_error("ENROLLMENT", f"Malformed row in enrollments.csv: {row} ({e})")

        # Verify enrolled counts match cached student_count in exams.csv
        for eid, exp_info in exams.items():
            expected = exp_info["student_count"]
            actual = actual_counts.get(eid, 0)
            if expected != actual:
                report.add_error(
                    "ENROLLMENT",
                    f"Exam {eid} declared student_count ({expected}) != actual enrollment rows ({actual}).",
                )

    def _validate_academic_level_coverage(
        self, exams: Dict[int, Dict[str, Any]], academic_levels: Dict[int, int], report: ValidationReport
    ) -> None:
        exam_keys = set(exams.keys())
        level_keys = set(academic_levels.keys())

        missing_levels = exam_keys - level_keys
        extra_levels = level_keys - exam_keys

        if missing_levels:
            report.add_error(
                "ACADEMIC_LEVEL",
                f"{len(missing_levels)} exams lack an academic level assignment.",
                {"sample_missing": list(missing_levels)[:5]},
            )
        if extra_levels:
            report.add_error(
                "ACADEMIC_LEVEL",
                f"{len(extra_levels)} academic level rows reference non-existent exams.",
                {"sample_extra": list(extra_levels)[:5]},
            )

    def _validate_proctor_availability(
        self,
        proctors: Dict[str, Dict[str, Any]],
        time_slots: Dict[int, Dict[str, Any]],
        room_count: int,
        report: ValidationReport,
    ) -> None:
        path = os.path.join(self.supplemental_dir, "proctor_availability.csv")
        available_per_slot: Dict[int, int] = {tid: 0 for tid in time_slots}
        records_per_proctor: Dict[str, int] = {pid: 0 for pid in proctors}

        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    pid = row["proctor_id"].strip()
                    tid = int(row["time_slot_id"])
                    avail = int(row["available"])

                    if pid not in proctors:
                        report.add_error("PROCTOR_AVAIL", f"Availability references non-existent proctor: '{pid}'.")
                    if tid not in time_slots:
                        report.add_error("PROCTOR_AVAIL", f"Availability references non-existent time_slot_id: {tid}.")

                    if pid in records_per_proctor:
                        records_per_proctor[pid] += 1

                    if avail not in (0, 1):
                        report.add_error("PROCTOR_AVAIL", f"Invalid availability value '{avail}' (must be 0 or 1).")
                    elif avail == 1 and tid in available_per_slot:
                        available_per_slot[tid] += 1
                except (ValueError, KeyError) as e:
                    report.add_error("PROCTOR_AVAIL", f"Malformed row in proctor_availability.csv: {row} ({e})")

        # Invariant: Each slot must have >= room_count available proctors
        for tid, count in available_per_slot.items():
            if count < room_count:
                report.add_error(
                    "PROCTOR_AVAIL",
                    f"TimeSlot {tid} has only {count} available proctors, but {room_count} rooms exist. (HC6 Infeasible)",
                    {"time_slot_id": tid, "available_proctors": count, "required_rooms": room_count},
                )

        # Invariant: Every proctor has exactly 1 row per time slot
        expected_slots = len(time_slots)
        for pid, count in records_per_proctor.items():
            if count != expected_slots:
                report.add_error(
                    "PROCTOR_AVAIL",
                    f"Proctor '{pid}' has {count} availability rows, expected {expected_slots}.",
                )

    def _validate_benchmark_constraints(
        self, exams: Dict[int, Dict[str, Any]], report: ValidationReport
    ) -> None:
        path = os.path.join(self.processed_dir, "benchmark_constraints.csv")
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    cid = row["constraint_id"]
                    ctype = row["constraint_type"]
                    ea = int(row["exam_a_id"])
                    eb_str = row["exam_b_id"].strip()
                    eb = int(eb_str) if eb_str else None

                    if ea not in exams:
                        report.add_error("CONSTRAINT", f"Constraint {cid} references non-existent exam_a: {ea}.")
                    if eb is not None:
                        if eb not in exams:
                            report.add_error("CONSTRAINT", f"Constraint {cid} references non-existent exam_b: {eb}.")
                        if ea == eb:
                            report.add_error("CONSTRAINT", f"Constraint {cid} is self-reflexive ({ea} vs {eb}).")
                except (ValueError, KeyError) as e:
                    report.add_error("CONSTRAINT", f"Malformed row in benchmark_constraints.csv: {row} ({e})")

    def _validate_feasibility_invariants(
        self,
        exams: Dict[int, Dict[str, Any]],
        rooms: Dict[int, Dict[str, Any]],
        time_slots: Dict[int, Dict[str, Any]],
        proctors: Dict[str, Dict[str, Any]],
        report: ValidationReport,
    ) -> None:
        if not rooms or not time_slots:
            return

        max_cap = max(r["capacity"] for r in rooms.values())
        max_dur = max(t["duration"] for t in time_slots.values())

        for eid, exp in exams.items():
            if exp["student_count"] > max_cap:
                report.add_error(
                    "FEASIBILITY",
                    f"Exam {eid} has {exp['student_count']} students, exceeds max room capacity {max_cap}.",
                )
            if exp["duration"] > max_dur:
                report.add_error(
                    "FEASIBILITY",
                    f"Exam {eid} duration ({exp['duration']}m) exceeds max slot duration {max_dur}m.",
                )

        # Check total proctor duty capacity
        total_proctor_capacity = sum(p["max_exams"] for p in proctors.values())
        total_exams = len(exams)
        if total_proctor_capacity < total_exams:
            report.add_error(
                "FEASIBILITY",
                f"Total proctor duty capacity ({total_proctor_capacity}) < total exams ({total_exams}). Scheduling impossible.",
            )
