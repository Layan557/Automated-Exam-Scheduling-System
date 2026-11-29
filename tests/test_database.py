"""
Week 4 Database and Domain Model Integration Tests
===================================================
Validates SQLAlchemy 2.0 models, relationships, table constraints, indexes,
repositories, transactional rollback, and complete dataset import reconciliation.
Uses an isolated in-memory SQLite database with enforced foreign keys to ensure
tests are fast, non-destructive, and independent of external MySQL servers.
"""

from datetime import date, time
from pathlib import Path
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Base,
    User,
    AcademicLevel,
    Exam,
    Student,
    Enrollment,
    Room,
    TimeSlot,
    Proctor,
    ProctorAvailability,
    BenchmarkConstraint,
    ExamSchedule,
    ScheduleAssignment,
)
from app.repositories import (
    AcademicLevelRepository,
    ExamRepository,
    StudentRepository,
    RoomRepository,
    TimeSlotRepository,
    ProctorRepository,
    BenchmarkConstraintRepository,
    ScheduleRepository,
)
from scripts.import_dataset import import_dataset
from scripts.database_summary import run_summary


@pytest.fixture
def test_engine():
    """Provides an isolated in-memory database engine with SQLite foreign keys enabled."""
    engine = create_engine("sqlite:///:memory:", future=True)

    # SQLite requires explicit PRAGMA to enforce Foreign Key constraints
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


class TestDatabaseSchemaAndConstraints:
    """Verifies table instantiation, valid inserts, and database-level constraint enforcement."""

    def test_schema_creates_all_12_tables(self, test_engine):
        table_names = set(Base.metadata.tables.keys())
        expected = {
            "users",
            "academic_levels",
            "exams",
            "students",
            "enrollments",
            "rooms",
            "time_slots",
            "proctors",
            "proctor_availabilities",
            "benchmark_constraints",
            "exam_schedules",
            "schedule_assignments",
        }
        assert expected.issubset(table_names)

    def test_valid_inserts_and_relationship_traversal(self, test_engine):
        with Session(test_engine) as session:
            # 1. Academic level
            lvl = AcademicLevel(id=1, code="LVL-1", name="Level 1", year_number=1)
            session.add(lvl)

            # 2. Exam
            exam = Exam(
                id=101,
                course_code="CS-101",
                title="Intro to CS",
                duration_minutes=120,
                student_count=50,
                academic_level_id=1,
            )
            session.add(exam)

            # 3. Student
            student = Student(id=5001, student_number="STU-5001", student_name="Alice Smith")
            session.add(student)

            # 4. Enrollment
            enrollment = Enrollment(exam_id=101, student_id=5001)
            session.add(enrollment)

            # 5. Room
            room = Room(id=1, room_code="HALL-A", capacity=100, penalty=0)
            session.add(room)

            # 6. TimeSlot
            slot = TimeSlot(
                id=1,
                exam_date=date(2026, 6, 1),
                start_time=time(9, 0),
                duration_minutes=120,
                penalty=0,
            )
            session.add(slot)

            # 7. Proctor
            proctor = Proctor(id="P001", proctor_name="Dr. Johnson", max_exams=10, is_active=True)
            session.add(proctor)

            # 8. Proctor Availability
            avail = ProctorAvailability(proctor_id="P001", time_slot_id=1, available=True)
            session.add(avail)

            session.commit()

            # Verify relationship traversals
            retrieved_exam = session.get(Exam, 101)
            assert retrieved_exam is not None
            assert retrieved_exam.academic_level.code == "LVL-1"
            assert len(retrieved_exam.enrollments) == 1
            assert retrieved_exam.enrollments[0].student.student_name == "Alice Smith"

    def test_invalid_foreign_key_rejected(self, test_engine):
        with Session(test_engine) as session:
            # Attempt enrollment with nonexistent exam_id (999) and student_id (888)
            bad_enrollment = Enrollment(exam_id=999, student_id=888)
            session.add(bad_enrollment)
            with pytest.raises(IntegrityError):
                session.commit()

    def test_unique_constraint_prevents_duplicate_enrollment(self, test_engine):
        with Session(test_engine) as session:
            lvl = AcademicLevel(id=1, code="LVL-1", name="Level 1", year_number=1)
            exam = Exam(id=1, course_code="CS-1", title="Math", duration_minutes=60, student_count=1, academic_level_id=1)
            student = Student(id=1, student_number="S-1", student_name="Bob")
            session.add_all([lvl, exam, student])
            session.commit()

            # First enrollment
            session.add(Enrollment(exam_id=1, student_id=1))
            session.commit()

            # Duplicate enrollment must fail unique constraint
            session.add(Enrollment(exam_id=1, student_id=1))
            with pytest.raises(IntegrityError):
                session.commit()

    def test_check_constraint_rejects_negative_room_capacity(self, test_engine):
        with Session(test_engine) as session:
            bad_room = Room(id=99, room_code="HALL-NEG", capacity=-10, penalty=0)
            session.add(bad_room)
            with pytest.raises(IntegrityError):
                session.commit()

    def test_check_constraint_rejects_zero_exam_duration(self, test_engine):
        with Session(test_engine) as session:
            lvl = AcademicLevel(id=1, code="LVL-1", name="Level 1", year_number=1)
            session.add(lvl)
            session.commit()

            bad_exam = Exam(
                id=99,
                course_code="ZERO-DUR",
                title="Zero Duration Exam",
                duration_minutes=0,
                student_count=10,
                academic_level_id=1,
            )
            session.add(bad_exam)
            with pytest.raises(IntegrityError):
                session.commit()


class TestRepositoryLayer:
    """Verifies that the repository classes cleanly abstract database queries."""

    def test_exam_repository_queries(self, test_engine):
        with Session(test_engine) as session:
            lvl = AcademicLevel(id=1, code="LVL-1", name="Level 1", year_number=1)
            e1 = Exam(id=1, course_code="CS-101", title="CS1", duration_minutes=90, student_count=20, academic_level_id=1)
            e2 = Exam(id=2, course_code="CS-102", title="CS2", duration_minutes=120, student_count=30, academic_level_id=1)
            session.add_all([lvl, e1, e2])
            session.commit()

            repo = ExamRepository(session)
            assert repo.count() == 2
            found = repo.get_by_course_code("CS-101")
            assert found is not None
            assert found.title == "CS1"

    def test_proctor_repository_availability(self, test_engine):
        with Session(test_engine) as session:
            slot = TimeSlot(id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=120)
            p1 = Proctor(id="P01", proctor_name="Dr. One", max_exams=5, is_active=True)
            p2 = Proctor(id="P02", proctor_name="Dr. Two", max_exams=5, is_active=True)
            session.add_all([slot, p1, p2])
            session.commit()

            # P01 is available, P02 is unavailable
            session.add(ProctorAvailability(proctor_id="P01", time_slot_id=1, available=True))
            session.add(ProctorAvailability(proctor_id="P02", time_slot_id=1, available=False))
            session.commit()

            repo = ProctorRepository(session)
            avail_proctors = repo.list_available_for_slot(1)
            assert len(avail_proctors) == 1
            assert avail_proctors[0].id == "P01"


class TestTransactionRollback:
    """Verifies that errors inside transactional blocks trigger clean rollbacks without data corruption."""

    def test_transaction_rolls_back_on_error(self, test_engine):
        with Session(test_engine) as session:
            lvl = AcademicLevel(id=1, code="LVL-1", name="Level 1", year_number=1)
            session.add(lvl)
            session.commit()

            try:
                with session.begin():
                    # Valid insert
                    session.add(Exam(id=1, course_code="CRS-OK", title="Valid", duration_minutes=60, student_count=10, academic_level_id=1))
                    session.flush()

                    # Intentionally trigger an IntegrityError with duplicate course_code
                    session.add(Exam(id=2, course_code="CRS-OK", title="Duplicate Code", duration_minutes=60, student_count=10, academic_level_id=1))
                    session.flush()
            except IntegrityError:
                pass  # Expected to catch rollback

            # Invariant: Neither exam should be persisted in the database after rollback
            assert session.query(Exam).count() == 0


class TestFullDatasetImportReconciliation:
    """Verifies the complete dataset import pipeline and exact count reconciliation against canonical CSVs."""

    def test_import_dataset_and_reconciliation(self, test_engine):
        # Execute dataset import directly into test engine
        success, counts = import_dataset(engine=test_engine, reset=True)
        assert success is True

        # Verify exact benchmark and supplemental counts
        assert counts["academic_levels"] == 4
        assert counts["exams"] == 607
        assert counts["students"] == 7883
        assert counts["enrollments"] == 32380
        assert counts["rooms"] == 7
        assert counts["time_slots"] == 54
        assert counts["proctors"] == 85
        assert counts["proctor_availabilities"] == 4590
        assert counts["benchmark_constraints"] == 12
        assert counts["exam_schedules"] == 0
        assert counts["schedule_assignments"] == 0

        # Execute reconciliation summary audit tool
        all_matched, comparison = run_summary(engine=test_engine)
        assert all_matched is True
        assert comparison["exams"]["match"] is True
        assert comparison["students"]["match"] is True
        assert comparison["rooms"]["match"] is True
        assert comparison["time_slots"]["match"] is True
