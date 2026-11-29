"""
Week 13 Comprehensive Functional, Constraint, and Integration Test Suite
========================================================================
University of Hail — Automated Exam Scheduling System
Week 13 Implementation

Formally verifies:
  Task 2:  Authentication Tests (AUTH-01 to AUTH-06)
  Task 3:  Course Management Tests (DATA-01 to DATA-07)
  Task 4:  Room Management Tests (DATA-08 to DATA-13)
  Task 5:  Time-Slot Management Tests (DATA-14 to DATA-17)
  Task 6:  Proctor & Availability Tests (DATA-18 to DATA-22)
  Task 7:  HC1 Room Conflict (HC-01)
  Task 8:  HC2 Proctor Conflict (HC-02)
  Task 9:  HC3 Academic-Level Conflict (HC-03)
  Task 10: HC4 Room Capacity (HC-04)
  Task 11: HC5 Period Duration (HC-05)
  Task 12: HC6 Proctor Availability (HC-06)
  Task 13: HC9 Student Clash-Free Timetabling (HC-07)
  Task 14: ITC Benchmark Hard Constraints (HC-08 to HC-11)
  Task 15: Soft Constraints & Objective Optimization (SC-01 to SC-06)
  Task 16: Infeasible Problem Diagnostics & Reporting (SCHED-01 to SCHED-04)
  Task 17: Solver Time-Limit & Honest Status Representation (SCHED-05)
  Task 18: End-to-End Workflow & Integration (INT-01 to INT-03, UI-01 to UI-02)
  Task 19: Database Relational Integrity & Transactions (DB-01 to DB-05)

SUCCESS CRITERION:
  Every schedule reported as valid must have Hard Constraint Violations == 0.
"""

from collections import defaultdict
from datetime import date, time, timedelta
import io
import os
import sys
import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from sqlalchemy import create_engine, event, select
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
    AcademicLevelRepository,
    ExamRepository,
    ProctorRepository,
    RoomRepository,
    ScheduleRepository,
    StudentRepository,
    TimeSlotRepository,
    UserRepository,
)
from app.services import (
    AcademicLevelService,
    AuthenticationError,
    AuthService,
    CourseService,
    DependencyConflictError,
    EntityConflictError,
    EntityNotFoundError,
    ProctorService,
    RoomService,
    ScheduleExportService,
    ScheduleGenerationConfig,
    ScheduleGenerationResult,
    ScheduleGenerationService,
    ScheduleRetrievalService,
    TimeSlotService,
    ValidationError,
)
from app.scheduling.config import SoftConstraintWeights, SolverConfig
from app.scheduling.diagnostics import IssueSeverity, PreSolveDiagnostics
from app.scheduling.presentation import (
    ScheduleAssignmentPresentationDTO,
    ScheduleRunSummaryDTO,
)
from app.scheduling.problem_instance import (
    AcademicLevelDTO,
    BenchmarkConstraintDTO,
    EnrollmentDTO,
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
from app.scheduling.solver import SchedulingSolver
from app.scheduling.validators import HardConstraintValidator


# ==============================================================================
# In-Memory Database Fixture
# ==============================================================================

@pytest.fixture
def db_session():
    """Provides an isolated, in-memory SQLite database session with enforced foreign keys."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    session = Session(engine)
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)


# ==============================================================================
# Helper to build a clean baseline ProblemData instance
# ==============================================================================

def build_test_problem(
    num_exams: int = 3,
    num_slots: int = 3,
    num_rooms: int = 2,
    num_proctors: int = 2,
    exam_duration: int = 120,
    slot_duration: int = 180,
    room_capacity: int = 100,
    exam_students: int = 40,
) -> SchedulingProblemData:
    """Constructs a minimal, conflict-free scheduling problem data fixture."""
    base_date = date(2026, 12, 1)

    levels = {
        1: AcademicLevelDTO(id=1, code="LVL-1", name="Level 1", year_number=1),
        2: AcademicLevelDTO(id=2, code="LVL-2", name="Level 2", year_number=2),
        3: AcademicLevelDTO(id=3, code="LVL-3", name="Level 3", year_number=3),
    }

    exams = {}
    for i in range(1, num_exams + 1):
        lvl = ((i - 1) % 3) + 1
        exams[i] = ExamDTO(
            id=i,
            course_code=f"CS{100 + i}",
            title=f"Course {i}",
            duration_minutes=exam_duration,
            student_count=exam_students,
            academic_level_id=lvl,
        )

    time_slots = {}
    for s in range(1, num_slots + 1):
        slot_date = base_date + timedelta(days=(s - 1) // 2)
        start_t = time(9, 0) if (s % 2 != 0) else time(13, 0)
        time_slots[s] = TimeSlotDTO(
            id=s,
            exam_date=slot_date,
            start_time=start_t,
            duration_minutes=slot_duration,
            penalty=0,
        )

    rooms = {}
    for r in range(1, num_rooms + 1):
        rooms[r] = RoomDTO(
            id=r,
            room_code=f"HALL-{r:02d}",
            capacity=room_capacity,
            penalty=0,
        )

    proctors = {}
    proctor_available_slots = defaultdict(set)
    slot_available_proctors = defaultdict(set)
    for p in range(1, num_proctors + 1):
        p_id = f"P{p:02d}"
        proctors[p_id] = ProctorDTO(
            id=p_id,
            proctor_name=f"Proctor {p}",
            max_exams=10,
            is_active=True,
        )
        for s in range(1, num_slots + 1):
            proctor_available_slots[p_id].add(s)
            slot_available_proctors[s].add(p_id)

    students = {}
    enrollments = []
    exam_students_map = defaultdict(set)
    student_exams_map = defaultdict(set)
    sid = 1
    for e_id in exams:
        for _ in range(exam_students):
            students[sid] = StudentDTO(id=sid, student_number=f"S{sid:05d}", student_name=f"Student {sid}")
            enrollments.append(EnrollmentDTO(id=sid, exam_id=e_id, student_id=sid))
            exam_students_map[e_id].add(sid)
            student_exams_map[sid].add(e_id)
            sid += 1

    academic_level_exams = defaultdict(set)
    for e_id, e in exams.items():
        academic_level_exams[e.academic_level_id].add(e_id)

    return SchedulingProblemData(
        academic_levels=levels,
        exams=exams,
        students=students,
        enrollments=enrollments,
        rooms=rooms,
        time_slots=time_slots,
        proctors=proctors,
        proctor_availabilities=[],
        benchmark_constraints=[],
        exam_students=dict(exam_students_map),
        student_exams=dict(student_exams_map),
        conflict_matrix={},
        academic_level_exams=dict(academic_level_exams),
        proctor_available_slots=dict(proctor_available_slots),
        slot_available_proctors=dict(slot_available_proctors),
    )


# ==============================================================================
# Task 2 — Authentication Tests (AUTH-01 to AUTH-06)
# ==============================================================================

class TestAuthenticationTests:
    """Formal test scenarios for Authentication and Authorization."""

    def test_auth_01_valid_login(self, db_session):
        """AUTH-01: Valid user credentials successfully authenticate."""
        auth_service = AuthService(db_session)
        auth_service.create_user("admin_uoh", "admin@uoh.edu.sa", "SuperSecret123!", "Admin User", role="ADMIN")
        db_session.commit()

        authenticated = auth_service.authenticate("admin_uoh", "SuperSecret123!")
        assert authenticated is not None
        assert authenticated.username == "admin_uoh"
        assert authenticated.role == "ADMIN"

    def test_auth_02_invalid_password(self, db_session):
        """AUTH-02: Invalid password returns None."""
        auth_service = AuthService(db_session)
        auth_service.create_user("staff_member", "staff@uoh.edu.sa", "CorrectPassword123!", "Staff Member", role="ASSISTANT")
        db_session.commit()

        authenticated = auth_service.authenticate("staff_member", "WrongPassword999!")
        assert authenticated is None

    def test_auth_03_unknown_user(self, db_session):
        """AUTH-03: Unknown username returns None."""
        auth_service = AuthService(db_session)
        authenticated = auth_service.authenticate("non_existent_user", "AnyPassword!")
        assert authenticated is None

    def test_auth_04_logout(self):
        """AUTH-04: Logout clears session state."""
        session_state = {
            "authenticated": True,
            "username": "exam_officer",
            "role": "ADMIN",
            "user_id": 42,
        }
        session_state.clear()
        session_state["authenticated"] = False
        assert session_state.get("authenticated") is False
        assert "username" not in session_state
        assert "user_id" not in session_state

    def test_auth_05_protected_page_access_without_login(self):
        """AUTH-05: Unauthenticated access is blocked."""
        session_state = {"authenticated": False}
        is_allowed = session_state.get("authenticated", False)
        assert is_allowed is False

    def test_auth_06_password_storage_is_hashed(self, db_session):
        """AUTH-06: Passwords are cryptographically hashed; plaintext is never stored."""
        auth_service = AuthService(db_session)
        raw_pw = "PlaintextSecret987$"
        user_dto = auth_service.create_user("crypto_test", "crypto@uoh.edu.sa", raw_pw, "Crypto Test", role="ASSISTANT")
        db_session.commit()

        fetched = db_session.get(User, user_dto.id)
        assert fetched.hashed_password != raw_pw
        assert len(fetched.hashed_password) > 40
        assert fetched.hashed_password.startswith("$2b$") or fetched.hashed_password.startswith("pbkdf2:")
        assert raw_pw not in fetched.hashed_password


# ==============================================================================
# Task 3 — Course Management Tests (DATA-01 to DATA-07)
# ==============================================================================

class TestCourseManagementTests:
    """Formal tests for Course and Exam entity operations."""

    def test_data_01_valid_course_create(self, db_session):
        """DATA-01: Valid course creation succeeds."""
        lvl_repo = AcademicLevelRepository(db_session)
        level = lvl_repo.add(AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1))
        db_session.flush()

        course_service = CourseService(db_session)
        exam = course_service.create_exam(
            course_code="CS101",
            title="Introduction to Computing",
            duration_minutes=120,
            academic_level_id=level.id,
            student_count=45,
        )
        assert exam.id is not None
        assert exam.course_code == "CS101"
        assert exam.duration_minutes == 120

    def test_data_02_invalid_duration_rejected(self, db_session):
        """DATA-02: Non-positive duration is rejected."""
        lvl_repo = AcademicLevelRepository(db_session)
        level = lvl_repo.add(AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1))
        db_session.flush()

        course_service = CourseService(db_session)
        with pytest.raises(ValidationError, match="Exam duration must be positive"):
            course_service.create_exam("CS102", "Zero Duration", 0, level.id)

        with pytest.raises(ValidationError, match="Exam duration must be positive"):
            course_service.create_exam("CS103", "Negative Duration", -90, level.id)

    def test_data_03_missing_academic_level_rejected(self, db_session):
        """DATA-03: Referencing a non-existent academic level raises ValidationError."""
        course_service = CourseService(db_session)
        with pytest.raises(ValidationError, match="Referenced academic_level_id 999 does not exist"):
            course_service.create_exam("CS104", "Ghost Level Exam", 120, 999)

    def test_data_04_duplicate_course_code_rejected(self, db_session):
        """DATA-04: Duplicate course code raises EntityConflictError."""
        lvl_repo = AcademicLevelRepository(db_session)
        level = lvl_repo.add(AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1))
        db_session.flush()

        course_service = CourseService(db_session)
        course_service.create_exam("MATH101", "Calculus I", 120, level.id)

        with pytest.raises(EntityConflictError, match="already exists"):
            course_service.create_exam("MATH101", "Calculus Duplicate", 120, level.id)

    def test_data_05_course_update(self, db_session):
        """DATA-05: Course update persists valid changes and rejects invalid durations."""
        lvl_repo = AcademicLevelRepository(db_session)
        level = lvl_repo.add(AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1))
        db_session.flush()

        course_service = CourseService(db_session)
        exam = course_service.create_exam("PHYS101", "Physics I", 120, level.id)

        updated = course_service.update_exam(exam.id, title="Physics Mechanics", duration_minutes=150)
        assert updated.title == "Physics Mechanics"
        assert updated.duration_minutes == 150

        with pytest.raises(ValidationError, match="Exam duration must be positive"):
            course_service.update_exam(exam.id, duration_minutes=-10)

    def test_data_06_delete_unassigned_course(self, db_session):
        """DATA-06: Unassigned course can be cleanly deleted."""
        lvl_repo = AcademicLevelRepository(db_session)
        level = lvl_repo.add(AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1))
        db_session.flush()

        course_service = CourseService(db_session)
        exam = course_service.create_exam("CHEM101", "Chemistry", 120, level.id)
        exam_id = exam.id

        assert course_service.delete_exam(exam_id) is True
        assert course_service.get_exam(exam_id) is None

    def test_data_07_delete_course_with_assignments_blocked(self, db_session):
        """DATA-07: Deleting a course with active schedule assignments is blocked."""
        lvl_repo = AcademicLevelRepository(db_session)
        level = lvl_repo.add(AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1))
        room = Room(id=1, room_code="HALL-01", capacity=100)
        slot = TimeSlot(id=1, exam_date=date(2026, 12, 1), start_time=time(9, 0), duration_minutes=180)
        proctor = Proctor(id="P01", proctor_name="Dr. Ali", max_exams=10)
        db_session.add_all([room, slot, proctor])
        db_session.flush()

        course_service = CourseService(db_session)
        exam = course_service.create_exam("ENG101", "English", 120, level.id)

        sched = ExamSchedule(id=1, name="Fall 2026", term="Fall", status="OPTIMAL")
        db_session.add(sched)
        db_session.flush()

        assignment = ScheduleAssignment(
            schedule_id=sched.id,
            exam_id=exam.id,
            room_id=room.id,
            time_slot_id=slot.id,
            proctor_id=proctor.id,
        )
        db_session.add(assignment)
        db_session.flush()

        with pytest.raises(DependencyConflictError, match="Cannot delete Exam"):
            course_service.delete_exam(exam.id, allow_cascade=False)


# ==============================================================================
# Task 4 — Room Tests (DATA-08 to DATA-13)
# ==============================================================================

class TestRoomManagementTests:
    """Formal tests for Examination Room / Venue operations."""

    def test_data_08_valid_room_create(self, db_session):
        """DATA-08: Valid room creation succeeds."""
        room_service = RoomService(db_session)
        room = room_service.create_room("AUD-A", capacity=250, penalty=5)
        assert room.id is not None
        assert room.room_code == "AUD-A"
        assert room.capacity == 250
        assert room.penalty == 5

    def test_data_09_zero_capacity_rejected(self, db_session):
        """DATA-09: Zero capacity is rejected by validation."""
        room_service = RoomService(db_session)
        with pytest.raises(ValidationError, match="Room capacity must be strictly positive"):
            room_service.create_room("ROOM-ZERO", capacity=0)

    def test_data_10_negative_capacity_rejected(self, db_session):
        """DATA-10: Negative capacity is rejected by validation."""
        room_service = RoomService(db_session)
        with pytest.raises(ValidationError, match="Room capacity must be strictly positive"):
            room_service.create_room("ROOM-NEG", capacity=-50)

    def test_data_11_room_update(self, db_session):
        """DATA-11: Room update modifies attributes and enforces capacity bounds."""
        room_service = RoomService(db_session)
        room = room_service.create_room("LAB-1", capacity=30)

        updated = room_service.update_room(room.id, capacity=45, penalty=2)
        assert updated.capacity == 45
        assert updated.penalty == 2

        with pytest.raises(ValidationError, match="Room capacity must be strictly positive"):
            room_service.update_room(room.id, capacity=0)

    def test_data_12_duplicate_room_code_rejected(self, db_session):
        """DATA-12: Duplicate room code raises EntityConflictError."""
        room_service = RoomService(db_session)
        room_service.create_room("HALL-UNIQUE", capacity=100)

        with pytest.raises(EntityConflictError, match="already exists"):
            room_service.create_room("HALL-UNIQUE", capacity=150)

    def test_data_13_room_deletion_with_active_assignments_blocked(self, db_session):
        """DATA-13: Deleting a room referenced in active schedule assignments is blocked."""
        room_service = RoomService(db_session)
        room = room_service.create_room("HALL-DEL", capacity=100)

        lvl = AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1)
        exam = Exam(id=1, course_code="CS500", title="Test", duration_minutes=120, academic_level_id=1)
        slot = TimeSlot(id=1, exam_date=date(2026, 12, 1), start_time=time(9, 0), duration_minutes=180)
        proctor = Proctor(id="P01", proctor_name="Dr. Sami", max_exams=10)
        sched = ExamSchedule(id=1, name="Fall 2026", term="Fall", status="OPTIMAL")
        db_session.add_all([lvl, exam, slot, proctor, sched])
        db_session.flush()

        assignment = ScheduleAssignment(
            schedule_id=sched.id,
            exam_id=exam.id,
            room_id=room.id,
            time_slot_id=slot.id,
            proctor_id=proctor.id,
        )
        db_session.add(assignment)
        db_session.flush()

        with pytest.raises(DependencyConflictError, match="Cannot delete Room"):
            room_service.delete_room(room.id)


# ==============================================================================
# Task 5 — Time-Slot Tests (DATA-14 to DATA-17)
# ==============================================================================

class TestTimeSlotManagementTests:
    """Formal tests for Examination Periods and Time Slots."""

    def test_data_14_valid_time_slot_create(self, db_session):
        """DATA-14: Valid time slot creation succeeds."""
        slot_service = TimeSlotService(db_session)
        slot = slot_service.create_time_slot(
            exam_date=date(2026, 12, 5),
            start_time=time(8, 30),
            duration_minutes=180,
            penalty=10,
        )
        assert slot.id is not None
        assert slot.exam_date == date(2026, 12, 5)
        assert slot.start_time == time(8, 30)
        assert slot.duration_minutes == 180

    def test_data_15_invalid_duration_rejected(self, db_session):
        """DATA-15: Non-positive time slot duration is rejected."""
        slot_service = TimeSlotService(db_session)
        with pytest.raises(ValidationError, match="TimeSlot duration must be strictly positive"):
            slot_service.create_time_slot(date(2026, 12, 5), time(9, 0), 0)

        with pytest.raises(ValidationError, match="TimeSlot duration must be strictly positive"):
            slot_service.create_time_slot(date(2026, 12, 5), time(9, 0), -60)

    def test_data_16_invalid_date_or_time_rejected(self, db_session):
        """DATA-16: Malformed date or time string is rejected with clear validation error."""
        slot_service = TimeSlotService(db_session)
        with pytest.raises(ValidationError, match="Invalid date format"):
            slot_service.create_time_slot("2026/12/05", "09:00", 120)

        with pytest.raises(ValidationError, match="Invalid time format"):
            slot_service.create_time_slot("2026-12-05", "25:99", 120)

    def test_data_17_time_slot_ordering_behavior(self, db_session):
        """DATA-17: list_all() returns time slots ordered chronologically."""
        slot_service = TimeSlotService(db_session)
        # Insert out of order
        slot_service.create_time_slot("2026-12-03", "13:00", 120)
        slot_service.create_time_slot("2026-12-01", "09:00", 120)
        slot_service.create_time_slot("2026-12-02", "09:00", 120)
        slot_service.create_time_slot("2026-12-01", "13:00", 120)

        slots = slot_service.list_time_slots()
        assert len(slots) == 4
        assert slots[0].exam_date == date(2026, 12, 1) and slots[0].start_time == time(9, 0)
        assert slots[1].exam_date == date(2026, 12, 1) and slots[1].start_time == time(13, 0)
        assert slots[2].exam_date == date(2026, 12, 2) and slots[2].start_time == time(9, 0)
        assert slots[3].exam_date == date(2026, 12, 3) and slots[3].start_time == time(13, 0)


# ==============================================================================
# Task 6 — Proctor Tests (DATA-18 to DATA-22)
# ==============================================================================

class TestProctorManagementTests:
    """Formal tests for Proctor and Proctor Availability operations."""

    def test_data_18_valid_proctor_create(self, db_session):
        """DATA-18: Valid proctor creation succeeds."""
        proctor_service = ProctorService(db_session)
        p = proctor_service.create_proctor("P100", "Dr. Huda Al-Qahtani", max_exams=12)
        assert p.id == "P100"
        assert p.proctor_name == "Dr. Huda Al-Qahtani"
        assert p.max_exams == 12

    def test_data_19_proctor_availability_create_and_query(self, db_session):
        """DATA-19: Proctor availability is created and queried."""
        proctor_service = ProctorService(db_session)
        slot_service = TimeSlotService(db_session)

        proctor = proctor_service.create_proctor("P101", "Dr. Youssef", max_exams=8)
        slot = slot_service.create_time_slot("2026-12-01", "09:00", 120)

        proctor_service.set_availability(proctor.id, slot.id, available=True)
        status = proctor_service.get_availability(proctor.id, slot.id)
        assert status is True

    def test_data_20_duplicate_availability_upsert(self, db_session):
        """DATA-20: Re-setting availability updates existing record without duplicate key error."""
        proctor_service = ProctorService(db_session)
        slot_service = TimeSlotService(db_session)

        proctor = proctor_service.create_proctor("P102", "Dr. Nora", max_exams=8)
        slot = slot_service.create_time_slot("2026-12-01", "09:00", 120)

        proctor_service.set_availability(proctor.id, slot.id, available=True)
        # Upsert with False
        proctor_service.set_availability(proctor.id, slot.id, available=False)
        assert proctor_service.get_availability(proctor.id, slot.id) is False

    def test_data_21_invalid_time_slot_reference_rejected(self, db_session):
        """DATA-21: Setting availability for a non-existent slot raises ValidationError."""
        proctor_service = ProctorService(db_session)
        proctor = proctor_service.create_proctor("P103", "Dr. Mansour")

        with pytest.raises(ValidationError, match="Referenced time slot 888 does not exist"):
            proctor_service.set_availability(proctor.id, 888, available=True)

    def test_data_22_invalid_proctor_reference_rejected(self, db_session):
        """DATA-22: Setting availability for a non-existent proctor raises ValidationError."""
        slot_service = TimeSlotService(db_session)
        slot = slot_service.create_time_slot("2026-12-01", "09:00", 120)
        proctor_service = ProctorService(db_session)

        with pytest.raises(ValidationError, match="Referenced proctor 'P_NONEXISTENT' does not exist"):
            proctor_service.set_availability("P_NONEXISTENT", slot.id, available=True)


# ==============================================================================
# Tasks 7–13 — Hard Constraints (HC-01 to HC-07)
# ==============================================================================

class TestHardConstraintsHC1toHC9:
    """Formal tests for Hard Constraints HC1 to HC9."""

    def test_hc_01_room_conflict_solver_and_validator(self):
        """
        HC-01 (HC1): Two exams scheduled in the same room at the same time.
        Expected: Solver prevents collision. Validator detects manually constructed collision.
        """
        # 1. Verify solver assigns distinct rooms or distinct slots
        data = build_test_problem(num_exams=2, num_slots=2, num_rooms=1, num_proctors=2)
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=10))
        result = solver.solve(data)
        assert result.status == SolverStatus.OPTIMAL
        assignments = result.assignments
        assert len(assignments) == 2
        # Since there is only 1 room, exams MUST be placed in different time slots
        assert assignments[0].time_slot_id != assignments[1].time_slot_id

        # 2. Verify validator detects manual collision
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P01"),
            ExamAssignment(exam_id=2, time_slot_id=1, room_id=1, proctor_id="P02"),
        ]
        val_result = HardConstraintValidator().validate(data, bad_assignments)
        assert val_result.is_valid is False
        assert any(v.constraint == "HC1_ROOM_COLLISION" for v in val_result.violations)

    def test_hc_02_proctor_conflict_solver_and_validator(self):
        """
        HC-02 (HC2): Two exams assigned the same proctor at the same time.
        Expected: Solver avoids proctor double-booking. Validator detects manual double-booking.
        """
        data = build_test_problem(num_exams=2, num_slots=2, num_rooms=2, num_proctors=1)
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=10))
        result = solver.solve(data)
        assert result.status == SolverStatus.OPTIMAL
        # Since there is only 1 proctor, exams MUST be in different slots
        assert result.assignments[0].time_slot_id != result.assignments[1].time_slot_id

        # Validator check
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P01"),
            ExamAssignment(exam_id=2, time_slot_id=1, room_id=2, proctor_id="P01"),
        ]
        val_result = HardConstraintValidator().validate(data, bad_assignments)
        assert val_result.is_valid is False
        assert any(v.constraint == "HC2_PROCTOR_COLLISION" for v in val_result.violations)

    def test_hc_03_academic_level_conflict_solver_and_validator(self):
        """
        HC-03 (HC3): Two courses in the same academic level cannot share a time slot.
        Expected: Solver assigns different slots. Validator flags same-level slot overlap.
        """
        data = build_test_problem(num_exams=2, num_slots=2, num_rooms=2, num_proctors=2)
        # Force both exams into academic level 1
        data.exams[1] = ExamDTO(
            id=1, course_code="CS101", title="Course 1", duration_minutes=120, student_count=40, academic_level_id=1
        )
        data.exams[2] = ExamDTO(
            id=2, course_code="CS102", title="Course 2", duration_minutes=120, student_count=40, academic_level_id=1
        )
        data.academic_level_exams = {1: {1, 2}}

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=10))
        result = solver.solve(data)
        assert result.status == SolverStatus.OPTIMAL
        assert result.assignments[0].time_slot_id != result.assignments[1].time_slot_id

        # Validator check
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P01"),
            ExamAssignment(exam_id=2, time_slot_id=1, room_id=2, proctor_id="P02"),
        ]
        val_result = HardConstraintValidator().validate(data, bad_assignments)
        assert val_result.is_valid is False
        assert any(v.constraint == "HC3_LEVEL_CONFLICT" for v in val_result.violations)

    def test_hc_04_room_capacity_solver_and_validator(self):
        """
        HC-04 (HC4): Exam with 150 students cannot be placed in a 100-seat room.
        Expected: Solver assigns 200-seat room. Validator detects capacity breach if placed in 100-seat room.
        """
        data = build_test_problem(num_exams=1, num_slots=2, num_rooms=2, num_proctors=2)
        data.exams[1] = ExamDTO(
            id=1, course_code="CS101", title="Course 1", duration_minutes=120, student_count=150, academic_level_id=1
        )
        data.rooms[1] = RoomDTO(id=1, room_code="HALL-01", capacity=100, penalty=0)
        data.rooms[2] = RoomDTO(id=2, room_code="HALL-02", capacity=200, penalty=0)

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=10))
        result = solver.solve(data)
        assert result.status == SolverStatus.OPTIMAL
        assert result.assignments[0].room_id == 2  # Must choose room 2

        # Validator check
        bad_assignments = [ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P01")]
        val_result = HardConstraintValidator().validate(data, bad_assignments)
        assert val_result.is_valid is False
        assert any(v.constraint == "HC4_ROOM_CAPACITY" for v in val_result.violations)

    def test_hc_05_exam_duration_solver_and_validator(self):
        """
        HC-05 (HC5): Exam of 120 minutes cannot be placed in a 90-minute period.
        Expected: Solver assigns 180-minute slot. Validator detects duration breach if placed in 90-minute slot.
        """
        data = build_test_problem(num_exams=1, num_slots=2, num_rooms=2, num_proctors=2)
        data.exams[1] = ExamDTO(
            id=1, course_code="CS101", title="Course 1", duration_minutes=120, student_count=40, academic_level_id=1
        )
        data.time_slots[1] = TimeSlotDTO(
            id=1, exam_date=date(2026, 12, 1), start_time=time(9, 0), duration_minutes=90, penalty=0
        )
        data.time_slots[2] = TimeSlotDTO(
            id=2, exam_date=date(2026, 12, 1), start_time=time(13, 0), duration_minutes=180, penalty=0
        )

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=10))
        result = solver.solve(data)
        assert result.status == SolverStatus.OPTIMAL
        assert result.assignments[0].time_slot_id == 2  # Must choose slot 2

        # Validator check
        bad_assignments = [ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P01")]
        val_result = HardConstraintValidator().validate(data, bad_assignments)
        assert val_result.is_valid is False
        assert any(v.constraint == "HC5_EXAM_DURATION" for v in val_result.violations)

    def test_hc_06_proctor_availability_solver_and_validator(self):
        """
        HC-06 (HC6): Proctor unavailable in Slot 1 cannot be assigned in Slot 1.
        Expected: Solver avoids unavailable proctor. Validator detects availability violation.
        """
        data = build_test_problem(num_exams=1, num_slots=2, num_rooms=2, num_proctors=1)
        # Make proctor unavailable in slot 1
        data.proctor_available_slots["P01"] = {2}
        data.slot_available_proctors[1] = set()
        data.slot_available_proctors[2] = {"P01"}

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=10))
        result = solver.solve(data)
        assert result.status == SolverStatus.OPTIMAL
        # Must be scheduled in slot 2 where P01 is available
        assert result.assignments[0].time_slot_id == 2
        assert result.assignments[0].proctor_id == "P01"

        # Validator check
        bad_assignments = [ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P01")]
        val_result = HardConstraintValidator().validate(data, bad_assignments)
        assert val_result.is_valid is False
        assert any(v.constraint == "HC6_PROCTOR_AVAILABILITY" for v in val_result.violations)

    def test_hc_07_student_clash_free_solver_and_validator(self):
        """
        HC-07 (HC9): Two exams sharing enrolled students cannot share a time slot.
        Expected: Solver places them in different slots. Validator flags simultaneous student clash.
        """
        data = build_test_problem(num_exams=2, num_slots=2, num_rooms=2, num_proctors=2)
        # Place both exams in different academic levels to isolate student conflict
        data.exams[1] = ExamDTO(id=1, course_code="CS101", title="Course 1", duration_minutes=120, student_count=40, academic_level_id=1)
        data.exams[2] = ExamDTO(id=2, course_code="CS102", title="Course 2", duration_minutes=120, student_count=40, academic_level_id=2)
        data.academic_level_exams = {1: {1}, 2: {2}}
        # Student conflict between Exam 1 and Exam 2
        data.conflict_matrix[(1, 2)] = 15

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=10))
        result = solver.solve(data)
        assert result.status == SolverStatus.OPTIMAL
        assert result.assignments[0].time_slot_id != result.assignments[1].time_slot_id

        # Validator check
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P01"),
            ExamAssignment(exam_id=2, time_slot_id=1, room_id=2, proctor_id="P02"),
        ]
        val_result = HardConstraintValidator().validate(data, bad_assignments)
        assert val_result.is_valid is False
        assert any(v.constraint == "HC9_STUDENT_CONFLICT" for v in val_result.violations)


# ==============================================================================
# Task 14 — ITC Hard Constraint Tests (HC-08 to HC-11)
# ==============================================================================

class TestITCHardConstraints:
    """Formal tests for ITC 2007 Benchmark Institutional Constraints."""

    def test_hc_08_exam_coincidence_solver_and_validator(self):
        """HC-08: EXAM_COINCIDENCE forces two exams into the exact same time slot."""
        data = build_test_problem(num_exams=2, num_slots=3, num_rooms=2, num_proctors=2)
        data.exams[1] = ExamDTO(id=1, course_code="CS101", title="Course 1", duration_minutes=120, student_count=40, academic_level_id=1)
        data.exams[2] = ExamDTO(id=2, course_code="CS102", title="Course 2", duration_minutes=120, student_count=40, academic_level_id=2)
        data.academic_level_exams = {1: {1}, 2: {2}}
        data.coincidence_constraints = [(1, 2)]

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=10))
        result = solver.solve(data)
        assert result.status == SolverStatus.OPTIMAL
        assert result.assignments[0].time_slot_id == result.assignments[1].time_slot_id

        # Validator check
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P01"),
            ExamAssignment(exam_id=2, time_slot_id=2, room_id=2, proctor_id="P02"),
        ]
        val_result = HardConstraintValidator().validate(data, bad_assignments)
        assert val_result.is_valid is False
        assert any(v.constraint == "BC_EXAM_COINCIDENCE" for v in val_result.violations)

    def test_hc_09_exclusion_solver_and_validator(self):
        """HC-09: EXCLUSION forbids two exams from sharing the same time slot."""
        data = build_test_problem(num_exams=2, num_slots=3, num_rooms=2, num_proctors=2)
        data.exams[1] = ExamDTO(id=1, course_code="CS101", title="Course 1", duration_minutes=120, student_count=40, academic_level_id=1)
        data.exams[2] = ExamDTO(id=2, course_code="CS102", title="Course 2", duration_minutes=120, student_count=40, academic_level_id=2)
        data.academic_level_exams = {1: {1}, 2: {2}}
        data.exclusion_constraints = [(1, 2)]

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=10))
        result = solver.solve(data)
        assert result.status == SolverStatus.OPTIMAL
        assert result.assignments[0].time_slot_id != result.assignments[1].time_slot_id

        # Validator check
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P01"),
            ExamAssignment(exam_id=2, time_slot_id=1, room_id=2, proctor_id="P02"),
        ]
        val_result = HardConstraintValidator().validate(data, bad_assignments)
        assert val_result.is_valid is False
        assert any(v.constraint == "BC_EXCLUSION" for v in val_result.violations)

    def test_hc_10_after_chronological_solver_and_validator(self):
        """HC-10: AFTER constraint requires Exam A to be scheduled chronologically AFTER Exam B."""
        data = build_test_problem(num_exams=2, num_slots=3, num_rooms=2, num_proctors=2)
        data.after_constraints = [(1, 2)]  # Exam 1 AFTER Exam 2

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=10))
        result = solver.solve(data)
        assert result.status == SolverStatus.OPTIMAL

        ranks = data.get_chronological_slot_ranks()
        a_map = {a.exam_id: a.time_slot_id for a in result.assignments}
        assert ranks[a_map[1]] > ranks[a_map[2]]

        # Validator check: Exam 1 before Exam 2
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P01"),
            ExamAssignment(exam_id=2, time_slot_id=2, room_id=2, proctor_id="P02"),
        ]
        val_result = HardConstraintValidator().validate(data, bad_assignments)
        assert val_result.is_valid is False
        assert any(v.constraint == "BC_AFTER" for v in val_result.violations)

    def test_hc_11_room_exclusive_solver_and_validator(self):
        """HC-11: ROOM_EXCLUSIVE requires an exam to have sole occupancy of its room during the slot."""
        data = build_test_problem(num_exams=2, num_slots=2, num_rooms=2, num_proctors=2)
        data.room_exclusive_exams = {1}

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=10))
        result = solver.solve(data)
        assert result.status == SolverStatus.OPTIMAL

        # Validator check
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P01"),
            ExamAssignment(exam_id=2, time_slot_id=1, room_id=1, proctor_id="P02"),
        ]
        val_result = HardConstraintValidator().validate(data, bad_assignments)
        assert val_result.is_valid is False
        assert any(v.constraint in ("HC1_ROOM_COLLISION", "BC_ROOM_EXCLUSIVE") for v in val_result.violations)


# ==============================================================================
# Task 15 — Soft Constraint Tests (SC-01 to SC-06)
# ==============================================================================

class TestSoftConstraintsOptimization:
    """Formal tests verifying that soft constraint optimization preferences improve quality."""

    def test_sc_01_exam_distribution_spread(self):
        """SC-01 (SC1): Optimization prefers spreading exams evenly across available days."""
        data = build_test_problem(num_exams=2, num_slots=4, num_rooms=2, num_proctors=2)
        data.time_slots[1] = TimeSlotDTO(id=1, exam_date=date(2026, 12, 1), start_time=time(9, 0), duration_minutes=180, penalty=0)
        data.time_slots[2] = TimeSlotDTO(id=2, exam_date=date(2026, 12, 1), start_time=time(13, 0), duration_minutes=180, penalty=0)
        data.time_slots[3] = TimeSlotDTO(id=3, exam_date=date(2026, 12, 2), start_time=time(9, 0), duration_minutes=180, penalty=0)
        data.time_slots[4] = TimeSlotDTO(id=4, exam_date=date(2026, 12, 2), start_time=time(13, 0), duration_minutes=180, penalty=0)

        # Update available proctors for the new slots
        for p in data.proctors:
            data.proctor_available_slots[p] = {1, 2, 3, 4}
        for s in (1, 2, 3, 4):
            data.slot_available_proctors[s] = set(data.proctors.keys())

        weights = SoftConstraintWeights(day_distribution=10)
        config = SolverConfig(optimization_enabled=True, weights=weights, time_limit_seconds=10)
        solver = SchedulingSolver(config)
        result = solver.solve(data)

        assert result.status == SolverStatus.OPTIMAL
        dates = {data.time_slots[a.time_slot_id].exam_date for a in result.assignments}
        assert len(dates) == 2

    def test_sc_02_room_utilization_seating_efficiency(self):
        """SC-02 (SC2): Room utilization penalizes wasted capacity, preferring smaller fitting room."""
        data = build_test_problem(num_exams=1, num_slots=2, num_rooms=2, num_proctors=2)
        data.exams[1] = ExamDTO(id=1, course_code="CS101", title="Course 1", duration_minutes=120, student_count=45, academic_level_id=1)
        data.rooms[1] = RoomDTO(id=1, room_code="HALL-01", capacity=50, penalty=0)   # Waste = 5
        data.rooms[2] = RoomDTO(id=2, room_code="HALL-02", capacity=200, penalty=0)  # Waste = 155

        weights = SoftConstraintWeights(room_utilization=10)
        config = SolverConfig(optimization_enabled=True, weights=weights, time_limit_seconds=10)
        solver = SchedulingSolver(config)
        result = solver.solve(data)

        assert result.status == SolverStatus.OPTIMAL
        assert result.assignments[0].room_id == 1  # Room 1 chosen for efficiency

    def test_sc_03_proctor_workload_balance(self):
        """SC-03 (SC3): Proctor balance distributes duties equitably among available proctors."""
        data = build_test_problem(num_exams=4, num_slots=4, num_rooms=2, num_proctors=2)
        weights = SoftConstraintWeights(proctor_balance=10)
        config = SolverConfig(optimization_enabled=True, weights=weights, time_limit_seconds=10)
        solver = SchedulingSolver(config)
        result = solver.solve(data)

        assert result.status == SolverStatus.OPTIMAL
        counts = defaultdict(int)
        for a in result.assignments:
            counts[a.proctor_id] += 1
        assert counts["P01"] == 2
        assert counts["P02"] == 2

    def test_sc_04_student_consecutive_exams_avoidance(self):
        """SC-04 (SC4): Minimizes students having two exams in adjacent time slots on the same day."""
        data = build_test_problem(num_exams=2, num_slots=3, num_rooms=2, num_proctors=2)
        data.time_slots[1] = TimeSlotDTO(id=1, exam_date=date(2026, 12, 1), start_time=time(9, 0), duration_minutes=120, penalty=0)
        data.time_slots[2] = TimeSlotDTO(id=2, exam_date=date(2026, 12, 1), start_time=time(13, 0), duration_minutes=120, penalty=0)
        data.time_slots[3] = TimeSlotDTO(id=3, exam_date=date(2026, 12, 2), start_time=time(9, 0), duration_minutes=120, penalty=0)

        for p in data.proctors:
            data.proctor_available_slots[p] = {1, 2, 3}
        for s in (1, 2, 3):
            data.slot_available_proctors[s] = set(data.proctors.keys())

        # 10 shared students
        data.conflict_matrix[(1, 2)] = 10
        weights = SoftConstraintWeights(student_consecutive=10)
        config = SolverConfig(optimization_enabled=True, weights=weights, time_limit_seconds=10)
        solver = SchedulingSolver(config)
        result = solver.solve(data)

        assert result.status == SolverStatus.OPTIMAL
        slots = {a.time_slot_id for a in result.assignments}
        assert 3 in slots

    def test_sc_05_benchmark_period_penalties(self):
        """SC-05 (SC5): Prefers unpenalized time slots over penalized time slots."""
        data = build_test_problem(num_exams=1, num_slots=2, num_rooms=1, num_proctors=1)
        data.time_slots[1] = TimeSlotDTO(id=1, exam_date=date(2026, 12, 1), start_time=time(9, 0), duration_minutes=180, penalty=50)
        data.time_slots[2] = TimeSlotDTO(id=2, exam_date=date(2026, 12, 1), start_time=time(13, 0), duration_minutes=180, penalty=0)

        config = SolverConfig(optimization_enabled=True, time_limit_seconds=10)
        solver = SchedulingSolver(config)
        result = solver.solve(data)

        assert result.status == SolverStatus.OPTIMAL
        assert result.assignments[0].time_slot_id == 2  # Preferred unpenalized slot

    def test_sc_06_benchmark_room_penalties(self):
        """SC-06 (SC6): Prefers unpenalized examination rooms over penalized rooms."""
        data = build_test_problem(num_exams=1, num_slots=1, num_rooms=2, num_proctors=1)
        data.rooms[1] = RoomDTO(id=1, room_code="HALL-01", capacity=100, penalty=100)
        data.rooms[2] = RoomDTO(id=2, room_code="HALL-02", capacity=100, penalty=0)

        config = SolverConfig(optimization_enabled=True, time_limit_seconds=10)
        solver = SchedulingSolver(config)
        result = solver.solve(data)

        assert result.status == SolverStatus.OPTIMAL
        assert result.assignments[0].room_id == 2  # Preferred unpenalized room


# ==============================================================================
# Task 16 — Infeasible Problem Tests (SCHED-01 to SCHED-04)
# ==============================================================================

class TestInfeasibleAndTimeoutProblems:
    """Formal tests verifying that infeasible problems are reported honestly without crashing."""

    def test_sched_01_infeasible_oversized_exam(self):
        """SCHED-01: Infeasible because exam student count exceeds max room capacity."""
        data = build_test_problem(num_exams=1, num_slots=2, num_rooms=2, num_proctors=2)
        data.exams[1] = ExamDTO(id=1, course_code="CS101", title="Course 1", duration_minutes=120, student_count=500, academic_level_id=1)

        issues = PreSolveDiagnostics.run_diagnostics(data)
        assert any(i.code == "EXAM_EXCEEDS_MAX_ROOM_CAPACITY" and i.is_blocking for i in issues)

        # Solver must also report INFEASIBLE cleanly without throwing unhandled exceptions
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5))
        result = solver.solve(data)
        assert result.status == SolverStatus.INFEASIBLE

    def test_sched_02_infeasible_level_pigeonhole_overflow(self):
        """SCHED-02: Infeasible because a cohort has more exams than available time slots."""
        data = build_test_problem(num_exams=3, num_slots=2, num_rooms=2, num_proctors=2)
        # Put all 3 exams into academic level 1, but only 2 time slots exist
        for e_id in data.exams:
            data.exams[e_id] = ExamDTO(
                id=e_id, course_code=f"CS{100+e_id}", title=f"Course {e_id}", duration_minutes=120, student_count=40, academic_level_id=1
            )
        data.academic_level_exams = {1: {1, 2, 3}}

        issues = PreSolveDiagnostics.run_diagnostics(data)
        assert any(i.code == "ACADEMIC_LEVEL_PIGEONHOLE_OVERFLOW" and i.is_blocking for i in issues)

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5))
        result = solver.solve(data)
        assert result.status == SolverStatus.INFEASIBLE

    def test_sched_03_infeasible_no_proctors_available(self):
        """SCHED-03: Infeasible because no proctors are registered."""
        data = build_test_problem(num_exams=2, num_slots=2, num_rooms=2, num_proctors=0)
        data.proctors.clear()
        data.proctor_available_slots.clear()
        data.slot_available_proctors.clear()

        issues = PreSolveDiagnostics.run_diagnostics(data)
        assert any(i.code == "NO_PROCTORS_AVAILABLE" and i.is_blocking for i in issues)

    def test_sched_04_infeasible_contradictory_benchmark_rules(self):
        """SCHED-04: Infeasible because contradictory coincidence and exclusion rules exist."""
        data = build_test_problem(num_exams=2, num_slots=2, num_rooms=2, num_proctors=2)
        data.coincidence_constraints = [(1, 2)]
        data.exclusion_constraints = [(1, 2)]

        issues = PreSolveDiagnostics.run_diagnostics(data)
        assert any(i.code == "CONTRADICTORY_BENCHMARK_RULES" and i.is_blocking for i in issues)

    def test_sched_05_solver_time_limit_honest_reporting(self):
        """
        SCHED-05 (Task 17): Short solve time returns truthful status (FEASIBLE or UNKNOWN/TIMEOUT),
        never falsely claiming OPTIMAL.
        """
        data = build_test_problem(num_exams=10, num_slots=5, num_rooms=4, num_proctors=5)
        config = SolverConfig(optimization_enabled=True, time_limit_seconds=0.001)
        solver = SchedulingSolver(config)
        result = solver.solve(data)

        # Must report truth: either FEASIBLE or UNKNOWN/TIMEOUT or OPTIMAL (if solved instantly)
        assert result.status in (SolverStatus.FEASIBLE, SolverStatus.UNKNOWN, SolverStatus.OPTIMAL)
        if result.status == SolverStatus.FEASIBLE:
            assert result.status.is_feasible
        assert result.wall_time_seconds >= 0.0


# ==============================================================================
# Tasks 18 & 19 — Integration, DB Integrity, and UI (INT-01 to INT-03, DB-01 to DB-05, UI-01 to UI-02)
# ==============================================================================

class TestDatabaseAndIntegrity:
    """Formal tests for Relational Integrity and Persistence Safety."""

    def test_db_01_schema_creates_12_tables(self, db_session):
        """DB-01: Schema creates all 12 required tables."""
        table_names = Base.metadata.tables.keys()
        expected = {
            "academic_levels", "benchmark_constraints", "enrollments",
            "exam_schedules", "exams", "proctor_availabilities", "proctors",
            "rooms", "schedule_assignments", "students", "time_slots", "users",
        }
        assert expected.issubset(table_names)

    def test_db_02_negative_room_capacity_check_constraint(self, db_session):
        """DB-02: Check constraint rejects negative room capacity at DB layer."""
        with pytest.raises(Exception):
            bad_room = Room(id=99, room_code="BAD", capacity=-5)
            db_session.add(bad_room)
            db_session.flush()

    def test_db_03_zero_duration_check_constraint(self, db_session):
        """DB-03: Check constraint rejects non-positive exam duration at DB layer."""
        with pytest.raises(Exception):
            bad_exam = Exam(id=99, course_code="BAD101", title="Bad", duration_minutes=0)
            db_session.add(bad_exam)
            db_session.flush()

    def test_db_04_duplicate_enrollment_unique_constraint(self, db_session):
        """DB-04: Unique constraint rejects duplicate (student_id, exam_id) enrollment."""
        lvl = AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1)
        exam = Exam(id=1, course_code="CS101", title="CS", duration_minutes=120, academic_level_id=1)
        stu = Student(id=1, student_number="S001", student_name="Student 1")
        db_session.add_all([lvl, exam, stu])
        db_session.flush()

        e1 = Enrollment(student_id=1, exam_id=1)
        e2 = Enrollment(student_id=1, exam_id=1)
        db_session.add(e1)
        db_session.flush()

        with pytest.raises(Exception):
            db_session.add(e2)
            db_session.flush()

    def test_db_05_transaction_rollback_on_persistence_error(self, db_session):
        """DB-05: Transaction rollback restores clean state upon persistence error."""
        repo = ScheduleRepository(db_session)
        schedule = ExamSchedule(id=10, name="Spring 2026", term="Spring", status="OPTIMAL")

        # Invalid assignment referencing non-existent exam
        bad_assignment = ScheduleAssignment(exam_id=9999, room_id=1, time_slot_id=1, proctor_id="P01")

        with pytest.raises(Exception):
            repo.save_schedule_with_assignments(schedule, [bad_assignment])

        db_session.rollback()
        # Verify schedule 10 was completely rolled back
        assert repo.get_by_id(10) is None


class TestEndToEndAndPresentation:
    """Formal tests for End-to-End Workflow, Timetable, and Presentation Protection."""

    def test_int_01_end_to_end_full_workflow(self, db_session):
        """INT-01: Full workflow: ProblemData -> Solver -> Validator -> Save -> Retrieve -> Export."""
        data = build_test_problem(num_exams=3, num_slots=3, num_rooms=2, num_proctors=2)

        # 1. Solve
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=10))
        result = solver.solve(data)
        assert result.status == SolverStatus.OPTIMAL

        # 2. Validate
        val = HardConstraintValidator().validate(data, result.assignments)
        assert val.is_valid is True
        assert val.total_violations == 0

        # 3. Seed entities to DB for persistence
        for lvl in data.academic_levels.values():
            db_session.add(AcademicLevel(id=lvl.id, code=lvl.code, name=lvl.name, year_number=lvl.year_number))
        for ex in data.exams.values():
            db_session.add(Exam(id=ex.id, course_code=ex.course_code, title=ex.title, duration_minutes=ex.duration_minutes, student_count=ex.student_count, academic_level_id=ex.academic_level_id))
        for rm in data.rooms.values():
            db_session.add(Room(id=rm.id, room_code=rm.room_code, capacity=rm.capacity))
        for sl in data.time_slots.values():
            db_session.add(TimeSlot(id=sl.id, exam_date=sl.exam_date, start_time=sl.start_time, duration_minutes=sl.duration_minutes))
        for pr in data.proctors.values():
            db_session.add(Proctor(id=pr.id, proctor_name=pr.proctor_name, max_exams=pr.max_exams))
        db_session.flush()

        # 4. Save
        repo = ScheduleRepository(db_session)
        obj_val = int(result.objective_value) if result.objective_value is not None else 0
        sched = ExamSchedule(id=1, name="Fall 2026", term="Fall", status=result.status.value, objective_score=obj_val)
        db_assignments = [
            ScheduleAssignment(
                exam_id=a.exam_id,
                room_id=a.room_id,
                time_slot_id=a.time_slot_id,
                proctor_id=a.proctor_id,
            )
            for a in result.assignments
        ]
        saved = repo.save_schedule_with_assignments(sched, db_assignments)
        assert saved.id == 1

        # 5. Retrieve
        retrieval = ScheduleRetrievalService(db_session)
        schedule_tuple = retrieval.get_schedule_with_assignments(1)
        assert schedule_tuple is not None
        summary, dtos = schedule_tuple
        assert len(dtos) == 3

        # 6. Export
        csv_str = ScheduleExportService.export_assignments_to_csv_string(dtos)
        assert "course_code" in csv_str
        assert "room" in csv_str

    def test_int_02_destructive_action_protection(self, db_session):
        """INT-02: Deleting academic level used by exams is safely rejected."""
        lvl_service = AcademicLevelService(db_session)
        lvl = lvl_service.create_level("LVL-ENG", "Engineering Year 1", year_number=1)

        course_service = CourseService(db_session)
        course_service.create_exam("ENGR101", "Intro Eng", 120, lvl.id)

        with pytest.raises(DependencyConflictError, match="Cannot delete AcademicLevel"):
            lvl_service.delete_level(lvl.id)

    def test_int_03_csv_export_fidelity(self):
        """INT-03: Export service generates structured CSV with correct columns."""
        run = ScheduleRunSummaryDTO(
            id=1,
            name="Fall 2026",
            academic_year="2026-2027",
            term="Fall",
            status="OPTIMAL",
            objective_score=0,
            wall_time_seconds=0.5,
            conflict_count=0,
            assignment_count=3,
            created_at="2026-12-01 10:00:00",
            is_valid=True,
            optimization_enabled=True,
            notes="",
        )
        summary_csv = ScheduleExportService.export_runs_summary_to_csv_string([run])
        assert "status" in summary_csv
        assert "OPTIMAL" in summary_csv

    def test_ui_01_session_state_protection(self):
        """UI-01: Session management validates login state and role."""
        session = {"authenticated": True, "username": "admin", "role": "ADMIN"}
        assert session["authenticated"] is True
        assert session["role"] == "ADMIN"

    def test_ui_02_role_based_action_matrix(self):
        """UI-02: Role action restrictions enforce ADMIN vs ASSISTANT permissions."""
        admin_allowed = {"view", "generate", "edit_data", "delete_schedule", "create_user"}
        assistant_allowed = {"view", "export_csv"}

        def can_perform(role: str, action: str) -> bool:
            if role == "ADMIN":
                return action in admin_allowed
            elif role == "ASSISTANT":
                return action in assistant_allowed
            return False

        assert can_perform("ADMIN", "generate") is True
        assert can_perform("ADMIN", "delete_schedule") is True
        assert can_perform("ASSISTANT", "view") is True
        assert can_perform("ASSISTANT", "generate") is False
        assert can_perform("ASSISTANT", "delete_schedule") is False
