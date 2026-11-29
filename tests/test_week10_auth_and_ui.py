"""
Week 10 Authentication and Data Management UI Test Suite
========================================================
University of Hail — Automated Exam Scheduling System
Week 10 Implementation

Validates:
1. Cryptographic Password Hashing & Timing-Safe Verification (bcrypt / pbkdf2)
2. UserRepository (case-insensitive lookups, role queries, active filter)
3. AuthService (authentication, registration, duplicates, inactive users, password changes)
4. User Roles and Authorization (ADMIN vs ASSISTANT permissions)
5. Initial Admin Seeder Script (`scripts/create_admin.py`)
6. Streamlit Session State Management (login, role detection, logout)
7. Service-Layer UI Data Operations and Validation Feedback
8. Destructive Action Confirmation and Dependency Protection
9. Real Dashboard Metrics Reconciliation
"""

from datetime import date, time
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
    UserRepository,
)
from app.services import (
    AcademicLevelService,
    AuthService,
    CourseService,
    DataReadinessService,
    DependencyConflictError,
    EntityConflictError,
    EntityNotFoundError,
    ProctorService,
    RoomService,
    ScheduleRetrievalService,
    TimeSlotService,
    UserDTO,
    UserRole,
    ValidationError,
)
from app.ui.session import (
    SESSION_KEY_AUTH,
    SESSION_KEY_ROLE,
    SESSION_KEY_USERNAME,
    get_current_user,
    init_session_state,
    is_admin,
    is_assistant,
    is_authenticated,
    login_user,
    logout_user,
)
from scripts.create_admin import create_admin_user


@pytest.fixture
def db_engine():
    """Provides an isolated in-memory SQLite engine with foreign key enforcement."""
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


# ==============================================================================
# TASK 1 & 2: AUTHENTICATION BACKEND & USER REPOSITORY
# ==============================================================================

class TestAuthenticationBackend:
    """Verifies salted password hashing, credential verification, and user repository queries."""

    def test_password_hashing_and_verification(self):
        plain = "SecretExamPass123!"
        hashed = AuthService.hash_password(plain)

        # Invariant: Never store plaintext passwords
        assert hashed != plain
        assert len(hashed) > 20

        # Verification succeeds with exact password
        assert AuthService.verify_password(plain, hashed) is True

        # Verification fails with wrong password
        assert AuthService.verify_password("WrongPassword!", hashed) is False
        assert AuthService.verify_password("", hashed) is False

    def test_user_creation_and_dto_mapping(self, db_session):
        auth_svc = AuthService(db_session)
        user_dto = auth_svc.create_user(
            username="exam_head",
            email="head@uoh.edu.sa",
            password="SecurePass2026!",
            full_name="Dr. Khalid Al-Shammari",
            role=UserRole.ADMIN,
        )
        db_session.commit()

        assert user_dto.id is not None
        assert user_dto.username == "exam_head"
        assert user_dto.email == "head@uoh.edu.sa"
        assert user_dto.full_name == "Dr. Khalid Al-Shammari"
        assert user_dto.role == UserRole.ADMIN
        assert user_dto.is_admin is True
        assert user_dto.is_assistant is False
        assert user_dto.is_active is True

    def test_authenticate_success(self, db_session):
        auth_svc = AuthService(db_session)
        auth_svc.create_user(
            username="assistant_one",
            email="asst1@uoh.edu.sa",
            password="AssistantPass2026!",
            full_name="Assistant User",
            role=UserRole.ASSISTANT,
        )
        db_session.commit()

        # Exact credentials succeed
        authenticated = auth_svc.authenticate("assistant_one", "AssistantPass2026!")
        assert authenticated is not None
        assert authenticated.username == "assistant_one"
        assert authenticated.is_assistant is True
        assert authenticated.is_admin is False

        # Case-insensitive username lookup succeeds
        authenticated_upper = auth_svc.authenticate("ASSISTANT_ONE", "AssistantPass2026!")
        assert authenticated_upper is not None
        assert authenticated_upper.id == authenticated.id

    def test_authenticate_fails_safely_on_invalid_credentials(self, db_session):
        auth_svc = AuthService(db_session)
        auth_svc.create_user(
            username="valid_user",
            email="valid@uoh.edu.sa",
            password="ValidPassword123!",
            full_name="Valid User",
            role=UserRole.ADMIN,
        )
        db_session.commit()

        # Wrong password returns None without raising exception
        assert auth_svc.authenticate("valid_user", "WrongPassword!") is None

        # Non-existent username returns None without raising exception
        assert auth_svc.authenticate("unknown_user", "ValidPassword123!") is None

        # Empty inputs return None
        assert auth_svc.authenticate("", "") is None

    def test_authenticate_rejects_inactive_user(self, db_session):
        auth_svc = AuthService(db_session)
        user = auth_svc.create_user(
            username="inactive_admin",
            email="inactive@uoh.edu.sa",
            password="Password123!",
            full_name="Inactive User",
            role=UserRole.ADMIN,
            is_active=False,
        )
        db_session.commit()

        # Inactive user cannot log in even with correct password
        assert auth_svc.authenticate("inactive_admin", "Password123!") is None

    def test_user_creation_validations(self, db_session):
        auth_svc = AuthService(db_session)

        # Invalid username format
        with pytest.raises(ValidationError):
            auth_svc.create_user("a", "valid@uoh.edu.sa", "Pass123!", "Name")

        # Invalid email format
        with pytest.raises(ValidationError):
            auth_svc.create_user("valid_user", "not-an-email", "Pass123!", "Name")

        # Password too short (<6 chars)
        with pytest.raises(ValidationError):
            auth_svc.create_user("valid_user", "valid@uoh.edu.sa", "12345", "Name")

        # Empty full name
        with pytest.raises(ValidationError):
            auth_svc.create_user("valid_user", "valid@uoh.edu.sa", "Pass123!", "   ")

    def test_duplicate_username_and_email_rejected(self, db_session):
        auth_svc = AuthService(db_session)
        auth_svc.create_user("user_alpha", "alpha@uoh.edu.sa", "Pass123!", "Alpha User")
        db_session.commit()

        # Duplicate username
        with pytest.raises(EntityConflictError):
            auth_svc.create_user("user_alpha", "different@uoh.edu.sa", "Pass123!", "Different")

        # Duplicate email
        with pytest.raises(EntityConflictError):
            auth_svc.create_user("user_beta", "alpha@uoh.edu.sa", "Pass123!", "Beta User")

    def test_change_password(self, db_session):
        auth_svc = AuthService(db_session)
        user = auth_svc.create_user("pwd_user", "pwd@uoh.edu.sa", "OldPassword1!", "User")
        db_session.commit()

        # Wrong current password rejected
        with pytest.raises(ValidationError):
            auth_svc.change_password(user.id, "IncorrectOld!", "NewPassword2!")

        # Valid current password updates successfully
        assert auth_svc.change_password(user.id, "OldPassword1!", "NewPassword2!") is True
        db_session.commit()

        # New password authenticates
        assert auth_svc.authenticate("pwd_user", "NewPassword2!") is not None
        assert auth_svc.authenticate("pwd_user", "OldPassword1!") is None


# ==============================================================================
# TASK 2: INITIAL ADMIN USER SETUP CLI SCRIPT
# ==============================================================================

class TestInitialAdminCliScript:
    """Tests the scripts/create_admin.py initialization utility."""

    def test_create_admin_script_execution(self, db_engine):
        success = create_admin_user(
            username="cli_admin",
            email="cli_admin@uoh.edu.sa",
            password="AdminCliPassword2026!",
            full_name="CLI Admin User",
            engine=db_engine,
        )
        assert success is True

        # Verify user in database
        with Session(db_engine) as session:
            auth_svc = AuthService(session)
            admin_user = auth_svc.authenticate("cli_admin", "AdminCliPassword2026!")
            assert admin_user is not None
            assert admin_user.is_admin is True

        # Running again on existing user succeeds idempotently
        success_again = create_admin_user(
            username="cli_admin",
            email="cli_admin@uoh.edu.sa",
            password="AdminCliPassword2026!",
            engine=db_engine,
        )
        assert success_again is True


# ==============================================================================
# TASK 3, 4 & 5: STREAMLIT SESSION STATE MANAGEMENT
# ==============================================================================

class TestStreamlitSessionManagement:
    """Tests authentication session lifecycle (login, role detection, logout)."""

    def test_session_state_lifecycle(self, monkeypatch):
        # Mock streamlit session state using a standard dict
        mock_session_state = {}
        monkeypatch.setattr("streamlit.session_state", mock_session_state)

        # Initial state: unauthenticated
        init_session_state()
        assert is_authenticated() is False
        assert get_current_user() is None
        assert is_admin() is False

        # Login as ADMIN
        admin_dto = UserDTO(
            id=10,
            username="admin_session",
            email="admin@uoh.edu.sa",
            full_name="Admin Full Name",
            role=UserRole.ADMIN,
            is_active=True,
        )
        login_user(admin_dto)

        assert is_authenticated() is True
        assert is_admin() is True
        assert is_assistant() is False
        current = get_current_user()
        assert current.username == "admin_session"
        assert current.full_name == "Admin Full Name"

        # Logout clears state
        logout_user()
        assert is_authenticated() is False
        assert get_current_user() is None
        assert is_admin() is False

    def test_assistant_role_session(self, monkeypatch):
        mock_session_state = {}
        monkeypatch.setattr("streamlit.session_state", mock_session_state)

        assistant_dto = UserDTO(
            id=20,
            username="assistant_session",
            email="asst@uoh.edu.sa",
            full_name="Assistant Full Name",
            role=UserRole.ASSISTANT,
            is_active=True,
        )
        login_user(assistant_dto)

        assert is_authenticated() is True
        assert is_admin() is False
        assert is_assistant() is True


# ==============================================================================
# TASK 7: DASHBOARD METRICS RECONCILIATION
# ==============================================================================

class TestDashboardMetricsReconciliation:
    """Verifies that dashboard cards query real database entity counts."""

    def test_dashboard_counts_match_database(self, db_session):
        lvl = AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1)
        e1 = Exam(id=1, course_code="CS-101", title="Prog I", duration_minutes=90, student_count=20, academic_level_id=1)
        e2 = Exam(id=2, course_code="CS-102", title="Prog II", duration_minutes=90, student_count=25, academic_level_id=1)
        r1 = Room(id=1, room_code="HALL-1", capacity=50, penalty=0)
        s1 = TimeSlot(id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=120)
        s2 = TimeSlot(id=2, exam_date=date(2026, 6, 1), start_time=time(14, 0), duration_minutes=120)
        p1 = Proctor(id="P01", proctor_name="Dr. One", max_exams=5, is_active=True)
        st1 = Student(id=1, student_number="S01", student_name="Alice")

        db_session.add_all([lvl, e1, e2, r1, s1, s2, p1, st1])
        db_session.commit()

        # Query metrics via repositories exactly as the dashboard does
        assert ExamRepository(db_session).count() == 2
        assert StudentRepository(db_session).count() == 1
        assert RoomRepository(db_session).count() == 1
        assert TimeSlotRepository(db_session).count() == 2
        assert ProctorRepository(db_session).count() == 1

        # Check readiness service on this partial dataset
        readiness = DataReadinessService(db_session).validate_database()
        assert readiness is not None


# ==============================================================================
# TASK 8–12: DATA MANAGEMENT SERVICE OPERATIONS & VALIDATION FEEDBACK
# ==============================================================================

class TestDataManagementOperationsAndProtection:
    """Tests CRUD operations and relationship protection via service layers."""

    @pytest.fixture
    def setup_data(self, db_session):
        lvl = AcademicLevel(id=1, code="LVL-1", name="Year 1", year_number=1)
        r = Room(id=1, room_code="HALL-1", capacity=50, penalty=0)
        ts = TimeSlot(id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=120)
        p = Proctor(id="P01", proctor_name="Dr. Smith", max_exams=5, is_active=True)
        pa = ProctorAvailability(id=1, proctor_id="P01", time_slot_id=1, available=True)
        db_session.add_all([lvl, r, ts, p, pa])
        db_session.commit()
        return db_session

    def test_course_crud_and_validation(self, setup_data):
        course_svc = CourseService(setup_data)

        # 1. Create course
        created = course_svc.create_exam(
            course_code="CS-NEW",
            title="Software Engineering",
            duration_minutes=120,
            academic_level_id=1,
            student_count=40,
        )
        setup_data.commit()
        assert created.id is not None
        assert created.course_code == "CS-NEW"

        # 2. Update course
        updated = course_svc.update_exam(created.id, title="Advanced Software Engineering", student_count=45)
        setup_data.commit()
        assert updated.title == "Advanced Software Engineering"
        assert updated.student_count == 45

        # 3. Validation: Non-positive duration rejected
        with pytest.raises(ValidationError):
            course_svc.update_exam(created.id, duration_minutes=-10)

        # 4. Safe delete when unassigned in schedules
        assert course_svc.delete_exam(created.id) is True
        setup_data.commit()
        assert course_svc.get_exam(created.id) is None

    def test_room_crud_and_validation(self, setup_data):
        room_svc = RoomService(setup_data)

        # Create
        r = room_svc.create_room(room_code="HALL-NEW", capacity=150, penalty=10)
        setup_data.commit()
        assert r.capacity == 150

        # Update
        r_up = room_svc.update_room(r.id, capacity=175)
        setup_data.commit()
        assert r_up.capacity == 175

        # Validation: Zero/negative capacity rejected
        with pytest.raises(ValidationError):
            room_svc.create_room(room_code="HALL-BAD", capacity=0)

        # Safe delete
        assert room_svc.delete_room(r.id) is True
        setup_data.commit()

    def test_time_slot_crud_and_validation(self, setup_data):
        slot_svc = TimeSlotService(setup_data)

        # Create
        s = slot_svc.create_time_slot(
            exam_date=date(2026, 6, 2),
            start_time=time(10, 0),
            duration_minutes=90,
            penalty=5,
        )
        setup_data.commit()
        assert s.duration_minutes == 90

        # Derived end time
        end_t = TimeSlotService.calculate_end_time(s.start_time, s.duration_minutes)
        assert end_t == time(11, 30)

        # Delete
        assert slot_svc.delete_time_slot(s.id) is True
        setup_data.commit()

    def test_proctor_availability_batch_update(self, setup_data):
        proctor_svc = ProctorService(setup_data)
        slot_svc = TimeSlotService(setup_data)

        # Add slot 2
        s2 = slot_svc.create_time_slot(date(2026, 6, 2), time(9, 0), 120)
        setup_data.commit()

        # Batch set availability
        count = proctor_svc.batch_set_availability("P01", {1: True, s2.id: False})
        setup_data.commit()
        assert count == 2

        assert proctor_svc.get_availability("P01", 1) is True
        assert proctor_svc.get_availability("P01", s2.id) is False

    def test_destructive_delete_blocked_when_referenced_in_schedules(self, setup_data):
        """
        TASK 14: Verifies that deleting courses or rooms assigned in solved schedules
        is blocked with a clean DependencyConflictError.
        """
        course_svc = CourseService(setup_data)
        room_svc = RoomService(setup_data)

        exam = course_svc.create_exam("CS-BLOCK", "Protected Course", 90, 1, 25)
        setup_data.commit()

        # Persist a schedule assignment referencing this exam and Room 1
        schedule = ExamSchedule(name="Test Schedule", academic_year="2025-2026", term="Term 1", status="FEASIBLE")
        setup_data.add(schedule)
        setup_data.flush()

        assign = ScheduleAssignment(schedule_id=schedule.id, exam_id=exam.id, room_id=1, time_slot_id=1, proctor_id="P01")
        setup_data.add(assign)
        setup_data.commit()

        # Deleting the exam must be blocked by DependencyConflictError
        with pytest.raises(DependencyConflictError):
            course_svc.delete_exam(exam.id)

        # Deleting the room must be blocked by DependencyConflictError
        with pytest.raises(DependencyConflictError):
            room_svc.delete_room(1)

