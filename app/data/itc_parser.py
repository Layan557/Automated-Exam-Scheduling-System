"""Robust Object-Oriented ITC 2007 Examination Benchmark Parser.

Transforms raw .exam flat-files into strongly typed, domain-neutral data structures.
Does not couple to database or UI frameworks.

University of Hail — Graduation Project
Automated Exam Scheduling System Using Constraint-Based Algorithm
"""

from dataclasses import dataclass, field
import os
import re
from typing import Dict, List, Optional, Set, Tuple


class ITCParseError(Exception):
    """Raised when an ITC 2007 benchmark file has syntactic or structural errors."""
    pass


@dataclass(frozen=True)
class ParsedExam:
    """Represents a single examination parsed from the benchmark file."""
    exam_id: int
    duration: int
    student_ids: List[str]
    student_count: int


@dataclass(frozen=True)
class ParsedPeriod:
    """Represents a discrete examination period/time-slot."""
    period_id: int
    date: str  # Original DD:MM:YYYY
    start_time: str  # Original HH:MM:SS
    duration: int
    penalty: int


@dataclass(frozen=True)
class ParsedRoom:
    """Represents an examination venue and its seating capacity."""
    room_id: int
    capacity: int
    penalty: int


@dataclass(frozen=True)
class ParsedConstraint:
    """Represents an institutional or hard benchmark constraint."""
    constraint_type: str  # AFTER, EXAM_COINCIDENCE, EXCLUSION, ROOM_EXCLUSIVE
    exam_a_id: int
    exam_b_id: Optional[int] = None
    param: Optional[str] = None
    raw_line: str = ""


@dataclass(frozen=True)
class ParsedWeightings:
    """Represents benchmark soft constraint institutional penalty weights."""
    two_in_a_row: int = 0
    two_in_a_day: int = 0
    period_spread: int = 0
    non_mixed_durations: int = 0
    front_load: Optional[Tuple[int, int, int]] = None  # (largest_exams, last_periods, weight)
    raw_weightings: Dict[str, str] = field(default_factory=dict)


@dataclass
class ParsedDataset:
    """Complete in-memory structured representation of an ITC 2007 benchmark instance."""
    file_name: str
    file_path: str
    file_size_bytes: int
    exams: List[ParsedExam]
    periods: List[ParsedPeriod]
    rooms: List[ParsedRoom]
    period_constraints: List[ParsedConstraint]
    room_constraints: List[ParsedConstraint]
    institutional_weightings: ParsedWeightings

    @property
    def exam_count(self) -> int:
        return len(self.exams)

    @property
    def period_count(self) -> int:
        return len(self.periods)

    @property
    def room_count(self) -> int:
        return len(self.rooms)

    @property
    def unique_students(self) -> Set[str]:
        students: Set[str] = set()
        for exam in self.exams:
            students.update(exam.student_ids)
        return students

    @property
    def total_enrollments(self) -> int:
        return sum(exam.student_count for exam in self.exams)

    @property
    def exams_by_id(self) -> Dict[int, ParsedExam]:
        return {e.exam_id: e for e in self.exams}

    @property
    def periods_by_id(self) -> Dict[int, ParsedPeriod]:
        return {p.period_id: p for p in self.periods}

    @property
    def rooms_by_id(self) -> Dict[int, ParsedRoom]:
        return {r.room_id: r for r in self.rooms}


class ITCParser:
    """Parser that reads and parses ITC 2007 .exam files into ParsedDataset objects."""

    def __init__(self, strict: bool = True) -> None:
        """Initialize parser.
        
        Args:
            strict: If True, raises exceptions when declared header counts do not match line counts.
        """
        self.strict = strict

    def parse_file(self, file_path: str) -> ParsedDataset:
        """Parse an ITC 2007 .exam file.
        
        Args:
            file_path: Path to the .exam file.
            
        Returns:
            Fully populated ParsedDataset object.
            
        Raises:
            FileNotFoundError: If the file does not exist.
            ITCParseError: If the file is malformed.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Benchmark file not found: {file_path}")

        lines = self._read_lines(file_path)
        sections = self._partition_sections(lines)

        file_size_bytes = os.path.getsize(file_path)
        file_name = os.path.basename(file_path)

        exams = self._parse_exams(sections)
        periods = self._parse_periods(sections)
        rooms = self._parse_rooms(sections)
        period_constraints = self._parse_period_constraints(sections)
        room_constraints = self._parse_room_constraints(sections)
        weightings = self._parse_weightings(sections)

        return ParsedDataset(
            file_name=file_name,
            file_path=os.path.abspath(file_path),
            file_size_bytes=file_size_bytes,
            exams=exams,
            periods=periods,
            rooms=rooms,
            period_constraints=period_constraints,
            room_constraints=room_constraints,
            institutional_weightings=weightings,
        )

    def _read_lines(self, file_path: str) -> List[str]:
        """Read and strip non-empty lines from file, handling encoding fallbacks."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                lines = [line.strip() for line in f]
                return [l for l in lines if l]
        except UnicodeDecodeError:
            with open(file_path, "r", encoding="latin-1") as f:
                lines = [line.strip() for line in f]
                return [l for l in lines if l]
        except Exception as e:
            raise ITCParseError(f"Failed to read file '{file_path}': {e}") from e

    def _partition_sections(self, lines: List[str]) -> Dict[str, List[str]]:
        """Partition lines by bracketed section headers."""
        sections: Dict[str, List[str]] = {}
        current_header: Optional[str] = None

        for line in lines:
            if line.startswith("[") and line.endswith("]"):
                current_header = line
                sections[current_header] = []
            elif current_header is not None:
                sections[current_header].append(line)

        if not sections:
            raise ITCParseError("File does not contain any valid bracketed sections [SectionName].")

        return sections

    def _get_section(self, sections: Dict[str, List[str]], prefix: str) -> Tuple[str, List[str]]:
        """Retrieve a section by prefix, e.g. '[Exams:'."""
        for header, lines in sections.items():
            if header.startswith(prefix):
                return header, lines
        raise ITCParseError(f"Missing required section starting with '{prefix}'.")

    def _parse_exams(self, sections: Dict[str, List[str]]) -> List[ParsedExam]:
        """Parse the [Exams:<count>] section."""
        header, lines = self._get_section(sections, "[Exams:")
        count_match = re.search(r"\[Exams:(\d+)\]", header)
        if count_match:
            declared_count = int(count_match.group(1))
            if self.strict and declared_count != len(lines):
                raise ITCParseError(
                    f"Exams count mismatch: Header declared {declared_count}, but found {len(lines)} lines."
                )

        exams: List[ParsedExam] = []
        for idx, line in enumerate(lines):
            tokens = [t.strip() for t in line.split(",") if t.strip()]
            if not tokens:
                raise ITCParseError(f"Malformed exam at index {idx}: line is empty.")
            try:
                duration = int(tokens[0])
            except ValueError as e:
                raise ITCParseError(f"Non-integer duration '{tokens[0]}' at exam index {idx}.") from e

            student_ids = tokens[1:]
            exams.append(
                ParsedExam(
                    exam_id=idx,
                    duration=duration,
                    student_ids=student_ids,
                    student_count=len(student_ids),
                )
            )
        return exams

    def _parse_periods(self, sections: Dict[str, List[str]]) -> List[ParsedPeriod]:
        """Parse the [Periods:<count>] section."""
        header, lines = self._get_section(sections, "[Periods:")
        count_match = re.search(r"\[Periods:(\d+)\]", header)
        if count_match:
            declared_count = int(count_match.group(1))
            if self.strict and declared_count != len(lines):
                raise ITCParseError(
                    f"Periods count mismatch: Header declared {declared_count}, but found {len(lines)} lines."
                )

        periods: List[ParsedPeriod] = []
        for idx, line in enumerate(lines):
            tokens = [t.strip() for t in line.split(",") if t.strip()]
            if len(tokens) < 4:
                raise ITCParseError(
                    f"Malformed period at index {idx}: expected 4 fields (date, time, duration, penalty), got {len(tokens)}."
                )
            date_str, time_str, dur_str, pen_str = tokens[0], tokens[1], tokens[2], tokens[3]
            try:
                duration = int(dur_str)
                penalty = int(pen_str)
            except ValueError as e:
                raise ITCParseError(f"Non-integer period numbers at period index {idx}: {e}") from e

            periods.append(
                ParsedPeriod(
                    period_id=idx,
                    date=date_str,
                    start_time=time_str,
                    duration=duration,
                    penalty=penalty,
                )
            )
        return periods

    def _parse_rooms(self, sections: Dict[str, List[str]]) -> List[ParsedRoom]:
        """Parse the [Rooms:<count>] section."""
        header, lines = self._get_section(sections, "[Rooms:")
        count_match = re.search(r"\[Rooms:(\d+)\]", header)
        if count_match:
            declared_count = int(count_match.group(1))
            if self.strict and declared_count != len(lines):
                raise ITCParseError(
                    f"Rooms count mismatch: Header declared {declared_count}, but found {len(lines)} lines."
                )

        rooms: List[ParsedRoom] = []
        for idx, line in enumerate(lines):
            tokens = [t.strip() for t in line.split(",") if t.strip()]
            if len(tokens) < 2:
                raise ITCParseError(
                    f"Malformed room at index {idx}: expected 2 fields (capacity, penalty), got {len(tokens)}."
                )
            try:
                capacity = int(tokens[0])
                penalty = int(tokens[1])
            except ValueError as e:
                raise ITCParseError(f"Non-integer room numbers at room index {idx}: {e}") from e

            rooms.append(
                ParsedRoom(
                    room_id=idx,
                    capacity=capacity,
                    penalty=penalty,
                )
            )
        return rooms

    def _parse_period_constraints(self, sections: Dict[str, List[str]]) -> List[ParsedConstraint]:
        """Parse the [PeriodHardConstraints] section."""
        lines = sections.get("[PeriodHardConstraints]", [])
        constraints: List[ParsedConstraint] = []

        for idx, line in enumerate(lines):
            tokens = [t.strip() for t in line.split(",") if t.strip()]
            if len(tokens) < 3:
                raise ITCParseError(
                    f"Malformed period constraint at line {idx}: '{line}'. Expected '<exam1>, <TYPE>, <exam2>'."
                )
            try:
                exam_a = int(tokens[0])
                ctype = tokens[1]
                exam_b = int(tokens[2])
            except ValueError as e:
                raise ITCParseError(f"Non-integer exam ID in constraint at line {idx}: {e}") from e

            constraints.append(
                ParsedConstraint(
                    constraint_type=ctype,
                    exam_a_id=exam_a,
                    exam_b_id=exam_b,
                    raw_line=line,
                )
            )
        return constraints

    def _parse_room_constraints(self, sections: Dict[str, List[str]]) -> List[ParsedConstraint]:
        """Parse the [RoomHardConstraints] section."""
        lines = sections.get("[RoomHardConstraints]", [])
        constraints: List[ParsedConstraint] = []

        for idx, line in enumerate(lines):
            tokens = [t.strip() for t in line.split(",") if t.strip()]
            if len(tokens) < 2:
                raise ITCParseError(
                    f"Malformed room constraint at line {idx}: '{line}'. Expected '<exam>, <TYPE>'."
                )
            try:
                exam_a = int(tokens[0])
                ctype = tokens[1]
            except ValueError as e:
                raise ITCParseError(f"Non-integer exam ID in room constraint at line {idx}: {e}") from e

            constraints.append(
                ParsedConstraint(
                    constraint_type=ctype,
                    exam_a_id=exam_a,
                    raw_line=line,
                )
            )
        return constraints

    def _parse_weightings(self, sections: Dict[str, List[str]]) -> ParsedWeightings:
        """Parse the [InstitutionalWeightings] section."""
        lines = sections.get("[InstitutionalWeightings]", [])
        raw: Dict[str, str] = {}
        two_in_a_row = 0
        two_in_a_day = 0
        period_spread = 0
        non_mixed = 0
        front_load: Optional[Tuple[int, int, int]] = None

        for line in lines:
            tokens = [t.strip() for t in line.split(",") if t.strip()]
            if not tokens:
                continue
            name = tokens[0].upper()
            raw[name] = ", ".join(tokens[1:])
            try:
                if name == "TWOINAROW" and len(tokens) >= 2:
                    two_in_a_row = int(tokens[1])
                elif name == "TWOINADAY" and len(tokens) >= 2:
                    two_in_a_day = int(tokens[1])
                elif name == "PERIODSPREAD" and len(tokens) >= 2:
                    period_spread = int(tokens[1])
                elif name == "NONMIXEDDURATIONS" and len(tokens) >= 2:
                    non_mixed = int(tokens[1])
                elif name == "FRONTLOAD" and len(tokens) >= 4:
                    front_load = (int(tokens[1]), int(tokens[2]), int(tokens[3]))
            except ValueError as e:
                raise ITCParseError(f"Non-integer institutional weighting parameter in line '{line}': {e}") from e

        return ParsedWeightings(
            two_in_a_row=two_in_a_row,
            two_in_a_day=two_in_a_day,
            period_spread=period_spread,
            non_mixed_durations=non_mixed,
            front_load=front_load,
            raw_weightings=raw,
        )
