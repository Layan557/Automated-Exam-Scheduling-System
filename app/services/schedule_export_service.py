"""
Schedule Export Service
=======================
University of Hail — Automated Exam Scheduling System
Week 9 Implementation

Generates clean, standardized, comma-separated values (CSV) exports of generated schedules
and schedule generation run histories. Supports both string serialization and direct file exports.
"""

import csv
import io
from pathlib import Path
from typing import List, Union

from app.scheduling.presentation import (
    ScheduleAssignmentPresentationDTO,
    ScheduleRunSummaryDTO,
)
from app.utils.logger import get_logger

logger = get_logger("app.services.schedule_export_service")


class ScheduleExportService:
    """Service handling structured CSV export for timetable assignments and schedule runs."""

    CSV_HEADERS = [
        "exam_id",
        "course_code",
        "course_title",
        "academic_level",
        "exam_date",
        "start_time",
        "duration",
        "room",
        "room_capacity",
        "student_count",
        "proctor",
    ]

    SUMMARY_HEADERS = [
        "id",
        "name",
        "academic_year",
        "term",
        "status",
        "objective_score",
        "wall_time_seconds",
        "conflict_count",
        "assignment_count",
        "created_at",
        "is_valid",
        "optimization_enabled",
        "notes",
    ]

    @classmethod
    def export_assignments_to_csv_string(
        cls, assignments: List[ScheduleAssignmentPresentationDTO]
    ) -> str:
        """
        Serializes a list of schedule assignments into a standard CSV formatted string.
        """
        output = io.StringIO()
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(cls.CSV_HEADERS)

        for a in assignments:
            writer.writerow([
                a.exam_id,
                a.course_code,
                a.course_title,
                a.academic_level_code,
                a.date_str,
                a.start_time_str,
                a.duration_minutes,
                a.room_code,
                a.room_capacity,
                a.student_count,
                a.proctor_display,
            ])

        return output.getvalue()

    @classmethod
    def export_assignments_to_csv_file(
        cls,
        assignments: List[ScheduleAssignmentPresentationDTO],
        file_path: Union[str, Path],
    ) -> Path:
        """
        Writes schedule assignments to a CSV file on disk. Creates parent directories if needed.
        """
        path = Path(file_path).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)

        content = cls.export_assignments_to_csv_string(assignments)
        path.write_text(content, encoding="utf-8")
        logger.info("Exported %d schedule assignments to CSV: %s", len(assignments), path)
        return path

    @classmethod
    def export_runs_summary_to_csv_string(
        cls, runs: List[ScheduleRunSummaryDTO]
    ) -> str:
        """
        Serializes a list of schedule run summaries into a CSV formatted string.
        """
        output = io.StringIO()
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(cls.SUMMARY_HEADERS)

        for r in runs:
            writer.writerow([
                r.id,
                r.name,
                r.academic_year,
                r.term,
                r.status,
                r.objective_score if r.objective_score is not None else "",
                f"{r.wall_time_seconds:.4f}",
                r.conflict_count,
                r.assignment_count,
                r.created_at,
                r.is_valid,
                r.optimization_enabled,
                r.notes or "",
            ])

        return output.getvalue()

