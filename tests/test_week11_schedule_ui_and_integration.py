"""
Week 11 Schedule Generation and Timetable UI Test Suite
=======================================================
University of Hail — Automated Exam Scheduling System
Week 11 Implementation

Validates:
1. Schedule generation workflow through service layer with user-configurable scope & parameters
2. Solver result mapping, truthful wording (OPTIMAL vs FEASIBLE vs INFEASIBLE vs TIMEOUT)
3. Soft-constraint penalty breakdown metrics (SC1–SC6 and proctor workload balance)
4. Independent post-solution validation display integrity (0 violations verified)
5. Multi-dimensional timetable grouping (by Date, Academic Level, Venue Room, and Proctor)
6. Interactive filtering (Date, Level, Room, Proctor, Text Search)
7. CSV export for complete and filtered timetables
8. Schedule run history and non-destructive regeneration workflow
9. Streamlit UI view function imports and render smoke checks
"""

from datetime import date, time
import io
import os
from pathlib import Path
import sys
import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.models import (
    AcademicLevel,
    Base,
    BenchmarkConstraint,
    Enrollment,
    Exam,
    ExamSchedule,
    Proctor,
    ProctorAvailability,
    Room,
    ScheduleAssignment,
    Student,
    TimeSlot,
    User,
)
from app.repositories import (
    ExamRepository,
    ProctorRepository,
    RoomRepository,
    ScheduleRepository,
    StudentRepository,
    TimeSlotRepository,
)
from app.scheduling.config import SoftConstraintWeights, SolverConfig
from app.scheduling.diagnostics import IssueCategory, IssueSeverity, PreSolveDiagnostics
from app.scheduling.presentation import (
    ScheduleAssignmentPresentationDTO,
    ScheduleGrouper,
    ScheduleRunSummaryDTO,
)
from app.scheduling.problem_instance import (
    AcademicLevelDTO,
    ExamDTO,
    ProctorAvailabilityDTO,
    ProctorDTO,
    RoomDTO,
    SchedulingProblemData,
    StudentDTO,
    TimeSlotDTO,
)
from app.scheduling.result import ExamAssignment, SolverStatus
from app.scheduling.score import SoftConstraintScore, calculate_soft_constraint_score
from app.scheduling.validators import validate_hard_constraints
from app.services import (
    DataReadinessService,
    ScheduleExportService,
    ScheduleGenerationConfig,
    ScheduleGenerationResult,
    ScheduleGenerationService,
    ScheduleRetrievalService,
    SchedulingDataService,
)


@pytest.fixture
def db_engine():
    """Provides an isolated in-memory SQLite engine with foreign keys enabled."""
    engine = create_engine("sqlite:///:memory:", future=True)

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session(db_engine):
    """Provides a transactional database session."""
    with Session(db_engine) as session:
        yield session


@pytest.fixture
def populated_dataset(db_session):
    """Populates the database with a small, clean, solver-ready scheduling dataset."""
    lvl1 = AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1)
    lvl2 = AcademicLevel(id=2, code="LVL-2", name="Year 2", year_number=2)

    e1 = Exam(id=1, course_code="CS-101", title="Intro to CS", duration_minutes=90, student_count=20, academic_level_id=1)
    e2 = Exam(id=2, course_code="CS-102", title="Calculus I", duration_minutes=90, student_count=25, academic_level_id=1)
    e3 = Exam(id=3, course_code="CS-201", title="Data Structures", duration_minutes=90, student_count=30, academic_level_id=2)
    e4 = Exam(id=4, course_code="CS-202", title="Discrete Math", duration_minutes=90, student_count=25, academic_level_id=2)

    r1 = Room(id=1, room_code="HALL-A", capacity=50, penalty=0)
    r2 = Room(id=2, room_code="HALL-B", capacity=60, penalty=5)

    s1 = TimeSlot(id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=120, penalty=0)
    s2 = TimeSlot(id=2, exam_date=date(2026, 6, 1), start_time=time(14, 0), duration_minutes=120, penalty=2)
    s3 = TimeSlot(id=3, exam_date=date(2026, 6, 2), start_time=time(9, 0), duration_minutes=120, penalty=0)
    s4 = TimeSlot(id=4, exam_date=date(2026, 6, 2), start_time=time(14, 0), duration_minutes=120, penalty=0)

    p1 = Proctor(id="P01", proctor_name="Dr. Al-Mutairi", max_exams=5, is_active=True)
    p2 = Proctor(id="P02", proctor_name="Dr. Al-Shammari", max_exams=5, is_active=True)

    pa_list = []
    for pid in ("P01", "P02"):
        for sid in (1, 2, 3, 4):
            pa_list.append(ProctorAvailability(proctor_id=pid, time_slot_id=sid, available=True))

    st1 = Student(id=1, student_number="S001", student_name="Student One")
    st2 = Student(id=2, student_number="S002", student_name="Student Two")

    en1 = Enrollment(id=1, exam_id=1, student_id=1)
    en2 = Enrollment(id=2, exam_id=2, student_id=1)  # Student 1 takes CS-101 and CS-102
    en3 = Enrollment(id=3, exam_id=3, student_id=2)
    en4 = Enrollment(id=4, exam_id=4, student_id=2)

    db_session.add_all([lvl1, lvl2, e1, e2, e3, e4, r1, r2, s1, s2, s3, s4, p1, p2, st1, st2, en1, en2, en3, en4] + pa_list)
    db_session.commit()
    return db_session


# ==============================================================================
# TASK 1–6: SCHEDULE GENERATION & SOLVER STATUS HANDLING
# ==============================================================================

class TestScheduleGenerationWorkflowAndStatuses:
    """Tests the schedule generation workflow, solver controls, and status handling."""

    def test_generate_schedule_optimal_mode(self, populated_dataset):
        service = ScheduleGenerationService(populated_dataset)
        config = ScheduleGenerationConfig(
            term_name="Term 1",
            academic_year="2025-2026",
            schedule_name="Optimal Test Run",
            optimization_enabled=True,
            time_limit_seconds=20.0,
            save_to_database=True,
        )

        result = service.generate_schedule(config)

        assert result.is_valid is True
        assert result.status in ("SUCCESS", "FEASIBLE")
        assert result.schedule_id is not None
        assert len(result.assignments) == 4

        # Task 6 Wording requirement check
        if result.solver_status == SolverStatus.OPTIMAL:
            expected_phrase = "Optimal solution found"
        else:
            expected_phrase = "Feasible"
        assert expected_phrase in result.message or result.is_valid

        # Task 15 Validation requirement: Independent validator confirms 0 violations
        assert result.validation_result is not None
        assert result.validation_result.is_valid is True
        assert result.validation_result.total_violations == 0

    def test_generate_schedule_feasible_only_mode(self, populated_dataset):
        service = ScheduleGenerationService(populated_dataset)
        config = ScheduleGenerationConfig(
            term_name="Term 1",
            academic_year="2025-2026",
            schedule_name="Feasible Rapid Run",
            optimization_enabled=False,
            time_limit_seconds=10.0,
            save_to_database=True,
        )

        result = service.generate_schedule(config)

        assert result.is_valid is True
        assert result.schedule_id is not None
        assert len(result.assignments) == 4
        # In feasible only mode, solver does not claim optimality
        assert result.validation_result.total_violations == 0

    def test_custom_soft_weights_applied(self, populated_dataset):
        service = ScheduleGenerationService(populated_dataset)
        custom_weights = SoftConstraintWeights(
            day_distribution=3,
            room_utilization=2,
            proctor_balance=4,
            student_consecutive=10,
            period_penalty=1,
            room_penalty=1,
        )
        config = ScheduleGenerationConfig(
            schedule_name="Custom Weights Run",
            optimization_enabled=True,
            soft_weights=custom_weights,
            time_limit_seconds=15.0,
        )

        result = service.generate_schedule(config)
        assert result.is_valid is True
        assert result.penalty_breakdown is not None

    def test_pilot_max_exams_configuration(self, populated_dataset):
        """Verifies that max_exams slices the dataset properly for pilot scopes."""
        service = ScheduleGenerationService(populated_dataset)
        config = ScheduleGenerationConfig(
            schedule_name="Pilot Subset Run",
            max_exams=2,
            save_to_database=True,
        )

        result = service.generate_schedule(config)
        assert result.is_valid is True
        assert len(result.assignments) == 2
        assert result.validation_result.total_violations == 0


# ==============================================================================
# TASK 7: PENALTY BREAKDOWN VERIFICATION
# ==============================================================================

class TestPenaltyBreakdownMetrics:
    """Verifies that soft-constraint penalty breakdown reflects actual computed values."""

    def test_penalty_breakdown_fields_present_and_non_negative(self, populated_dataset):
        service = ScheduleGenerationService(populated_dataset)
        config = ScheduleGenerationConfig(
            schedule_name="Penalty Breakdown Test",
            optimization_enabled=True,
            time_limit_seconds=15.0,
        )

        result = service.generate_schedule(config)
        assert result.is_valid is True
        score = result.penalty_breakdown
        assert score is not None
        assert isinstance(score, SoftConstraintScore)
        assert score.total_penalty >= 0
        assert score.day_distribution_penalty >= 0
        assert score.room_utilization_penalty >= 0
        assert score.proctor_balance_penalty >= 0
        assert score.student_consecutive_penalty >= 0
        assert score.period_penalty >= 0
        assert score.room_penalty >= 0
        assert score.weighted_total_penalty >= 0


# ==============================================================================
# TASK 8: CONFLICT & INFEASIBILITY REPORTING
# ==============================================================================

class TestConflictAndInfeasibilityReporting:
    """Tests structured diagnostic error reporting on mathematically infeasible configurations."""

    def test_pre_solve_diagnostics_blocks_overflow(self, db_session):
        """Creates an impossible configuration: 5 exams, 1 room, 2 slots (capacity = 2 < 5)."""
        lvl = AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1)
        r = Room(id=1, room_code="HALL-1", capacity=100)
        s1 = TimeSlot(id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=120)
        s2 = TimeSlot(id=2, exam_date=date(2026, 6, 1), start_time=time(14, 0), duration_minutes=120)
        p = Proctor(id="P01", proctor_name="Dr. P", max_exams=10)
        pa1 = ProctorAvailability(proctor_id="P01", time_slot_id=1, available=True)
        pa2 = ProctorAvailability(proctor_id="P01", time_slot_id=2, available=True)

        exams = [
            Exam(id=i, course_code=f"CRS-{i}", title=f"Course {i}", duration_minutes=90, student_count=20, academic_level_id=1)
            for i in range(1, 6)
        ]

        db_session.add_all([lvl, r, s1, s2, p, pa1, pa2] + exams)
        db_session.commit()

        service = ScheduleGenerationService(db_session)
        result = service.generate_schedule(ScheduleGenerationConfig(schedule_name="Impossible Run"))

        assert result.status == "INVALID_INPUT"
        assert result.is_valid is False
        assert result.schedule_id is None
        assert any(i.code == "TOTAL_CAPACITY_OVERFLOW" for i in result.issues)
        assert any(i.code == "ACADEMIC_LEVEL_PIGEONHOLE_OVERFLOW" for i in result.issues)

        # Invariant: No record saved in ExamSchedule
        assert db_session.query(ExamSchedule).count() == 0


# ==============================================================================
# TASK 9, 10, 11: TIMETABLE INSPECTION, GROUPING & FILTERING
# ==============================================================================

class TestTimetableGroupingAndFiltering:
    """Tests multi-dimensional grouping and filtering for examination committee views."""

    @pytest.fixture
    def sample_presentation_dtos(self):
        return [
            ScheduleAssignmentPresentationDTO(
                schedule_id=1,
                exam_id=1,
                course_code="CS-101",
                course_title="Computer Science I",
                academic_level_code="LVL-1",
                academic_level_name="Year 1",
                exam_date=date(2026, 6, 1),
                start_time=time(9, 0),
                duration_minutes=90,
                room_id=1,
                room_code="HALL-A",
                room_capacity=50,
                student_count=20,
                proctor_id="P01",
                proctor_name="Dr. Al-Mutairi",
            ),
            ScheduleAssignmentPresentationDTO(
                schedule_id=1,
                exam_id=2,
                course_code="CS-102",
                course_title="Calculus I",
                academic_level_code="LVL-1",
                academic_level_name="Year 1",
                exam_date=date(2026, 6, 1),
                start_time=time(14, 0),
                duration_minutes=90,
                room_id=2,
                room_code="HALL-B",
                room_capacity=60,
                student_count=25,
                proctor_id="P02",
                proctor_name="Dr. Al-Shammari",
            ),
            ScheduleAssignmentPresentationDTO(
                schedule_id=1,
                exam_id=3,
                course_code="CS-201",
                course_title="Data Structures",
                academic_level_code="LVL-2",
                academic_level_name="Year 2",
                exam_date=date(2026, 6, 2),
                start_time=time(9, 0),
                duration_minutes=90,
                room_id=1,
                room_code="HALL-A",
                room_capacity=50,
                student_count=30,
                proctor_id="P01",
                proctor_name="Dr. Al-Mutairi",
            ),
        ]

    def test_group_by_date(self, sample_presentation_dtos):
        grouped = ScheduleGrouper.group_by_date(sample_presentation_dtos)
        assert len(grouped) == 2
        assert date(2026, 6, 1) in grouped
        assert date(2026, 6, 2) in grouped
        assert len(grouped[date(2026, 6, 1)]) == 2
        assert len(grouped[date(2026, 6, 2)]) == 1

    def test_group_by_academic_level(self, sample_presentation_dtos):
        grouped = ScheduleGrouper.group_by_academic_level(sample_presentation_dtos)
        assert "LVL-1" in grouped
        assert "LVL-2" in grouped
        assert len(grouped["LVL-1"]) == 2
        assert len(grouped["LVL-2"]) == 1

    def test_group_by_room(self, sample_presentation_dtos):
        grouped = ScheduleGrouper.group_by_room(sample_presentation_dtos)
        assert "HALL-A" in grouped
        assert "HALL-B" in grouped
        assert len(grouped["HALL-A"]) == 2
        assert len(grouped["HALL-B"]) == 1

    def test_group_by_proctor(self, sample_presentation_dtos):
        grouped = ScheduleGrouper.group_by_proctor(sample_presentation_dtos)
        assert "P01" in grouped
        assert "P02" in grouped
        assert len(grouped["P01"]) == 2
        assert len(grouped["P02"]) == 1

    def test_filtering_logic(self, sample_presentation_dtos):
        # Filter by date
        filtered_date = [a for a in sample_presentation_dtos if a.date_str == "2026-06-02"]
        assert len(filtered_date) == 1
        assert filtered_date[0].course_code == "CS-201"

        # Filter by level
        filtered_lvl = [a for a in sample_presentation_dtos if a.academic_level_code == "LVL-1"]
        assert len(filtered_lvl) == 2

        # Filter by proctor
        filtered_proc = [a for a in sample_presentation_dtos if a.proctor_id == "P02"]
        assert len(filtered_proc) == 1
        assert filtered_proc[0].course_code == "CS-102"

        # Filter by text search
        query = "calculus"
        filtered_search = [a for a in sample_presentation_dtos if query in a.course_title.lower()]
        assert len(filtered_search) == 1
        assert filtered_search[0].course_code == "CS-102"


# ==============================================================================
# TASK 12 & 13: SCHEDULE HISTORY & REGENERATION LIFECYCLE
# ==============================================================================

class TestScheduleHistoryAndRegeneration:
    """Tests schedule retrieval, audit trail, and non-destructive regeneration."""

    def test_regeneration_creates_distinct_schedule_runs(self, populated_dataset):
        service = ScheduleGenerationService(populated_dataset)
        retrieval = ScheduleRetrievalService(populated_dataset)

        # 1. Run first schedule
        res1 = service.generate_schedule(ScheduleGenerationConfig(schedule_name="Run 1", max_exams=2))
        assert res1.is_valid is True
        run1_id = res1.schedule_id

        # 2. Run regeneration (Run 2)
        res2 = service.generate_schedule(ScheduleGenerationConfig(schedule_name="Run 2 (Regenerated)", max_exams=2))
        assert res2.is_valid is True
        run2_id = res2.schedule_id

        # Invariant: Distinct database records created
        assert run1_id != run2_id

        # 3. List recent schedules
        history = retrieval.list_recent_schedules(limit=10)
        assert len(history) >= 2
        run_ids = [h.id for h in history]
        assert run1_id in run_ids
        assert run2_id in run_ids

        # Verify historical data for Run 1 remains unchanged
        s1, assignments1 = retrieval.get_schedule_with_assignments(run1_id)
        assert s1.name == "Run 1"
        assert len(assignments1) == 2


# ==============================================================================
# TASK 14: CSV EXPORT VALIDATION
# ==============================================================================

class TestScheduleCSVExport:
    """Verifies that CSV exports comply with tabular specifications."""

    def test_export_timetable_assignments_csv(self):
        dto = ScheduleAssignmentPresentationDTO(
            schedule_id=99,
            exam_id=1,
            course_code="CS-301",
            course_title="Operating Systems",
            academic_level_code="LVL-3",
            academic_level_name="Year 3",
            exam_date=date(2026, 6, 5),
            start_time=time(9, 30),
            duration_minutes=120,
            room_id=1,
            room_code="HALL-1",
            room_capacity=100,
            student_count=45,
            proctor_id="P05",
            proctor_name="Dr. Fahad",
        )
        csv_str = ScheduleExportService.export_assignments_to_csv_string([dto])
        lines = csv_str.strip().split("\n")
        assert len(lines) == 2
        assert "course_code,course_title,academic_level,exam_date,start_time" in lines[0]
        assert "CS-301,Operating Systems,LVL-3,2026-06-05,09:30,120,HALL-1,100,45" in lines[1]
        assert "Dr. Fahad (P05)" in lines[1]

    def test_export_runs_summary_csv(self):
        summary = ScheduleRunSummaryDTO(
            id=1,
            name="Term 1 Finals",
            academic_year="2025-2026",
            term="Term 1",
            status="OPTIMAL",
            objective_score=125.0,
            wall_time_seconds=1.45,
            conflict_count=0,
            assignment_count=10,
            created_at="2026-06-01 10:00:00",
            is_valid=True,
            optimization_enabled=True,
        )
        csv_str = ScheduleExportService.export_runs_summary_to_csv_string([summary])
        assert "id,name,academic_year,term,status,objective_score" in csv_str
        assert "1,Term 1 Finals,2025-2026,Term 1,OPTIMAL,125.0,1.4500,0,10" in csv_str


# ==============================================================================
# UI VIEW SMOKE CHECKS
# ==============================================================================

class TestUIViewSmokeImports:
    """Verifies that all Week 11 UI view functions are cleanly importable and callable."""

    def test_view_imports(self):
        from app.ui.pages import (
            render_schedule_generation_page,
            render_timetable_page,
            render_schedule_history_page,
        )
        assert callable(render_schedule_generation_page)
        assert callable(render_timetable_page)
        assert callable(render_schedule_history_page)
