"""
Week 9 Comprehensive Integration Test Suite
===========================================
University of Hail — Automated Exam Scheduling System
Week 9 Implementation

Validates:
1. ScheduleGenerationService and full end-to-end workflow:
   Database / ProblemData → Readiness & Pre-Solve Diagnostics → Solver → Validator → Persistence
2. Solver Status Handling (OPTIMAL, FEASIBLE, INFEASIBLE, UNKNOWN/TIMEOUT, MODEL_INVALID)
3. Pre-solve Diagnostics and Structured Conflict Reporting (SchedulingIssue)
4. Schedule Persistence, History, and Regeneration (non-mutating historical runs)
5. ScheduleRetrievalService (get by id, get latest, list recent runs)
6. Presentation DTOs, Multi-Dimensional Grouping (date, slot, level, room, proctor) and Sorting
7. ScheduleExportService (CSV export string and file generation)
8. Transactional Rollback Protection (no invalid schedule saved on failure)
9. Full End-to-End Database Integration Test with reconciliation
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
)
from app.repositories import ScheduleRepository
from app.scheduling.config import SoftConstraintWeights, SolverConfig
from app.scheduling.diagnostics import (
    IssueCategory,
    IssueSeverity,
    PreSolveDiagnostics,
    SchedulingIssue,
)
from app.scheduling.presentation import (
    ScheduleAssignmentPresentationDTO,
    ScheduleGrouper,
    ScheduleRunSummaryDTO,
)
from app.scheduling.problem_instance import (
    AcademicLevelDTO,
    BenchmarkConstraintDTO,
    ExamDTO,
    ProctorAvailabilityDTO,
    ProctorDTO,
    RoomDTO,
    SchedulingProblemData,
    StudentDTO,
    TimeSlotDTO,
)
from app.scheduling.result import ExamAssignment, SolverStatus
from app.scheduling.solver import SchedulingSolver
from app.scheduling.score import SoftConstraintScore
from app.services import (
    DataReadinessService,
    ScheduleExportService,
    ScheduleGenerationConfig,
    ScheduleGenerationResult,
    ScheduleGenerationService,
    ScheduleRetrievalService,
    SchedulingDataService,
    SchedulingService,
)


@pytest.fixture
def db_engine():
    """Provides an isolated in-memory SQLite engine with PRAGMA foreign_keys enabled."""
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


def create_sample_problem_data(
    num_exams: int = 4,
    num_rooms: int = 2,
    num_slots: int = 3,
    num_proctors: int = 2,
) -> SchedulingProblemData:
    """Helper to construct a valid in-memory SchedulingProblemData instance."""
    levels = {
        1: AcademicLevelDTO(id=1, code="LVL-1", name="First Year", year_number=1),
        2: AcademicLevelDTO(id=2, code="LVL-2", name="Second Year", year_number=2),
    }

    exams = {}
    for i in range(1, num_exams + 1):
        lvl_id = 1 if i % 2 != 0 else 2
        exams[i] = ExamDTO(
            id=i,
            course_code=f"CS-{100 + i}",
            title=f"Course {i}",
            duration_minutes=90,
            student_count=25 + (i * 5),
            academic_level_id=lvl_id,
        )

    rooms = {}
    for r in range(1, num_rooms + 1):
        rooms[r] = RoomDTO(
            id=r,
            room_code=f"HALL-{r}",
            capacity=100,
            penalty=r * 5,
        )

    slots = {}
    for s in range(1, num_slots + 1):
        d = date(2026, 6, 1 + (s // 3))
        t = time(9 + ((s % 2) * 4), 0)
        slots[s] = TimeSlotDTO(
            id=s,
            exam_date=d,
            start_time=t,
            duration_minutes=120,
            penalty=s * 2,
        )

    proctors = {}
    proctor_avail = {}
    slot_proctors = {s: set() for s in slots}
    for p in range(1, num_proctors + 1):
        pid = f"P{p:02d}"
        proctors[pid] = ProctorDTO(id=pid, proctor_name=f"Prof. Proctor {p}", max_exams=10)
        proctor_avail[pid] = set(slots.keys())
        for s in slots:
            slot_proctors[s].add(pid)

    level_exams = {1: set(), 2: set()}
    for e_id, e_dto in exams.items():
        level_exams[e_dto.academic_level_id].add(e_id)

    return SchedulingProblemData(
        academic_levels=levels,
        exams=exams,
        rooms=rooms,
        time_slots=slots,
        proctors=proctors,
        academic_level_exams=level_exams,
        proctor_available_slots=proctor_avail,
        slot_available_proctors=slot_proctors,
    )


# ==============================================================================
# TASK 1 & 2: SCHEDULE GENERATION SERVICE & WORKFLOW
# ==============================================================================

class TestScheduleGenerationWorkflow:
    """Tests the core schedule generation pipeline and validation steps."""

    def test_service_initialization_and_alias(self, db_session):
        service = ScheduleGenerationService(db_session)
        assert service.session is db_session
        assert isinstance(service.schedule_repo, ScheduleRepository)
        # Verify alias from PROJECT_REFERENCE.md
        assert SchedulingService is ScheduleGenerationService

    def test_generate_schedule_with_in_memory_problem_data_optimal(self):
        problem_data = create_sample_problem_data(num_exams=3, num_rooms=2, num_slots=3, num_proctors=2)
        service = ScheduleGenerationService()  # Standalone, no session

        config = ScheduleGenerationConfig(
            term_name="Midterms",
            academic_year="2025-2026",
            problem_data=problem_data,
            save_to_database=False,
            optimization_enabled=True,
            time_limit_seconds=10.0,
        )
        result = service.generate_schedule(config)

        assert isinstance(result, ScheduleGenerationResult)
        assert result.status in ("SUCCESS", "FEASIBLE")
        assert result.is_valid is True
        assert result.solver_status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        assert len(result.assignments) == 3
        assert len(result.presentation_assignments) == 3
        assert result.validation_result is not None
        assert result.validation_result.is_valid is True
        assert result.validation_result.total_violations == 0
        assert result.penalty_breakdown is not None
        assert result.execution_time_seconds > 0.0

    def test_generate_schedule_rejects_missing_data_source(self):
        service = ScheduleGenerationService(session=None)
        result = service.generate_schedule(ScheduleGenerationConfig(problem_data=None))

        assert result.status == "ERROR"
        assert result.is_valid is False
        assert any(i.code == "MISSING_DATA_SOURCE" for i in result.issues)


# ==============================================================================
# TASK 3: SOLVER STATUS HANDLING
# ==============================================================================

class TestSolverStatusHandling:
    """Verifies handling of OPTIMAL, FEASIBLE, INFEASIBLE, TIMEOUT, and MODEL_INVALID."""

    def test_feasible_only_mode_reports_feasible_status(self):
        problem_data = create_sample_problem_data(num_exams=2, num_rooms=2, num_slots=2, num_proctors=2)
        service = ScheduleGenerationService()

        config = ScheduleGenerationConfig(
            problem_data=problem_data,
            optimization_enabled=False,
            save_to_database=False,
        )
        result = service.generate_schedule(config)

        assert result.status in ("SUCCESS", "FEASIBLE")
        assert result.is_valid is True
        assert result.validation_result.total_violations == 0
        if result.solver_status == SolverStatus.FEASIBLE:
            assert "feasible but not proven mathematically optimal" in result.message

    def test_infeasible_problem_handled_cleanly(self):
        # 1 exam of 200 students, but largest room has capacity 100.
        # Pre-solve diagnostics will catch it; but even if forced past diagnostics,
        # solver returns INFEASIBLE. Let's create an infeasible configuration:
        # 2 exams sharing a student, only 1 time slot available.
        prob = create_sample_problem_data(num_exams=2, num_rooms=2, num_slots=1, num_proctors=2)
        prob.students = {1: StudentDTO(id=1, student_number="S1", student_name="Alice")}
        prob.student_exams = {1: {1, 2}}
        prob.conflict_matrix = {(1, 2): 1}

        service = ScheduleGenerationService()
        result = service.generate_schedule(ScheduleGenerationConfig(problem_data=prob, save_to_database=False))

        assert result.is_valid is False
        # Caught either by pre-solve pigeonhole diagnostic or by solver as INFEASIBLE
        assert result.status in ("INVALID_INPUT", "INFEASIBLE")
        assert len(result.assignments) == 0

    def test_solver_timeout_handling(self):
        # Using a microscopic timeout to provoke timeout / feasible return
        prob = create_sample_problem_data(num_exams=4, num_rooms=2, num_slots=4, num_proctors=2)
        service = ScheduleGenerationService()

        config = ScheduleGenerationConfig(
            problem_data=prob,
            optimization_enabled=True,
            time_limit_seconds=0.0001,  # Almost instant timeout
            save_to_database=False,
        )
        result = service.generate_schedule(config)
        # Result can be TIMEOUT if no solution found in 0.0001s, or FEASIBLE if first solution found
        if result.status == "TIMEOUT":
            assert result.is_valid is False
            assert result.solver_status == SolverStatus.UNKNOWN
            assert any(i.code == "SOLVER_TIMEOUT" for i in result.issues)


# ==============================================================================
# TASK 4 & 5: CONFLICT / FAILURE REPORTING & PRE-SOLVE DIAGNOSTICS
# ==============================================================================

class TestPreSolveDiagnosticsAndConflicts:
    """Tests detection of data bottlenecks and impossible configurations prior to solving."""

    def test_diagnostic_exam_exceeds_max_room_capacity(self):
        prob = create_sample_problem_data(num_exams=1, num_rooms=1, num_slots=1, num_proctors=1)
        prob.exams[1] = ExamDTO(
            id=1, course_code="CS-BIG", title="Huge Exam", duration_minutes=60, student_count=500, academic_level_id=1
        )
        prob.rooms[1] = RoomDTO(id=1, room_code="HALL-1", capacity=100)

        issues = PreSolveDiagnostics.run_diagnostics(prob)
        assert any(i.code == "EXAM_EXCEEDS_MAX_ROOM_CAPACITY" for i in issues)
        issue = next(i for i in issues if i.code == "EXAM_EXCEEDS_MAX_ROOM_CAPACITY")
        assert issue.category == IssueCategory.CAPACITY_ERROR.value
        assert issue.severity == IssueSeverity.ERROR.value
        assert issue.is_blocking is True
        assert "500" in issue.message

    def test_diagnostic_exam_exceeds_max_slot_duration(self):
        prob = create_sample_problem_data(num_exams=1, num_rooms=1, num_slots=1, num_proctors=1)
        prob.exams[1] = ExamDTO(
            id=1, course_code="CS-LONG", title="Long Exam", duration_minutes=300, student_count=20, academic_level_id=1
        )
        prob.time_slots[1] = TimeSlotDTO(
            id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=120
        )

        issues = PreSolveDiagnostics.run_diagnostics(prob)
        assert any(i.code == "EXAM_EXCEEDS_MAX_SLOT_DURATION" for i in issues)
        issue = next(i for i in issues if i.code == "EXAM_EXCEEDS_MAX_SLOT_DURATION")
        assert issue.category == IssueCategory.CONSTRAINT_ERROR.value
        assert issue.is_blocking is True

    def test_diagnostic_academic_level_pigeonhole_overflow(self):
        # Level 1 has 3 exams, but only 2 slots exist.
        # Under HC3, at most 1 exam per level can occur in a slot.
        prob = create_sample_problem_data(num_exams=3, num_rooms=3, num_slots=2, num_proctors=3)
        prob.academic_level_exams = {1: {1, 2, 3}}
        for e in prob.exams.values():
            object.__setattr__(e, "academic_level_id", 1)

        issues = PreSolveDiagnostics.run_diagnostics(prob)
        assert any(i.code == "ACADEMIC_LEVEL_PIGEONHOLE_OVERFLOW" for i in issues)
        issue = next(i for i in issues if i.code == "ACADEMIC_LEVEL_PIGEONHOLE_OVERFLOW")
        assert issue.is_blocking is True
        assert "Level 1" in issue.message or "LVL-1" in issue.message

    def test_diagnostic_student_pigeonhole_overflow(self):
        # Student 1 enrolled in 3 exams, but only 2 slots exist.
        prob = create_sample_problem_data(num_exams=3, num_rooms=3, num_slots=2, num_proctors=3)
        prob.students = {1: StudentDTO(id=1, student_number="S1", student_name="Zaid")}
        prob.student_exams = {1: {1, 2, 3}}

        issues = PreSolveDiagnostics.run_diagnostics(prob)
        assert any(i.code == "STUDENT_PIGEONHOLE_OVERFLOW" for i in issues)

    def test_diagnostic_contradictory_benchmark_rules(self):
        # Exam 1 and Exam 2 have both COINCIDENCE and EXCLUSION
        prob = create_sample_problem_data(num_exams=2, num_rooms=2, num_slots=2, num_proctors=2)
        prob.coincidence_constraints = [(1, 2)]
        prob.exclusion_constraints = [(1, 2)]

        issues = PreSolveDiagnostics.run_diagnostics(prob)
        assert any(i.code == "CONTRADICTORY_BENCHMARK_RULES" for i in issues)
        issue = next(i for i in issues if i.code == "CONTRADICTORY_BENCHMARK_RULES")
        assert issue.category == IssueCategory.CONSTRAINT_ERROR.value
        assert issue.is_blocking is True

    def test_diagnostic_insufficient_proctor_duty_capacity(self):
        # 4 exams, but only 1 proctor with max_exams = 2
        prob = create_sample_problem_data(num_exams=4, num_rooms=2, num_slots=4, num_proctors=1)
        prob.proctors["P01"] = ProctorDTO(id="P01", proctor_name="Dr. Single", max_exams=2)

        issues = PreSolveDiagnostics.run_diagnostics(prob)
        assert any(i.code == "INSUFFICIENT_PROCTOR_DUTY_CAPACITY" for i in issues)

    def test_workflow_halts_and_returns_invalid_input_on_diagnostics(self):
        # Pre-solve violation halts the pipeline before solver
        prob = create_sample_problem_data(num_exams=1, num_rooms=1, num_slots=1, num_proctors=1)
        prob.exams[1] = ExamDTO(
            id=1, course_code="CS-BIG", title="Huge", duration_minutes=60, student_count=999, academic_level_id=1
        )
        prob.rooms[1] = RoomDTO(id=1, room_code="SMALL", capacity=50)

        service = ScheduleGenerationService()
        result = service.generate_schedule(ScheduleGenerationConfig(problem_data=prob, save_to_database=False))

        assert result.status == "INVALID_INPUT"
        assert result.is_valid is False
        assert result.solver_status == SolverStatus.NOT_SOLVED
        assert len(result.assignments) == 0
        assert any(i.code == "EXAM_EXCEEDS_MAX_ROOM_CAPACITY" for i in result.issues)


# ==============================================================================
# TASK 6, 7 & 8: SCHEDULE PERSISTENCE, HISTORY & REGENERATION
# ==============================================================================

class TestSchedulePersistenceAndHistory:
    """Tests saving schedule runs to database, maintaining run history, and regenerating."""

    @pytest.fixture
    def seeded_db(self, db_session):
        """Seeds minimal entities into the test database."""
        lvl1 = AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1)
        lvl2 = AcademicLevel(id=2, code="LVL-2", name="Year 2", year_number=2)
        e1 = Exam(id=1, course_code="CS-101", title="Intro to CS", duration_minutes=90, student_count=30, academic_level_id=1)
        e2 = Exam(id=2, course_code="CS-201", title="Data Structures", duration_minutes=90, student_count=30, academic_level_id=2)
        r1 = Room(id=1, room_code="HALL-A", capacity=60, penalty=0)
        r2 = Room(id=2, room_code="HALL-B", capacity=60, penalty=5)
        s1 = TimeSlot(id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=120, penalty=0)
        s2 = TimeSlot(id=2, exam_date=date(2026, 6, 1), start_time=time(14, 0), duration_minutes=120, penalty=0)
        p1 = Proctor(id="P01", proctor_name="Dr. Alpha", max_exams=5, is_active=True)
        p2 = Proctor(id="P02", proctor_name="Dr. Beta", max_exams=5, is_active=True)
        pa1 = ProctorAvailability(id=1, proctor_id="P01", time_slot_id=1, available=True)
        pa2 = ProctorAvailability(id=2, proctor_id="P01", time_slot_id=2, available=True)
        pa3 = ProctorAvailability(id=3, proctor_id="P02", time_slot_id=1, available=True)
        pa4 = ProctorAvailability(id=4, proctor_id="P02", time_slot_id=2, available=True)

        db_session.add_all([lvl1, lvl2, e1, e2, r1, r2, s1, s2, p1, p2, pa1, pa2, pa3, pa4])
        db_session.commit()
        return db_session

    def test_schedule_persisted_successfully(self, seeded_db):
        service = ScheduleGenerationService(seeded_db)
        config = ScheduleGenerationConfig(
            term_name="Finals 2026",
            academic_year="2025-2026",
            schedule_name="Initial Run",
            save_to_database=True,
        )
        result = service.generate_schedule(config)

        assert result.status in ("SUCCESS", "FEASIBLE")
        assert result.is_valid is True
        assert result.schedule_id is not None
        assert result.schedule_name == "Initial Run"

        # Verify database record
        saved = seeded_db.get(ExamSchedule, result.schedule_id)
        assert saved is not None
        assert saved.name == "Initial Run"
        assert saved.is_valid is True
        assert saved.conflict_count == 0
        assert len(saved.assignments) == 2

    def test_schedule_regeneration_preserves_history(self, seeded_db):
        service = ScheduleGenerationService(seeded_db)

        # 1. First generation
        res1 = service.generate_schedule(ScheduleGenerationConfig(schedule_name="Run 1"))
        assert res1.schedule_id is not None

        # 2. Regeneration creates a new record
        res2 = service.regenerate_schedule(ScheduleGenerationConfig(schedule_name="Run 2"))
        assert res2.schedule_id is not None
        assert res2.schedule_id != res1.schedule_id

        # 3. Both runs exist in repository history
        retrieval = ScheduleRetrievalService(seeded_db)
        runs = retrieval.list_schedule_runs()
        assert len(runs) >= 2
        run_ids = [r.id for r in runs]
        assert res1.schedule_id in run_ids
        assert res2.schedule_id in run_ids

        # 4. Latest schedule is Run 2
        latest_summary, latest_assignments = retrieval.get_latest_schedule()
        assert latest_summary.id == res2.schedule_id
        assert latest_summary.name == "Run 2"
        assert len(latest_assignments) == 2

    def test_cascade_delete_schedule_removes_assignments(self, seeded_db):
        service = ScheduleGenerationService(seeded_db)
        result = service.generate_schedule(ScheduleGenerationConfig(schedule_name="To Delete"))
        sched_id = result.schedule_id

        retrieval = ScheduleRetrievalService(seeded_db)
        success = retrieval.delete_schedule(sched_id)
        assert success is True

        # Verify schedule and its assignments are gone
        assert seeded_db.get(ExamSchedule, sched_id) is None
        repo = ScheduleRepository(seeded_db)
        assert repo.count_assignments(sched_id) == 0


# ==============================================================================
# TASK 9, 10 & 11: RETRIEVAL, PRESENTATION DTO, GROUPING & SORTING
# ==============================================================================

class TestPresentationGroupingAndRetrieval:
    """Tests presentation DTO construction, multi-criteria grouping, and sorting."""

    @pytest.fixture
    def sample_presentation_assignments(self):
        return [
            ScheduleAssignmentPresentationDTO(
                schedule_id=1,
                exam_id=101,
                course_code="CS-101",
                course_title="Programming I",
                academic_level_code="LVL-1",
                academic_level_name="Level 1",
                exam_date=date(2026, 6, 1),
                start_time=time(9, 0),
                duration_minutes=90,
                room_id=1,
                room_code="HALL-A",
                room_capacity=50,
                student_count=40,
                proctor_id="P01",
                proctor_name="Dr. Alan Turing",
            ),
            ScheduleAssignmentPresentationDTO(
                schedule_id=1,
                exam_id=102,
                course_code="CS-201",
                course_title="Data Structures",
                academic_level_code="LVL-2",
                academic_level_name="Level 2",
                exam_date=date(2026, 6, 1),
                start_time=time(14, 0),
                duration_minutes=90,
                room_id=2,
                room_code="HALL-B",
                room_capacity=50,
                student_count=35,
                proctor_id="P02",
                proctor_name="Dr. Ada Lovelace",
            ),
            ScheduleAssignmentPresentationDTO(
                schedule_id=1,
                exam_id=103,
                course_code="CS-102",
                course_title="Discrete Math",
                academic_level_code="LVL-1",
                academic_level_name="Level 1",
                exam_date=date(2026, 6, 2),
                start_time=time(9, 0),
                duration_minutes=120,
                room_id=1,
                room_code="HALL-A",
                room_capacity=50,
                student_count=45,
                proctor_id="P01",
                proctor_name="Dr. Alan Turing",
            ),
        ]

    def test_presentation_dto_properties(self, sample_presentation_assignments):
        first = sample_presentation_assignments[0]
        assert first.date_str == "2026-06-01"
        assert first.start_time_str == "09:00"
        assert first.proctor_display == "Dr. Alan Turing (P01)"
        d = first.to_dict()
        assert d["course_code"] == "CS-101"
        assert d["room"] == "HALL-A"
        assert d["duration"] == 90

    def test_group_by_date(self, sample_presentation_assignments):
        grouped = ScheduleGrouper.group_by_date(sample_presentation_assignments)
        assert len(grouped) == 2
        assert len(grouped[date(2026, 6, 1)]) == 2
        assert len(grouped[date(2026, 6, 2)]) == 1

    def test_group_by_time_slot(self, sample_presentation_assignments):
        grouped = ScheduleGrouper.group_by_time_slot(sample_presentation_assignments)
        assert len(grouped) == 3
        assert (date(2026, 6, 1), time(9, 0)) in grouped

    def test_group_by_academic_level(self, sample_presentation_assignments):
        grouped = ScheduleGrouper.group_by_academic_level(sample_presentation_assignments)
        assert len(grouped) == 2
        assert len(grouped["LVL-1"]) == 2
        assert len(grouped["LVL-2"]) == 1

    def test_group_by_room(self, sample_presentation_assignments):
        grouped = ScheduleGrouper.group_by_room(sample_presentation_assignments)
        assert len(grouped) == 2
        assert len(grouped["HALL-A"]) == 2
        assert len(grouped["HALL-B"]) == 1

    def test_group_by_proctor(self, sample_presentation_assignments):
        grouped = ScheduleGrouper.group_by_proctor(sample_presentation_assignments)
        assert len(grouped) == 2
        assert len(grouped["P01"]) == 2
        assert len(grouped["P02"]) == 1

    def test_sorting_assignments(self, sample_presentation_assignments):
        sorted_by_course = ScheduleGrouper.sort_assignments(sample_presentation_assignments, by="course")
        assert [a.course_code for a in sorted_by_course] == ["CS-101", "CS-102", "CS-201"]

        sorted_by_room = ScheduleGrouper.sort_assignments(sample_presentation_assignments, by="room")
        assert sorted_by_room[0].room_code == "HALL-A"


# ==============================================================================
# TASK 12: EXPORT FOUNDATION (CSV)
# ==============================================================================

class TestScheduleCSVExport:
    """Tests CSV string and file generation for schedule assignments and run summaries."""

    def test_export_assignments_to_csv_string(self):
        assignments = [
            ScheduleAssignmentPresentationDTO(
                schedule_id=1,
                exam_id=1,
                course_code="CS-101",
                course_title="Computer Science 1",
                academic_level_code="LVL-1",
                academic_level_name="Level 1",
                exam_date=date(2026, 6, 1),
                start_time=time(9, 0),
                duration_minutes=120,
                room_id=1,
                room_code="HALL-1",
                room_capacity=50,
                student_count=40,
                proctor_id="P01",
                proctor_name="Dr. Smith",
            )
        ]
        csv_str = ScheduleExportService.export_assignments_to_csv_string(assignments)
        assert "exam_id,course_code,course_title,academic_level" in csv_str
        assert "1,CS-101,Computer Science 1,LVL-1,2026-06-01,09:00,120,HALL-1,50,40,Dr. Smith (P01)" in csv_str

    def test_export_assignments_to_csv_file(self, tmp_path):
        target_file = tmp_path / "exports" / "test_schedule.csv"
        assignments = [
            ScheduleAssignmentPresentationDTO(
                schedule_id=1,
                exam_id=2,
                course_code="CS-202",
                course_title="Algorithms",
                academic_level_code="LVL-2",
                academic_level_name="Level 2",
                exam_date=date(2026, 6, 2),
                start_time=time(14, 0),
                duration_minutes=90,
                room_id=2,
                room_code="HALL-2",
                room_capacity=60,
                student_count=45,
                proctor_id="P02",
                proctor_name="Dr. Taylor",
            )
        ]
        path = ScheduleExportService.export_assignments_to_csv_file(assignments, target_file)
        assert path.exists()
        content = path.read_text(encoding="utf-8")
        assert "CS-202" in content
        assert "HALL-2" in content

    def test_export_runs_summary_to_csv_string(self):
        runs = [
            ScheduleRunSummaryDTO(
                id=1,
                name="Test Run 1",
                academic_year="2025-2026",
                term="Term 1",
                status="OPTIMAL",
                objective_score=150.0,
                wall_time_seconds=0.452,
                conflict_count=0,
                assignment_count=10,
                created_at="2026-06-01 10:00:00",
                is_valid=True,
                optimization_enabled=True,
                notes="Initial test",
            )
        ]
        csv_str = ScheduleExportService.export_runs_summary_to_csv_string(runs)
        assert "id,name,academic_year,term,status,objective_score" in csv_str
        assert "1,Test Run 1,2025-2026,Term 1,OPTIMAL,150.0,0.4520,0,10" in csv_str


# ==============================================================================
# TASK 13 & 14: END-TO-END TESTS & FAILURE / ROLLBACK HANDLING
# ==============================================================================

class TestEndToEndAndFailureHandling:
    """Validates complete integration lifecycle from DB to Export, and failure protections."""

    def test_complete_end_to_end_lifecycle(self, db_session):
        """
        Full lifecycle:
        Database Setup → SchedulingDataService → ScheduleGenerationService → Solver
        → Independent Validator → Database Persistence → RetrievalService
        → Grouping → CSV Export
        """
        # 1. Populate database
        lvl = AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1)
        e1 = Exam(id=1, course_code="CS-101", title="Intro", duration_minutes=90, student_count=20, academic_level_id=1)
        e2 = Exam(id=2, course_code="CS-102", title="Math", duration_minutes=90, student_count=20, academic_level_id=1)
        r1 = Room(id=1, room_code="HALL-1", capacity=50, penalty=0)
        s1 = TimeSlot(id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=120, penalty=0)
        s2 = TimeSlot(id=2, exam_date=date(2026, 6, 1), start_time=time(14, 0), duration_minutes=120, penalty=0)
        p1 = Proctor(id="P01", proctor_name="Dr. One", max_exams=5, is_active=True)
        pa1 = ProctorAvailability(id=1, proctor_id="P01", time_slot_id=1, available=True)
        pa2 = ProctorAvailability(id=2, proctor_id="P01", time_slot_id=2, available=True)

        db_session.add_all([lvl, e1, e2, r1, s1, s2, p1, pa1, pa2])
        db_session.commit()

        # 2. Execute Generation Service
        gen_svc = ScheduleGenerationService(db_session)
        gen_result = gen_svc.generate_schedule(
            ScheduleGenerationConfig(
                term_name="Spring 2026",
                academic_year="2025-2026",
                schedule_name="E2E Spring Schedule",
                optimization_enabled=True,
                save_to_database=True,
            )
        )

        # 3. Assert Generation Result
        assert gen_result.is_valid is True
        assert gen_result.status in ("SUCCESS", "FEASIBLE")
        assert gen_result.schedule_id is not None
        assert gen_result.validation_result.total_violations == 0
        assert len(gen_result.assignments) == 2

        # 4. Retrieve via ScheduleRetrievalService
        retrieval = ScheduleRetrievalService(db_session)
        summary, pres_assignments = retrieval.get_schedule_with_assignments(gen_result.schedule_id)
        assert summary.id == gen_result.schedule_id
        assert summary.status in ("OPTIMAL", "FEASIBLE")
        assert len(pres_assignments) == 2

        # 5. Verify Grouping
        grouped_by_room = retrieval.group_by_room(pres_assignments)
        assert "HALL-1" in grouped_by_room
        assert len(grouped_by_room["HALL-1"]) == 2

        # 6. Verify Export
        csv_out = ScheduleExportService.export_assignments_to_csv_string(pres_assignments)
        assert "CS-101" in csv_out
        assert "CS-102" in csv_out
        assert "HALL-1" in csv_out

    def test_persistence_failure_triggers_clean_rollback(self, db_session, monkeypatch):
        """Simulates an error during database persistence to confirm no corrupt schedule is saved."""
        prob = create_sample_problem_data(num_exams=2, num_rooms=2, num_slots=2, num_proctors=2)
        service = ScheduleGenerationService(db_session)

        # Monkeypatch save_schedule_with_assignments to raise an exception
        def mock_failing_save(schedule, assignments):
            raise RuntimeError("Simulated database write error")

        monkeypatch.setattr(service.schedule_repo, "save_schedule_with_assignments", mock_failing_save)

        result = service.generate_schedule(
            ScheduleGenerationConfig(problem_data=prob, save_to_database=True)
        )

        assert result.status == "ERROR"
        assert result.is_valid is False
        assert any(i.code == "DATABASE_PERSISTENCE_ERROR" for i in result.issues)

        # Invariant: No ExamSchedule record must exist in the database
        assert db_session.query(ExamSchedule).count() == 0

    def test_invalid_schedule_is_never_saved_as_valid(self, db_session, monkeypatch):
        """
        Forces the solver result to produce an invalid schedule, verifying that
        post-solution validation halts persistence and reports failure.
        """
        prob = create_sample_problem_data(num_exams=2, num_rooms=2, num_slots=2, num_proctors=2)
        service = ScheduleGenerationService(db_session)

        # Monkeypatch solver to return an assignment with duplicate room collision (violating HC1)
        original_solve = SchedulingSolver.solve

        def mock_broken_solve(self, problem_data):
            res = original_solve(self, problem_data)
            # Deliberately modify assignments to create a collision in Room 1, Slot 1
            bad_assignments = [
                ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P01"),
                ExamAssignment(exam_id=2, time_slot_id=1, room_id=1, proctor_id="P02"),
            ]
            res.assignments = bad_assignments
            return res

        monkeypatch.setattr(SchedulingSolver, "solve", mock_broken_solve)

        result = service.generate_schedule(
            ScheduleGenerationConfig(problem_data=prob, save_to_database=True)
        )

        # Must be rejected!
        assert result.status == "FAILED"
        assert result.is_valid is False
        assert result.validation_result.is_valid is False
        assert result.validation_result.total_violations > 0
        assert any(i.code == "HC1_ROOM_COLLISION" for i in result.issues)

        # Invariant: The invalid schedule must NEVER be committed to the database
        assert db_session.query(ExamSchedule).count() == 0
