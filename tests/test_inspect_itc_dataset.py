"""Unit and Integration Tests for ITC 2007 Dataset Inspection Utility.

Verifies:
1. Dataset files exist and are readable.
2. The inspection utility is strictly read-only and never modifies source files.
3. Extracted counts and statistics are internally consistent.
4. Robust error handling for missing files, missing sections, and malformed lines.
5. Multi-instance validation (script is not hard-coded for one instance).

University of Hail — Graduation Project
Automated Exam Scheduling System Using Constraint-Based Algorithm
"""

import hashlib
import os
import sys
import tempfile
import pytest

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from scripts.inspect_itc_dataset import (
    DatasetParseError,
    find_section,
    inspect_dataset,
    load_file,
    parse_sections,
    summarize_constraints,
    summarize_exams,
    summarize_periods,
    summarize_rooms,
)


def compute_sha256(file_path: str) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()


class TestDatasetReadability:
    """Verify presence and basic readability of raw ITC benchmark files."""

    @pytest.mark.parametrize(
        "file_name",
        [
            "simple_set.exam",
            "exam_comp_set1.exam",
            "exam_comp_set2.exam",
            "exam_comp_set3.exam",
            "exam_comp_set4.exam",
        ],
    )
    def test_raw_benchmark_files_exist_and_non_empty(self, file_name: str) -> None:
        target = os.path.join(PROJECT_ROOT, "data", "raw", "itc2007", file_name)
        assert os.path.exists(target), f"Benchmark file {file_name} missing from data/raw/itc2007/"
        assert os.path.getsize(target) > 0, f"Benchmark file {file_name} is empty"

    def test_load_file_returns_clean_lines(self) -> None:
        target = os.path.join(PROJECT_ROOT, "data", "raw", "itc2007", "simple_set.exam")
        lines = load_file(target)
        assert len(lines) > 0
        assert all(line.strip() == line for line in lines)
        assert all(len(line) > 0 for line in lines)


class TestDatasetImmutability:
    """Guarantee that running inspection operations NEVER modifies raw benchmark files."""

    @pytest.mark.parametrize(
        "file_name",
        ["simple_set.exam", "exam_comp_set1.exam"],
    )
    def test_inspection_does_not_modify_source(self, file_name: str) -> None:
        target = os.path.join(PROJECT_ROOT, "data", "raw", "itc2007", file_name)
        
        # Record initial state
        initial_mtime = os.path.getmtime(target)
        initial_hash = compute_sha256(target)
        initial_size = os.path.getsize(target)
        
        # Execute inspection
        stats = inspect_dataset(target)
        assert stats is not None
        
        # Verify state is 100% byte-for-byte identical
        final_mtime = os.path.getmtime(target)
        final_hash = compute_sha256(target)
        final_size = os.path.getsize(target)
        
        assert initial_size == final_size, "File size altered during inspection!"
        assert initial_hash == final_hash, "File content SHA-256 hash altered during inspection!"
        assert initial_mtime == final_mtime, "File modification timestamp altered!"


@pytest.fixture(scope="module")
def set1_stats() -> dict:
    target = os.path.join(PROJECT_ROOT, "data", "raw", "itc2007", "exam_comp_set1.exam")
    return inspect_dataset(target)


class TestParserConsistencySet1:
    """Verify internal consistency of primary initial instance (exam_comp_set1.exam)."""

    def test_exams_metrics(self, set1_stats: dict) -> None:
        exams = set1_stats["exams"]
        assert exams["declared_count"] == 607
        assert exams["actual_count"] == 607
        assert exams["unique_students"] == 7883
        assert exams["total_enrollments"] == 32380
        assert exams["min_duration"] == 35
        assert exams["max_duration"] == 210
        assert exams["min_students_per_exam"] == 1
        assert exams["max_students_per_exam"] == 259

    def test_periods_metrics(self, set1_stats: dict) -> None:
        periods = set1_stats["periods"]
        assert periods["declared_count"] == 54
        assert periods["actual_count"] == 54
        assert periods["unique_dates"] == 29
        assert periods["min_duration"] == 210
        assert periods["max_duration"] == 210
        assert periods["penalized_periods"] == 4
        assert periods["max_period_penalty"] == 70

    def test_rooms_metrics(self, set1_stats: dict) -> None:
        rooms = set1_stats["rooms"]
        assert rooms["declared_count"] == 7
        assert rooms["actual_count"] == 7
        assert rooms["min_capacity"] == 60
        assert rooms["max_capacity"] == 260
        assert rooms["total_seating_capacity"] == 802
        assert rooms["penalized_rooms"] == 2

    def test_constraints_metrics(self, set1_stats: dict) -> None:
        c = set1_stats["constraints"]
        assert c["total_period_hard_constraints"] == 12
        assert c["period_constraints_by_type"].get("AFTER") == 9
        assert c["period_constraints_by_type"].get("EXAM_COINCIDENCE") == 2
        assert c["period_constraints_by_type"].get("EXCLUSION") == 1
        assert c["total_room_hard_constraints"] == 0
        assert len(c["institutional_weightings"]) == 5


@pytest.fixture(scope="module")
def simple_stats() -> dict:
    target = os.path.join(PROJECT_ROOT, "data", "raw", "itc2007", "simple_set.exam")
    return inspect_dataset(target)


class TestParserConsistencySimpleSet:
    """Verify internal consistency of micro-test fixture (simple_set.exam)."""

    def test_simple_set_counts(self, simple_stats: dict) -> None:
        assert simple_stats["exams"]["actual_count"] == 7
        assert simple_stats["exams"]["unique_students"] == 706
        assert simple_stats["exams"]["total_enrollments"] == 925
        assert simple_stats["periods"]["actual_count"] == 5
        assert simple_stats["periods"]["unique_dates"] == 2
        assert simple_stats["rooms"]["actual_count"] == 6
        assert simple_stats["constraints"]["total_period_hard_constraints"] == 4
        assert simple_stats["constraints"]["total_room_hard_constraints"] == 1
        assert "ROOM_EXCLUSIVE" in simple_stats["constraints"]["room_constraints_by_type"]


class TestMultiInstanceParsing:
    """Ensure the inspection utility is fully generalized and works across all instances."""

    @pytest.mark.parametrize(
        "file_name, expected_exams, expected_periods, expected_rooms",
        [
            ("simple_set.exam", 7, 5, 6),
            ("exam_comp_set1.exam", 607, 54, 7),
            ("exam_comp_set2.exam", 870, 40, 49),
            ("exam_comp_set3.exam", 934, 36, 48),
            ("exam_comp_set4.exam", 273, 21, 1),
        ],
    )
    def test_all_instances_parse_successfully(
        self, file_name: str, expected_exams: int, expected_periods: int, expected_rooms: int
    ) -> None:
        target = os.path.join(PROJECT_ROOT, "data", "raw", "itc2007", file_name)
        stats = inspect_dataset(target)
        assert stats["exams"]["actual_count"] == expected_exams
        assert stats["periods"]["actual_count"] == expected_periods
        assert stats["rooms"]["actual_count"] == expected_rooms


class TestParserErrorHandling:
    """Verify robust error reporting for missing or malformed data."""

    def test_missing_file_raises_error(self) -> None:
        with pytest.raises(FileNotFoundError):
            inspect_dataset("non_existent_file.exam")

    def test_malformed_file_missing_brackets_raises_error(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".exam") as tmp:
            tmp.write("Just some plain text without any bracket headers.\nAnother line.")
            tmp_path = tmp.name

        try:
            with pytest.raises(DatasetParseError, match="No valid bracketed sections"):
                inspect_dataset(tmp_path)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_malformed_exam_duration_raises_error(self) -> None:
        sample_content = (
            "[Exams:1]\n"
            "NOT_A_NUMBER, 101, 102\n"
            "[Periods:1]\n"
            "01:05:2005, 09:00:00, 120, 0\n"
            "[Rooms:1]\n"
            "100, 0\n"
        )
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".exam") as tmp:
            tmp.write(sample_content)
            tmp_path = tmp.name

        try:
            with pytest.raises(DatasetParseError, match="Invalid duration"):
                inspect_dataset(tmp_path)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_period_fewer_than_four_fields_raises_error(self) -> None:
        sample_content = (
            "[Exams:1]\n"
            "120, 101\n"
            "[Periods:1]\n"
            "01:05:2005, 09:00:00, 120\n"  # Missing penalty
            "[Rooms:1]\n"
            "100, 0\n"
        )
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".exam") as tmp:
            tmp.write(sample_content)
            tmp_path = tmp.name

        try:
            with pytest.raises(DatasetParseError, match="fewer than 4 fields"):
                inspect_dataset(tmp_path)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
