"""Validation routines for raw and parsed ITC 2007 benchmark data.

Performs rigorous semantic integrity checks:
- Positive exam durations
- Positive room capacities and non-negative penalties
- Valid period dates, times, durations, and penalties
- Non-empty student identifiers
- Valid constraint references (foreign keys to exam IDs)
- Non-reflexive constraint relationships (e.g., no exam AFTER itself)
- Spatial feasibility (largest exam cohort <= maximum room capacity)

University of Hail — Graduation Project
Automated Exam Scheduling System Using Constraint-Based Algorithm
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
from app.data.itc_parser import ParsedDataset, ParsedExam, ParsedPeriod, ParsedRoom


class ValidationError(Exception):
    """Raised when dataset semantic validation fails."""
    pass


@dataclass(frozen=True)
class ValidationIssue:
    """Individual data validation failure or warning."""
    severity: str  # 'ERROR' or 'WARNING'
    category: str  # 'EXAM', 'PERIOD', 'ROOM', 'CONSTRAINT', 'FEASIBILITY'
    message: str
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ValidationReport:
    """Consolidated validation report with all detected issues."""
    target_name: str
    is_valid: bool
    errors: List[ValidationIssue] = field(default_factory=list)
    warnings: List[ValidationIssue] = field(default_factory=list)

    @property
    def total_errors(self) -> int:
        return len(self.errors)

    @property
    def total_warnings(self) -> int:
        return len(self.warnings)

    def add_error(self, category: str, message: str, context: Optional[Dict[str, Any]] = None) -> None:
        self.errors.append(
            ValidationIssue(
                severity="ERROR",
                category=category,
                message=message,
                context=context or {},
            )
        )
        self.is_valid = False

    def add_warning(self, category: str, message: str, context: Optional[Dict[str, Any]] = None) -> None:
        self.warnings.append(
            ValidationIssue(
                severity="WARNING",
                category=category,
                message=message,
                context=context or {},
            )
        )

    def summary(self) -> str:
        status = "PASSED" if self.is_valid else "FAILED"
        lines = [
            f"Validation Report for: {self.target_name}",
            f"Status: {status} (Errors: {self.total_errors}, Warnings: {self.total_warnings})",
        ]
        if self.errors:
            lines.append("Errors:")
            for err in self.errors:
                lines.append(f"  [ERROR][{err.category}] {err.message} (Context: {err.context})")
        if self.warnings:
            lines.append("Warnings:")
            for w in self.warnings:
                lines.append(f"  [WARNING][{w.category}] {w.message} (Context: {w.context})")
        return "\n".join(lines)


class RawDataValidator:
    """Validates raw parsed benchmark instances."""

    def validate(self, dataset: ParsedDataset, raise_on_error: bool = False) -> ValidationReport:
        """Validate all entities in a ParsedDataset.
        
        Args:
            dataset: Parsed in-memory benchmark instance.
            raise_on_error: If True, raises ValidationError upon first or critical failure.
            
        Returns:
            ValidationReport with full diagnostic details.
        """
        report = ValidationReport(target_name=dataset.file_name, is_valid=True)

        self._validate_exams(dataset, report)
        self._validate_periods(dataset, report)
        self._validate_rooms(dataset, report)
        self._validate_constraints(dataset, report)
        self._validate_feasibility_bounds(dataset, report)

        if raise_on_error and not report.is_valid:
            error_details = "\n".join(f"- {e.category}: {e.message}" for e in report.errors)
            raise ValidationError(
                f"Validation failed for dataset '{dataset.file_name}' with {report.total_errors} errors:\n{error_details}"
            )

        return report

    def _validate_exams(self, dataset: ParsedDataset, report: ValidationReport) -> None:
        """Validate exam duration, student identifiers, and duplicate IDs."""
        seen_exam_ids = set()
        for exam in dataset.exams:
            if exam.exam_id in seen_exam_ids:
                report.add_error("EXAM", f"Duplicate exam ID: {exam.exam_id}", {"exam_id": exam.exam_id})
            seen_exam_ids.add(exam.exam_id)

            if exam.duration <= 0:
                report.add_error(
                    "EXAM",
                    f"Exam {exam.exam_id} has non-positive duration: {exam.duration} minutes.",
                    {"exam_id": exam.exam_id, "duration": exam.duration},
                )

            # Validate students
            seen_students_in_exam = set()
            for s_id in exam.student_ids:
                if not s_id or not str(s_id).strip():
                    report.add_error(
                        "EXAM",
                        f"Exam {exam.exam_id} contains an empty or whitespace student ID.",
                        {"exam_id": exam.exam_id},
                    )
                if s_id in seen_students_in_exam:
                    report.add_warning(
                        "EXAM",
                        f"Exam {exam.exam_id} contains duplicate student ID {s_id}.",
                        {"exam_id": exam.exam_id, "student_id": s_id},
                    )
                seen_students_in_exam.add(s_id)

    def _validate_periods(self, dataset: ParsedDataset, report: ValidationReport) -> None:
        """Validate period dates, times, durations, and penalties."""
        seen_period_ids = set()
        for period in dataset.periods:
            if period.period_id in seen_period_ids:
                report.add_error("PERIOD", f"Duplicate period ID: {period.period_id}", {"period_id": period.period_id})
            seen_period_ids.add(period.period_id)

            if period.duration <= 0:
                report.add_error(
                    "PERIOD",
                    f"Period {period.period_id} has non-positive duration: {period.duration} min.",
                    {"period_id": period.period_id, "duration": period.duration},
                )

            if period.penalty < 0:
                report.add_error(
                    "PERIOD",
                    f"Period {period.period_id} has negative penalty: {period.penalty}.",
                    {"period_id": period.period_id, "penalty": period.penalty},
                )

            # Date format validation DD:MM:YYYY
            try:
                datetime.strptime(period.date, "%d:%m:%Y")
            except ValueError:
                report.add_error(
                    "PERIOD",
                    f"Period {period.period_id} has invalid date format: '{period.date}'. Expected DD:MM:YYYY.",
                    {"period_id": period.period_id, "date": period.date},
                )

            # Time format validation HH:MM:SS
            try:
                datetime.strptime(period.start_time, "%H:%M:%S")
            except ValueError:
                report.add_error(
                    "PERIOD",
                    f"Period {period.period_id} has invalid time format: '{period.start_time}'. Expected HH:MM:SS.",
                    {"period_id": period.period_id, "start_time": period.start_time},
                )

    def _validate_rooms(self, dataset: ParsedDataset, report: ValidationReport) -> None:
        """Validate room capacity and penalties."""
        seen_room_ids = set()
        for room in dataset.rooms:
            if room.room_id in seen_room_ids:
                report.add_error("ROOM", f"Duplicate room ID: {room.room_id}", {"room_id": room.room_id})
            seen_room_ids.add(room.room_id)

            if room.capacity <= 0:
                report.add_error(
                    "ROOM",
                    f"Room {room.room_id} has non-positive capacity: {room.capacity}.",
                    {"room_id": room.room_id, "capacity": room.capacity},
                )

            if room.penalty < 0:
                report.add_error(
                    "ROOM",
                    f"Room {room.room_id} has negative penalty: {room.penalty}.",
                    {"room_id": room.room_id, "penalty": room.penalty},
                )

    def _validate_constraints(self, dataset: ParsedDataset, report: ValidationReport) -> None:
        """Validate institutional constraint foreign keys and logical relationships."""
        valid_exam_ids = set(dataset.exams_by_id.keys())
        valid_types = {"AFTER", "EXAM_COINCIDENCE", "EXCLUSION", "ROOM_EXCLUSIVE"}

        for idx, c in enumerate(dataset.period_constraints):
            if c.constraint_type not in valid_types:
                report.add_error(
                    "CONSTRAINT",
                    f"Unknown period constraint type '{c.constraint_type}'.",
                    {"constraint_index": idx, "type": c.constraint_type},
                )

            if c.exam_a_id not in valid_exam_ids:
                report.add_error(
                    "CONSTRAINT",
                    f"Period constraint references non-existent exam_a_id: {c.exam_a_id}.",
                    {"constraint_index": idx, "exam_a_id": c.exam_a_id},
                )

            if c.exam_b_id is not None:
                if c.exam_b_id not in valid_exam_ids:
                    report.add_error(
                        "CONSTRAINT",
                        f"Period constraint references non-existent exam_b_id: {c.exam_b_id}.",
                        {"constraint_index": idx, "exam_b_id": c.exam_b_id},
                    )
                if c.exam_a_id == c.exam_b_id:
                    report.add_error(
                        "CONSTRAINT",
                        f"Reflexive constraint: Exam {c.exam_a_id} constrained with itself under {c.constraint_type}.",
                        {"constraint_index": idx, "exam_id": c.exam_a_id, "type": c.constraint_type},
                    )

        for idx, c in enumerate(dataset.room_constraints):
            if c.exam_a_id not in valid_exam_ids:
                report.add_error(
                    "CONSTRAINT",
                    f"Room constraint references non-existent exam_a_id: {c.exam_a_id}.",
                    {"constraint_index": idx, "exam_a_id": c.exam_a_id},
                )

    def _validate_feasibility_bounds(self, dataset: ParsedDataset, report: ValidationReport) -> None:
        """Validate high-level feasibility bounds (pigeonhole and capacity checks)."""
        if not dataset.rooms:
            report.add_error("FEASIBILITY", "Dataset defines zero rooms.", {})
            return
        if not dataset.periods:
            report.add_error("FEASIBILITY", "Dataset defines zero periods.", {})
            return

        max_room_capacity = max(r.capacity for r in dataset.rooms)
        max_period_duration = max(p.duration for p in dataset.periods)

        for exam in dataset.exams:
            # Check capacity feasibility (HC4 upper bound)
            if exam.student_count > max_room_capacity:
                report.add_error(
                    "FEASIBILITY",
                    f"Exam {exam.exam_id} has {exam.student_count} students, but largest room capacity is only {max_room_capacity}. (HC4 Infeasible)",
                    {"exam_id": exam.exam_id, "student_count": exam.student_count, "max_room_capacity": max_room_capacity},
                )

            # Check duration feasibility (HC5 upper bound)
            if exam.duration > max_period_duration:
                report.add_error(
                    "FEASIBILITY",
                    f"Exam {exam.exam_id} duration ({exam.duration}m) exceeds longest period duration ({max_period_duration}m). (HC5 Infeasible)",
                    {"exam_id": exam.exam_id, "duration": exam.duration, "max_period_duration": max_period_duration},
                )
