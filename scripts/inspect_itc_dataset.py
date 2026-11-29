"""ITC 2007 Examination Timetabling Dataset Inspection Utility.

This script parses and analyzes raw ITC 2007 (.exam) benchmark files.
It operates in strict read-only mode, computing summary statistics
without modifying source files.

University of Hail — Graduation Project
Automated Exam Scheduling System Using Constraint-Based Algorithm
"""

import argparse
import os
import re
import sys
from typing import Any, Dict, List, Set, Tuple


class DatasetParseError(Exception):
    """Raised when an ITC 2007 dataset file is malformed or missing required sections."""
    pass


def load_file(file_path: str) -> List[str]:
    """Read an ITC 2007 benchmark file and return non-empty stripped lines.
    
    Args:
        file_path: Absolute or relative path to the .exam file.
        
    Returns:
        List of non-empty stripped text lines.
        
    Raises:
        FileNotFoundError: If the specified file does not exist.
        DatasetParseError: If the file cannot be read.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Dataset file not found: {file_path}")
        
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f]
            return [line for line in lines if line]
    except UnicodeDecodeError:
        # Fallback to latin-1 if utf-8 fails
        with open(file_path, "r", encoding="latin-1") as f:
            lines = [line.strip() for line in f]
            return [line for line in lines if line]
    except Exception as e:
        raise DatasetParseError(f"Error reading dataset file '{file_path}': {e}") from e


def parse_sections(lines: List[str]) -> Dict[str, List[str]]:
    """Partition lines into named sections based on bracket headers [SectionName].
    
    Args:
        lines: List of non-empty stripped lines.
        
    Returns:
        Dictionary mapping section header string (e.g., '[Exams:607]') to its list of content lines.
        
    Raises:
        DatasetParseError: If no bracket sections are found.
    """
    sections: Dict[str, List[str]] = {}
    current_section: str | None = None
    
    for line in lines:
        if line.startswith("[") and line.endswith("]"):
            current_section = line
            sections[current_section] = []
        elif current_section is not None:
            sections[current_section].append(line)
            
    if not sections:
        raise DatasetParseError("No valid bracketed sections found in dataset file.")
        
    return sections


def find_section(sections: Dict[str, List[str]], prefix: str) -> Tuple[str, List[str]]:
    """Find a section by its prefix (e.g. '[Exams:' or '[Periods:').
    
    Args:
        sections: Dictionary of parsed sections.
        prefix: Header prefix to search for.
        
    Returns:
        Tuple of (full_header_name, list_of_lines).
        
    Raises:
        DatasetParseError: If no section matches the prefix.
    """
    for header, lines in sections.items():
        if header.startswith(prefix):
            return header, lines
    raise DatasetParseError(f"Required section matching prefix '{prefix}' was not found.")


def summarize_exams(sections: Dict[str, List[str]]) -> Dict[str, Any]:
    """Parse [Exams:<count>] section and calculate exam and student statistics.
    
    Format per line: <duration_minutes>, <student_id_1>, <student_id_2>, ...
    """
    header, lines = find_section(sections, "[Exams:")
    
    # Extract declared count
    match = re.search(r"\[Exams:(\d+)\]", header)
    declared_count = int(match.group(1)) if match else None
    actual_count = len(lines)
    
    if declared_count is not None and declared_count != actual_count:
        print(f"WARNING: Declared exams count ({declared_count}) != actual line count ({actual_count})", file=sys.stderr)
        
    durations: List[int] = []
    unique_students: Set[str] = set()
    total_enrollments = 0
    exam_sizes: List[int] = []
    
    for idx, line in enumerate(lines):
        tokens = [t.strip() for t in line.split(",") if t.strip()]
        if not tokens:
            raise DatasetParseError(f"Malformed exam line at index {idx}: line is empty.")
        try:
            dur = int(tokens[0])
        except ValueError as e:
            raise DatasetParseError(f"Invalid duration '{tokens[0]}' at exam index {idx}: {e}") from e
            
        durations.append(dur)
        students = tokens[1:]
        exam_sizes.append(len(students))
        total_enrollments += len(students)
        unique_students.update(students)
        
    return {
        "declared_count": declared_count,
        "actual_count": actual_count,
        "min_duration": min(durations) if durations else 0,
        "max_duration": max(durations) if durations else 0,
        "avg_duration": round(sum(durations) / len(durations), 2) if durations else 0.0,
        "unique_students": len(unique_students),
        "total_enrollments": total_enrollments,
        "min_students_per_exam": min(exam_sizes) if exam_sizes else 0,
        "max_students_per_exam": max(exam_sizes) if exam_sizes else 0,
        "avg_students_per_exam": round(total_enrollments / actual_count, 2) if actual_count else 0.0,
    }


def summarize_periods(sections: Dict[str, List[str]]) -> Dict[str, Any]:
    """Parse [Periods:<count>] section and calculate period statistics.
    
    Format per line: <date DD:MM:YYYY>, <start_time HH:MM:SS>, <duration_minutes>, <penalty>
    """
    header, lines = find_section(sections, "[Periods:")
    
    match = re.search(r"\[Periods:(\d+)\]", header)
    declared_count = int(match.group(1)) if match else None
    actual_count = len(lines)
    
    durations: List[int] = []
    penalties: List[int] = []
    unique_dates: Set[str] = set()
    
    for idx, line in enumerate(lines):
        tokens = [t.strip() for t in line.split(",") if t.strip()]
        if len(tokens) < 4:
            raise DatasetParseError(f"Period line at index {idx} has fewer than 4 fields: '{line}'")
        date_str, time_str, dur_str, pen_str = tokens[0], tokens[1], tokens[2], tokens[3]
        try:
            dur = int(dur_str)
            pen = int(pen_str)
        except ValueError as e:
            raise DatasetParseError(f"Invalid numerical period field at index {idx}: {e}") from e
            
        durations.append(dur)
        penalties.append(pen)
        unique_dates.add(date_str)
        
    return {
        "declared_count": declared_count,
        "actual_count": actual_count,
        "unique_dates": len(unique_dates),
        "dates_list": sorted(list(unique_dates)),
        "min_duration": min(durations) if durations else 0,
        "max_duration": max(durations) if durations else 0,
        "penalized_periods": sum(1 for p in penalties if p > 0),
        "max_period_penalty": max(penalties) if penalties else 0,
    }


def summarize_rooms(sections: Dict[str, List[str]]) -> Dict[str, Any]:
    """Parse [Rooms:<count>] section and calculate room statistics.
    
    Format per line: <capacity>, <penalty>
    """
    header, lines = find_section(sections, "[Rooms:")
    
    match = re.search(r"\[Rooms:(\d+)\]", header)
    declared_count = int(match.group(1)) if match else None
    actual_count = len(lines)
    
    capacities: List[int] = []
    penalties: List[int] = []
    
    for idx, line in enumerate(lines):
        tokens = [t.strip() for t in line.split(",") if t.strip()]
        if len(tokens) < 2:
            raise DatasetParseError(f"Room line at index {idx} has fewer than 2 fields: '{line}'")
        try:
            cap = int(tokens[0])
            pen = int(tokens[1])
        except ValueError as e:
            raise DatasetParseError(f"Invalid numerical room field at index {idx}: {e}") from e
            
        capacities.append(cap)
        penalties.append(pen)
        
    return {
        "declared_count": declared_count,
        "actual_count": actual_count,
        "min_capacity": min(capacities) if capacities else 0,
        "max_capacity": max(capacities) if capacities else 0,
        "total_seating_capacity": sum(capacities),
        "penalized_rooms": sum(1 for p in penalties if p > 0),
        "max_room_penalty": max(penalties) if penalties else 0,
    }


def summarize_constraints(sections: Dict[str, List[str]]) -> Dict[str, Any]:
    """Parse [PeriodHardConstraints] and [RoomHardConstraints] and [InstitutionalWeightings]."""
    period_hc = sections.get("[PeriodHardConstraints]", [])
    room_hc = sections.get("[RoomHardConstraints]", [])
    weights_raw = sections.get("[InstitutionalWeightings]", [])
    
    period_constraints_by_type: Dict[str, int] = {}
    for idx, line in enumerate(period_hc):
        tokens = [t.strip() for t in line.split(",") if t.strip()]
        if len(tokens) >= 2:
            ctype = tokens[1]
            period_constraints_by_type[ctype] = period_constraints_by_type.get(ctype, 0) + 1
        else:
            raise DatasetParseError(f"Malformed PeriodHardConstraint at line {idx}: '{line}'")
            
    room_constraints_by_type: Dict[str, int] = {}
    for idx, line in enumerate(room_hc):
        tokens = [t.strip() for t in line.split(",") if t.strip()]
        if len(tokens) >= 2:
            ctype = tokens[1]
            room_constraints_by_type[ctype] = room_constraints_by_type.get(ctype, 0) + 1
        elif len(tokens) == 1:
            # Fallback if only constraint keyword or ID is present
            room_constraints_by_type[tokens[0]] = room_constraints_by_type.get(tokens[0], 0) + 1
            
    institutional_weights: Dict[str, str] = {}
    for line in weights_raw:
        parts = [p.strip() for p in line.split(",") if p.strip()]
        if len(parts) >= 2:
            institutional_weights[parts[0]] = ", ".join(parts[1:])
            
    return {
        "total_period_hard_constraints": len(period_hc),
        "period_constraints_by_type": period_constraints_by_type,
        "total_room_hard_constraints": len(room_hc),
        "room_constraints_by_type": room_constraints_by_type,
        "institutional_weightings": institutional_weights,
    }


def inspect_dataset(file_path: str) -> Dict[str, Any]:
    """Inspect an ITC 2007 dataset file and return a comprehensive statistics dictionary.
    
    Args:
        file_path: Path to .exam file.
        
    Returns:
        Structured statistics dictionary.
    """
    lines = load_file(file_path)
    sections = parse_sections(lines)
    
    file_size_bytes = os.path.getsize(file_path)
    exam_stats = summarize_exams(sections)
    period_stats = summarize_periods(sections)
    room_stats = summarize_rooms(sections)
    constraint_stats = summarize_constraints(sections)
    
    return {
        "file_name": os.path.basename(file_path),
        "file_path": os.path.abspath(file_path),
        "file_size_bytes": file_size_bytes,
        "exams": exam_stats,
        "periods": period_stats,
        "rooms": room_stats,
        "constraints": constraint_stats,
    }


def print_summary(stats: Dict[str, Any]) -> None:
    """Print an aligned, human-readable summary of dataset statistics."""
    exams = stats["exams"]
    periods = stats["periods"]
    rooms = stats["rooms"]
    constraints = stats["constraints"]
    
    print("=" * 70)
    print(f" ITC 2007 DATASET INSPECTION REPORT: {stats['file_name']}")
    print("=" * 70)
    print(f" File Size: {stats['file_size_bytes']:,} bytes")
    print(f" File Path: {stats['file_path']}")
    print("-" * 70)
    
    print(" 1. EXAMINATIONS & STUDENT ENROLLMENTS")
    print(f"    - Number of Exams:             {exams['actual_count']}")
    print(f"    - Number of Unique Students:   {exams['unique_students']:,}")
    print(f"    - Total Student Enrollments:   {exams['total_enrollments']:,}")
    print(f"    - Exam Duration (min/max):     {exams['min_duration']} min / {exams['max_duration']} min (avg: {exams['avg_duration']} min)")
    print(f"    - Exam Cohort Size (min/max):  {exams['min_students_per_exam']} / {exams['max_students_per_exam']} students (avg: {exams['avg_students_per_exam']})")
    print("-" * 70)
    
    print(" 2. PERIODS / TIME SLOTS")
    print(f"    - Number of Periods:           {periods['actual_count']}")
    print(f"    - Distinct Examination Dates:  {periods['unique_dates']}")
    print(f"    - Period Duration (min/max):   {periods['min_duration']} min / {periods['max_duration']} min")
    print(f"    - Penalized Periods:           {periods['penalized_periods']} (max penalty: {periods['max_period_penalty']})")
    print("-" * 70)
    
    print(" 3. ROOMS & SEATING CAPACITY")
    print(f"    - Number of Rooms:             {rooms['actual_count']}")
    print(f"    - Room Capacity (min/max):     {rooms['min_capacity']} seats / {rooms['max_capacity']} seats")
    print(f"    - Total Seating Capacity:      {rooms['total_seating_capacity']:,} seats")
    print(f"    - Penalized Rooms:             {rooms['penalized_rooms']} (max penalty: {rooms['max_room_penalty']})")
    print("-" * 70)
    
    print(" 4. INSTITUTIONAL CONSTRAINTS")
    print(f"    - Period Hard Constraints:     {constraints['total_period_hard_constraints']}")
    for ctype, cnt in constraints["period_constraints_by_type"].items():
        print(f"        * {ctype:<22} {cnt}")
    print(f"    - Room Hard Constraints:       {constraints['total_room_hard_constraints']}")
    for ctype, cnt in constraints["room_constraints_by_type"].items():
        print(f"        * {ctype:<22} {cnt}")
    print(f"    - Institutional Weightings:    {len(constraints['institutional_weightings'])} defined")
    for wname, wval in constraints["institutional_weightings"].items():
        print(f"        * {wname:<22} {wval}")
    print("=" * 70)


def main() -> None:
    """CLI entry point for dataset inspection."""
    parser = argparse.ArgumentParser(
        description="Inspect and report statistics on ITC 2007 Examination Timetabling datasets."
    )
    parser.add_argument(
        "file_path",
        nargs="?",
        default="data/raw/itc2007/exam_comp_set1.exam",
        help="Path to the .exam file to inspect (default: data/raw/itc2007/exam_comp_set1.exam).",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Inspect all .exam files present in data/raw/itc2007/.",
    )
    
    args = parser.parse_args()
    
    if args.all:
        target_dir = os.path.join("data", "raw", "itc2007")
        if not os.path.exists(target_dir):
            print(f"Error: Directory '{target_dir}' does not exist.", file=sys.stderr)
            sys.exit(1)
        files = sorted([os.path.join(target_dir, f) for f in os.listdir(target_dir) if f.endswith(".exam")])
        if not files:
            print(f"No .exam files found in '{target_dir}'.", file=sys.stderr)
            sys.exit(1)
        for f in files:
            try:
                stats = inspect_dataset(f)
                print_summary(stats)
                print("\n")
            except Exception as e:
                print(f"Failed to inspect {f}: {e}", file=sys.stderr)
    else:
        try:
            stats = inspect_dataset(args.file_path)
            print_summary(stats)
        except Exception as e:
            print(f"Inspection Error: {e}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
