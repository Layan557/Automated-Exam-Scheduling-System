"""Data transformation layer.

Transforms parsed ITC 2007 benchmark data into canonical, normalized CSV/JSON
relational structures for database ingestion and solver consumption.

University of Hail — Graduation Project
Automated Exam Scheduling System Using Constraint-Based Algorithm
"""

import csv
from datetime import datetime, timezone
import json
import os
from typing import Any, Dict
from app.data.itc_parser import ParsedDataset


class DataTransformer:
    """Transforms a ParsedDataset into canonical relational CSV and JSON artifacts."""

    def __init__(self, output_dir: str = "data/processed") -> None:
        self.output_dir = output_dir

    def transform_and_save(self, dataset: ParsedDataset) -> Dict[str, str]:
        """Convert dataset into canonical relational CSV files and metadata.
        
        Args:
            dataset: Fully parsed and validated ITC benchmark instance.
            
        Returns:
            Dictionary mapping entity names to created file paths.
        """
        os.makedirs(self.output_dir, exist_ok=True)

        created_files: Dict[str, str] = {}
        created_files["exams"] = self._export_exams(dataset)
        created_files["students"] = self._export_students(dataset)
        created_files["enrollments"] = self._export_enrollments(dataset)
        created_files["rooms"] = self._export_rooms(dataset)
        created_files["time_slots"] = self._export_time_slots(dataset)
        created_files["benchmark_constraints"] = self._export_constraints(dataset)
        created_files["metadata"] = self._export_metadata(dataset, created_files)

        return created_files

    def _export_exams(self, dataset: ParsedDataset) -> str:
        out_path = os.path.join(self.output_dir, "exams.csv")
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["exam_id", "course_code", "title", "duration_minutes", "student_count"])
            for exam in dataset.exams:
                # Generate clean course code and title
                code = f"CRS-{exam.exam_id:03d}"
                title = f"Course {exam.exam_id} Examination"
                writer.writerow([exam.exam_id, code, title, exam.duration, exam.student_count])
        return out_path

    def _export_students(self, dataset: ParsedDataset) -> str:
        out_path = os.path.join(self.output_dir, "students.csv")
        # Sort student IDs numerically if possible, else alphabetically
        students = sorted(list(dataset.unique_students), key=lambda x: (int(x) if x.isdigit() else 0, x))
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["student_id", "student_number", "student_name"])
            for s in students:
                s_num = f"STU-{s}"
                s_name = f"Student {s}"
                writer.writerow([s, s_num, s_name])
        return out_path

    def _export_enrollments(self, dataset: ParsedDataset) -> str:
        out_path = os.path.join(self.output_dir, "enrollments.csv")
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["enrollment_id", "exam_id", "student_id"])
            eid = 0
            for exam in dataset.exams:
                for s_id in exam.student_ids:
                    writer.writerow([eid, exam.exam_id, s_id])
                    eid += 1
        return out_path

    def _export_rooms(self, dataset: ParsedDataset) -> str:
        out_path = os.path.join(self.output_dir, "rooms.csv")
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["room_id", "room_code", "capacity", "penalty"])
            for room in dataset.rooms:
                room_code = f"HALL-{room.room_id:02d}"
                writer.writerow([room.room_id, room_code, room.capacity, room.penalty])
        return out_path

    def _export_time_slots(self, dataset: ParsedDataset) -> str:
        out_path = os.path.join(self.output_dir, "time_slots.csv")
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["time_slot_id", "exam_date", "start_time", "duration_minutes", "penalty"])
            for p in dataset.periods:
                # Convert DD:MM:YYYY to YYYY-MM-DD
                try:
                    dt = datetime.strptime(p.date, "%d:%m:%Y")
                    iso_date = dt.strftime("%Y-%m-%d")
                except ValueError:
                    iso_date = p.date

                writer.writerow([p.period_id, iso_date, p.start_time, p.duration, p.penalty])
        return out_path

    def _export_constraints(self, dataset: ParsedDataset) -> str:
        out_path = os.path.join(self.output_dir, "benchmark_constraints.csv")
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["constraint_id", "constraint_type", "exam_a_id", "exam_b_id", "raw_line"])
            cid = 0
            for c in dataset.period_constraints:
                writer.writerow([cid, c.constraint_type, c.exam_a_id, c.exam_b_id, c.raw_line])
                cid += 1
            for c in dataset.room_constraints:
                writer.writerow([cid, c.constraint_type, c.exam_a_id, "", c.raw_line])
                cid += 1
        return out_path

    def _export_metadata(self, dataset: ParsedDataset, file_map: Dict[str, str]) -> str:
        out_path = os.path.join(self.output_dir, "metadata.json")
        meta: Dict[str, Any] = {
            "source_benchmark_file": dataset.file_name,
            "source_file_path": dataset.file_path,
            "source_file_size_bytes": dataset.file_size_bytes,
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "summary_statistics": {
                "exam_count": dataset.exam_count,
                "student_count": len(dataset.unique_students),
                "enrollment_count": dataset.total_enrollments,
                "period_count": dataset.period_count,
                "room_count": dataset.room_count,
                "total_seating_capacity": sum(r.capacity for r in dataset.rooms),
                "period_hard_constraints": len(dataset.period_constraints),
                "room_hard_constraints": len(dataset.room_constraints),
                "institutional_weights": {
                    "two_in_a_row": dataset.institutional_weightings.two_in_a_row,
                    "two_in_a_day": dataset.institutional_weightings.two_in_a_day,
                    "period_spread": dataset.institutional_weightings.period_spread,
                    "non_mixed_durations": dataset.institutional_weightings.non_mixed_durations,
                    "front_load": dataset.institutional_weightings.front_load,
                },
            },
            "exported_files": {k: os.path.basename(v) for k, v in file_map.items()},
        }
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
        return out_path
