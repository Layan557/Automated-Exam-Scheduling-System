"""Comprehensive test suite for Week 2 data analysis, transformation, and pipeline.

Verifies:
1. Reusable ITCParser dataclass outputs and properties.
2. Raw data validation rules on valid and invalid data.
3. Canonical CSV/JSON transformation accuracy and file creation.
4. Academic level supplement 100% coverage and value range.
5. Proctor supplement sizing, duty bounds, and naming.
6. Proctor availability matrix completeness and feasibility invariant (available >= rooms).
7. Determinism and reproducibility across independent pipeline runs.
8. Combined cross-table relational validation.

University of Hail — Graduation Project
Automated Exam Scheduling System Using Constraint-Based Algorithm
"""

import os
import shutil
import sys
import tempfile
import pytest

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.data.combined_validator import CombinedDatasetValidator
from app.data.itc_parser import ITCParser, ITCParseError, ParsedDataset
from app.data.supplemental_generator import SupplementalDataGenerator
from app.data.transformers import DataTransformer
from app.data.validators import RawDataValidator, ValidationError


@pytest.fixture(scope="module")
def sample_dataset() -> ParsedDataset:
    """Parse the primary development instance."""
    path = os.path.join(PROJECT_ROOT, "data", "raw", "itc2007", "exam_comp_set1.exam")
    parser = ITCParser(strict=True)
    return parser.parse_file(path)


@pytest.fixture(scope="module")
def micro_dataset() -> ParsedDataset:
    """Parse the micro test fixture."""
    path = os.path.join(PROJECT_ROOT, "data", "raw", "itc2007", "simple_set.exam")
    parser = ITCParser(strict=True)
    return parser.parse_file(path)


# =====================================================================
# 1. PARSER TESTS
# =====================================================================
class TestITCParser:
    """Test object-oriented parsing and dataclass representations."""

    def test_parsed_dataset_attributes(self, sample_dataset: ParsedDataset) -> None:
        assert sample_dataset.exam_count == 607
        assert sample_dataset.period_count == 54
        assert sample_dataset.room_count == 7
        assert len(sample_dataset.unique_students) == 7883
        assert sample_dataset.total_enrollments == 32380
        assert len(sample_dataset.period_constraints) == 12
        assert len(sample_dataset.room_constraints) == 0

    def test_exam_dataclass_fields(self, sample_dataset: ParsedDataset) -> None:
        first_exam = sample_dataset.exams[0]
        assert first_exam.exam_id == 0
        assert first_exam.duration > 0
        assert first_exam.student_count == len(first_exam.student_ids)

    def test_period_dataclass_fields(self, sample_dataset: ParsedDataset) -> None:
        first_period = sample_dataset.periods[0]
        assert first_period.period_id == 0
        assert ":" in first_period.date
        assert ":" in first_period.start_time
        assert first_period.duration > 0
        assert first_period.penalty >= 0

    def test_room_dataclass_fields(self, sample_dataset: ParsedDataset) -> None:
        first_room = sample_dataset.rooms[0]
        assert first_room.room_id == 0
        assert first_room.capacity > 0
        assert first_room.penalty >= 0

    def test_weightings_parsed(self, sample_dataset: ParsedDataset) -> None:
        w = sample_dataset.institutional_weightings
        assert w.two_in_a_row == 7
        assert w.two_in_a_day == 5
        assert w.period_spread == 5
        assert w.non_mixed_durations == 10
        assert w.front_load == (100, 30, 5)


# =====================================================================
# 2. RAW VALIDATOR TESTS
# =====================================================================
class TestRawDataValidator:
    """Test raw dataset validation and error detection."""

    def test_valid_dataset_passes(self, sample_dataset: ParsedDataset) -> None:
        validator = RawDataValidator()
        report = validator.validate(sample_dataset, raise_on_error=True)
        assert report.is_valid
        assert report.total_errors == 0

    def test_invalid_exam_duration_detected(self, micro_dataset: ParsedDataset) -> None:
        # Create a copy with negative duration
        from app.data.itc_parser import ParsedExam
        invalid_exams = [
            ParsedExam(exam_id=e.exam_id, duration=-10 if e.exam_id == 0 else e.duration, student_ids=e.student_ids, student_count=e.student_count)
            for e in micro_dataset.exams
        ]
        invalid_ds = ParsedDataset(
            file_name="corrupted.exam",
            file_path="/fake/corrupted.exam",
            file_size_bytes=100,
            exams=invalid_exams,
            periods=micro_dataset.periods,
            rooms=micro_dataset.rooms,
            period_constraints=micro_dataset.period_constraints,
            room_constraints=micro_dataset.room_constraints,
            institutional_weightings=micro_dataset.institutional_weightings,
        )
        validator = RawDataValidator()
        report = validator.validate(invalid_ds, raise_on_error=False)
        assert not report.is_valid
        assert any("non-positive duration" in e.message for e in report.errors)

    def test_negative_room_capacity_detected(self, micro_dataset: ParsedDataset) -> None:
        from app.data.itc_parser import ParsedRoom
        invalid_rooms = [
            ParsedRoom(room_id=r.room_id, capacity=-50 if r.room_id == 0 else r.capacity, penalty=r.penalty)
            for r in micro_dataset.rooms
        ]
        invalid_ds = ParsedDataset(
            file_name="corrupted.exam",
            file_path="/fake/corrupted.exam",
            file_size_bytes=100,
            exams=micro_dataset.exams,
            periods=micro_dataset.periods,
            rooms=invalid_rooms,
            period_constraints=micro_dataset.period_constraints,
            room_constraints=micro_dataset.room_constraints,
            institutional_weightings=micro_dataset.institutional_weightings,
        )
        validator = RawDataValidator()
        report = validator.validate(invalid_ds, raise_on_error=False)
        assert not report.is_valid
        assert any("non-positive capacity" in e.message for e in report.errors)

    def test_invalid_period_date_format_detected(self, micro_dataset: ParsedDataset) -> None:
        from app.data.itc_parser import ParsedPeriod
        invalid_periods = [
            ParsedPeriod(period_id=p.period_id, date="2005-05-03" if p.period_id == 0 else p.date, start_time=p.start_time, duration=p.duration, penalty=p.penalty)
            for p in micro_dataset.periods
        ]
        invalid_ds = ParsedDataset(
            file_name="corrupted.exam",
            file_path="/fake/corrupted.exam",
            file_size_bytes=100,
            exams=micro_dataset.exams,
            periods=invalid_periods,
            rooms=micro_dataset.rooms,
            period_constraints=micro_dataset.period_constraints,
            room_constraints=micro_dataset.room_constraints,
            institutional_weightings=micro_dataset.institutional_weightings,
        )
        validator = RawDataValidator()
        report = validator.validate(invalid_ds, raise_on_error=False)
        assert not report.is_valid
        assert any("invalid date format" in e.message for e in report.errors)


# =====================================================================
# 3. TRANSFORMATION & CANONICAL FORMAT TESTS
# =====================================================================
class TestDataTransformation:
    """Test transformation into CSV and JSON relational representations."""

    def test_transformation_exports_all_files(self, sample_dataset: ParsedDataset) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            transformer = DataTransformer(output_dir=tmp_dir)
            files = transformer.transform_and_save(sample_dataset)

            expected_keys = {"exams", "students", "enrollments", "rooms", "time_slots", "benchmark_constraints", "metadata"}
            assert expected_keys.issubset(files.keys())

            for key, path in files.items():
                assert os.path.exists(path), f"File {path} not created"
                assert os.path.getsize(path) > 0, f"File {path} is empty"


# =====================================================================
# 4. SUPPLEMENTAL DATA GENERATION TESTS
# =====================================================================
class TestSupplementalDataGeneration:
    """Test academic levels, proctors, and proctor availability generation."""

    def test_academic_level_100_percent_coverage(self, sample_dataset: ParsedDataset) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            gen = SupplementalDataGenerator(output_dir=tmp_dir, seed=42, num_academic_levels=4)
            path = gen.generate_academic_levels(sample_dataset)

            import csv
            with open(path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)

            assert len(rows) == sample_dataset.exam_count
            levels = [int(r["academic_level"]) for r in rows]
            assert all(1 <= l <= 4 for l in levels)

            # Assert reasonably balanced cohorts
            for lvl in range(1, 5):
                count = sum(1 for l in levels if l == lvl)
                assert count > 0
                assert abs(count - (sample_dataset.exam_count / 4)) <= 2

    def test_proctor_generation_and_duty_capacity(self, sample_dataset: ParsedDataset) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            gen = SupplementalDataGenerator(output_dir=tmp_dir, seed=42)
            p_ids = gen._determine_proctor_ids(sample_dataset)
            path = gen.generate_proctors(sample_dataset, p_ids)

            import csv
            with open(path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                proctors = list(reader)

            assert len(proctors) == len(p_ids)
            total_capacity = sum(int(p["max_exams"]) for p in proctors)
            assert total_capacity >= sample_dataset.exam_count

    def test_proctor_availability_feasibility_invariant(self, sample_dataset: ParsedDataset) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            gen = SupplementalDataGenerator(output_dir=tmp_dir, seed=42)
            p_ids = gen._determine_proctor_ids(sample_dataset)
            path = gen.generate_proctor_availability(sample_dataset, p_ids)

            import csv
            avail_by_slot: dict = {}
            with open(path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for r in reader:
                    tid = int(r["time_slot_id"])
                    a = int(r["available"])
                    avail_by_slot[tid] = avail_by_slot.get(tid, 0) + a

            # Invariant: Every slot must have >= number of rooms available proctors
            min_rooms = len(sample_dataset.rooms)
            for tid, count in avail_by_slot.items():
                assert count >= min_rooms, f"Slot {tid} has only {count} proctors available, need {min_rooms}"

    def test_deterministic_generation_reproducibility(self, sample_dataset: ParsedDataset) -> None:
        """Verify that running generation with identical seed yields identical files."""
        with tempfile.TemporaryDirectory() as dir1, tempfile.TemporaryDirectory() as dir2:
            gen1 = SupplementalDataGenerator(output_dir=dir1, seed=42)
            gen2 = SupplementalDataGenerator(output_dir=dir2, seed=42)

            f1 = gen1.generate_and_save(sample_dataset)
            f2 = gen2.generate_and_save(sample_dataset)

            for key in f1:
                with open(f1[key], "rb") as fp1, open(f2[key], "rb") as fp2:
                    assert fp1.read() == fp2.read(), f"File {key} differed between identical runs!"


# =====================================================================
# 5. COMBINED VALIDATOR INTEGRATION TEST
# =====================================================================
class TestCombinedValidator:
    """Test combined validator across processed and supplemental outputs."""

    def test_active_project_datasets_pass(self) -> None:
        validator = CombinedDatasetValidator(
            processed_dir="data/processed",
            supplemental_dir="data/supplemental",
        )
        report = validator.validate_all(raise_on_error=True)
        assert report.is_valid
        assert report.total_errors == 0
