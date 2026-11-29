"""
Week 5 Data Management and Scheduling Input Services Test Suite
==============================================================
Validates:
- AcademicLevelService (CRUD, validation, unique codes, dependency protection)
- CourseService / ExamService (CRUD, duration > 0, unique codes, FK checks, student count derivation)
- RoomService (CRUD, capacity > 0, penalty >= 0, venue code uniqueness, assignment protection)
- TimeSlotService (CRUD, duration > 0, date/time parsing, derived end_time, assignment protection)
- ProctorService & Availability (CRUD, max_exams > 0, availability matrix, upsert, slot lookups)
- StudentService & EnrollmentService (CRUD, duplicate enrollment rejection, conflict linking)
- SchedulingDataService (database to solver-ready SchedulingProblemData compilation, conflict matrix)
- DataReadinessService (pre-scheduling audit, boundary violations, missing FKs, readiness reporting)
"""

from datetime import date, time
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.models import (
    Base,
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
from app.services import (
    AcademicLevelService,
    CourseService,
    ExamService,
    RoomService,
    TimeSlotService,
    ProctorService,
    StudentService,
    EnrollmentService,
    SchedulingDataService,
    DataReadinessService,
    DataReadinessResult,
    ValidationError,
    EntityNotFoundError,
    EntityConflictError,
    DependencyConflictError,
)
from app.scheduling.problem_instance import (
    AcademicLevelDTO,
    ExamDTO,
    RoomDTO,
    SchedulingProblemData,
    TimeSlotDTO,
    ProctorDTO,
)


@pytest.fixture
def session():
    """Provides an isolated in-memory SQLite database session with enforced foreign keys."""
    engine = create_engine("sqlite:///:memory:", future=True)

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    with Session(engine) as s:
        yield s
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


# ==============================================================================
# 1. ACADEMIC LEVEL SERVICE TESTS
# ==============================================================================

class TestAcademicLevelService:
    def test_create_and_retrieve_academic_level(self, session):
        svc = AcademicLevelService(session)
        lvl = svc.create_level(code="LVL-1", name="First Year Cohort", year_number=1, level_id=1)
        assert lvl.id == 1
        assert lvl.code == "LVL-1"

        retrieved = svc.get_by_code("LVL-1")
        assert retrieved is not None
        assert retrieved.name == "First Year Cohort"
        assert len(svc.list_all()) == 1

    def test_create_level_validations(self, session):
        svc = AcademicLevelService(session)
        # Empty code
        with pytest.raises(ValidationError) as exc:
            svc.create_level(code="", name="Year 1", year_number=1)
        assert exc.value.field == "code"

        # Empty name
        with pytest.raises(ValidationError) as exc:
            svc.create_level(code="LVL-1", name="", year_number=1)
        assert exc.value.field == "name"

        # Invalid year_number
        with pytest.raises(ValidationError) as exc:
            svc.create_level(code="LVL-1", name="Year 5", year_number=5)
        assert exc.value.field == "year_number"

    def test_duplicate_level_code_rejected(self, session):
        svc = AcademicLevelService(session)
        svc.create_level(code="LVL-1", name="First Year", year_number=1)
        with pytest.raises(EntityConflictError):
            svc.create_level(code="LVL-1", name="Duplicate Year", year_number=1)

    def test_update_level(self, session):
        svc = AcademicLevelService(session)
        lvl = svc.create_level(code="LVL-1", name="First Year", year_number=1)
        updated = svc.update_level(lvl.id, name="Year 1 Foundation", year_number=1)
        assert updated.name == "Year 1 Foundation"

    def test_delete_level_dependency_protection(self, session):
        svc = AcademicLevelService(session)
        lvl = svc.create_level(code="LVL-1", name="First Year", year_number=1)

        # Attach an exam to the level
        exam = Exam(id=1, course_code="CS101", title="Intro", duration_minutes=60, academic_level_id=lvl.id)
        session.add(exam)
        session.flush()

        # Attempting deletion must raise DependencyConflictError
        with pytest.raises(DependencyConflictError):
            svc.delete_level(lvl.id)


# ==============================================================================
# 2. COURSE / EXAM SERVICE TESTS
# ==============================================================================

class TestCourseService:
    def test_create_and_retrieve_exam(self, session):
        level_svc = AcademicLevelService(session)
        lvl = level_svc.create_level("LVL-1", "Level 1", 1)

        course_svc = CourseService(session)
        exam = course_svc.create_exam(
            course_code="CS-101",
            title="Computer Science I",
            duration_minutes=120,
            academic_level_id=lvl.id,
            student_count=45,
            exam_id=1,
        )
        assert exam.id == 1
        assert exam.course_code == "CS-101"
        assert exam.duration_minutes == 120

        retrieved = course_svc.get_by_course_code("CS-101")
        assert retrieved is not None
        assert retrieved.title == "Computer Science I"

    def test_create_exam_validations(self, session):
        level_svc = AcademicLevelService(session)
        lvl = level_svc.create_level("LVL-1", "Level 1", 1)
        course_svc = CourseService(session)

        # Negative / zero duration
        with pytest.raises(ValidationError) as exc:
            course_svc.create_exam("CS-102", "CS II", duration_minutes=0, academic_level_id=lvl.id)
        assert exc.value.field == "duration_minutes"

        # Empty course code
        with pytest.raises(ValidationError) as exc:
            course_svc.create_exam("", "CS II", duration_minutes=90, academic_level_id=lvl.id)
        assert exc.value.field == "course_code"

        # Non-existent academic level
        with pytest.raises(ValidationError) as exc:
            course_svc.create_exam("CS-103", "CS III", duration_minutes=90, academic_level_id=999)
        assert exc.value.field == "academic_level_id"

        # Duplicate course code
        course_svc.create_exam("CS-104", "CS IV", duration_minutes=90, academic_level_id=lvl.id)
        with pytest.raises(EntityConflictError):
            course_svc.create_exam("CS-104", "Duplicate CS IV", duration_minutes=90, academic_level_id=lvl.id)

    def test_exam_alias_consistency(self, session):
        """Verifies that ExamService is an exact alias for CourseService."""
        assert ExamService is CourseService

    def test_update_and_delete_exam(self, session):
        level_svc = AcademicLevelService(session)
        lvl = level_svc.create_level("LVL-1", "Level 1", 1)
        course_svc = CourseService(session)
        exam = course_svc.create_exam("CS-201", "Data Structures", 120, lvl.id)

        updated = course_svc.update_exam(exam.id, title="Advanced Data Structures", duration_minutes=150)
        assert updated.title == "Advanced Data Structures"
        assert updated.duration_minutes == 150

        assert course_svc.delete_exam(exam.id) is True
        assert course_svc.get_exam(exam.id) is None


# ==============================================================================
# 3. ROOM SERVICE TESTS
# ==============================================================================

class TestRoomService:
    def test_create_and_retrieve_room(self, session):
        svc = RoomService(session)
        room = svc.create_room(room_code="HALL-A", capacity=150, penalty=5, room_id=1)
        assert room.id == 1
        assert room.capacity == 150
        assert room.penalty == 5

        retrieved = svc.get_by_room_code("HALL-A")
        assert retrieved is not None
        assert retrieved.capacity == 150

        by_cap = svc.list_rooms(min_capacity=100)
        assert len(by_cap) == 1
        empty_cap = svc.list_rooms(min_capacity=200)
        assert len(empty_cap) == 0

    def test_room_validations(self, session):
        svc = RoomService(session)

        # Non-positive capacity
        with pytest.raises(ValidationError) as exc:
            svc.create_room(room_code="HALL-0", capacity=0)
        assert exc.value.field == "capacity"

        with pytest.raises(ValidationError) as exc:
            svc.create_room(room_code="HALL-NEG", capacity=-10)
        assert exc.value.field == "capacity"

        # Negative penalty
        with pytest.raises(ValidationError) as exc:
            svc.create_room(room_code="HALL-P", capacity=50, penalty=-1)
        assert exc.value.field == "penalty"

        # Duplicate room code
        svc.create_room(room_code="HALL-UNIQUE", capacity=50)
        with pytest.raises(EntityConflictError):
            svc.create_room(room_code="HALL-UNIQUE", capacity=80)

    def test_room_assignment_dependency_protection(self, session):
        svc = RoomService(session)
        room = svc.create_room(room_code="HALL-B", capacity=100)

        # Create schedule and assignment referencing room
        level = AcademicLevel(id=1, code="LVL-1", name="L1", year_number=1)
        exam = Exam(id=1, course_code="C1", title="T1", duration_minutes=60, academic_level_id=1)
        slot = TimeSlot(id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=120)
        sched = ExamSchedule(id=1, name="Finals", status="FEASIBLE")
        session.add_all([level, exam, slot, sched])
        session.flush()

        assign = ScheduleAssignment(schedule_id=1, exam_id=1, room_id=room.id, time_slot_id=1)
        session.add(assign)
        session.flush()

        # Delete room should raise DependencyConflictError
        with pytest.raises(DependencyConflictError):
            svc.delete_room(room.id)


# ==============================================================================
# 4. TIME SLOT SERVICE TESTS
# ==============================================================================

class TestTimeSlotService:
    def test_create_and_derived_end_time(self, session):
        svc = TimeSlotService(session)
        slot = svc.create_time_slot(
            exam_date="2026-06-01",
            start_time="09:00:00",
            duration_minutes=120,
            penalty=0,
            slot_id=1,
        )
        assert slot.id == 1
        assert slot.exam_date == date(2026, 6, 1)
        assert slot.start_time == time(9, 0)
        assert slot.end_time == time(11, 0)

        # Filter by date
        matched = svc.list_time_slots(target_date="2026-06-01")
        assert len(matched) == 1
        unmatched = svc.list_time_slots(target_date="2026-06-02")
        assert len(unmatched) == 0

    def test_time_slot_validations(self, session):
        svc = TimeSlotService(session)

        # Duration <= 0
        with pytest.raises(ValidationError) as exc:
            svc.create_time_slot("2026-06-01", "09:00", duration_minutes=0)
        assert exc.value.field == "duration_minutes"

        # Invalid date
        with pytest.raises(ValidationError) as exc:
            svc.create_time_slot("invalid-date", "09:00", duration_minutes=60)
        assert exc.value.field == "exam_date"

        # Invalid time
        with pytest.raises(ValidationError) as exc:
            svc.create_time_slot("2026-06-01", "25:99", duration_minutes=60)
        assert exc.value.field == "start_time"


# ==============================================================================
# 5. PROCTOR & AVAILABILITY SERVICE TESTS
# ==============================================================================

class TestProctorService:
    def test_proctor_crud_and_validation(self, session):
        svc = ProctorService(session)
        p = svc.create_proctor("P01", "Dr. Alan Turing", max_exams=8, is_active=True)
        assert p.id == "P01"
        assert p.max_exams == 8

        # Validation: non-positive max_exams
        with pytest.raises(ValidationError) as exc:
            svc.create_proctor("P02", "Dr. Hopper", max_exams=0)
        assert exc.value.field == "max_exams"

        # Validation: empty ID or name
        with pytest.raises(ValidationError) as exc:
            svc.create_proctor("", "Dr. Hopper", max_exams=5)
        assert exc.value.field == "id"

        # Update proctor
        updated = svc.update_proctor("P01", max_exams=12)
        assert updated.max_exams == 12

    def test_proctor_availability_workflow(self, session):
        p_svc = ProctorService(session)
        ts_svc = TimeSlotService(session)

        p1 = p_svc.create_proctor("P1", "Prof. Alice", max_exams=5)
        p2 = p_svc.create_proctor("P2", "Prof. Bob", max_exams=5)
        s1 = ts_svc.create_time_slot("2026-06-01", "09:00", 120, slot_id=1)
        s2 = ts_svc.create_time_slot("2026-06-01", "13:00", 120, slot_id=2)

        # Mark availability
        p_svc.mark_available("P1", 1)
        p_svc.mark_unavailable("P1", 2)
        p_svc.mark_available("P2", 1)

        # Queries
        assert p_svc.get_availability("P1", 1) is True
        assert p_svc.get_availability("P1", 2) is False

        avail_for_s1 = p_svc.list_available_proctors_for_slot(1)
        assert len(avail_for_s1) == 2

        avail_for_s2 = p_svc.list_available_proctors_for_slot(2)
        assert len(avail_for_s2) == 0

        # Available slots for P1
        p1_slots = p_svc.list_available_slots_for_proctor("P1")
        assert len(p1_slots) == 1
        assert p1_slots[0].id == 1

        # Upsert: change P1 from unavailable to available for slot 2
        p_svc.mark_available("P1", 2)
        assert p_svc.get_availability("P1", 2) is True


# ==============================================================================
# 6. STUDENT & ENROLLMENT SERVICE TESTS
# ==============================================================================

class TestStudentAndEnrollmentService:
    def test_student_crud(self, session):
        svc = StudentService(session)
        s = svc.create_student("STU-100", "Charlie Brown", student_id=10)
        assert s.id == 10
        assert s.student_number == "STU-100"

        # Duplicate number
        with pytest.raises(EntityConflictError):
            svc.create_student("STU-100", "Charlie Brown Duplicate")

    def test_enrollment_management(self, session):
        level_svc = AcademicLevelService(session)
        lvl = level_svc.create_level("LVL-1", "L1", 1)

        c_svc = CourseService(session)
        exam1 = c_svc.create_exam("CS-101", "Exam 1", 60, lvl.id, student_count=0, exam_id=1)
        exam2 = c_svc.create_exam("CS-102", "Exam 2", 60, lvl.id, student_count=0, exam_id=2)

        s_svc = StudentService(session)
        stu1 = s_svc.create_student("S-1", "Student One", student_id=1)
        stu2 = s_svc.create_student("S-2", "Student Two", student_id=2)

        e_svc = EnrollmentService(session)
        # Add enrollments
        e1 = e_svc.add_enrollment(exam_id=1, student_id=1)
        e2 = e_svc.add_enrollment(exam_id=1, student_id=2)
        e3 = e_svc.add_enrollment(exam_id=2, student_id=1)

        # Check cached student count incremented
        assert exam1.student_count == 2
        assert exam2.student_count == 1

        # Duplicate enrollment rejected
        with pytest.raises(EntityConflictError):
            e_svc.add_enrollment(exam_id=1, student_id=1)

        # Queries
        students_exam1 = e_svc.list_students_for_exam(1)
        assert len(students_exam1) == 2

        exams_stu1 = e_svc.list_exams_for_student(1)
        assert len(exams_stu1) == 2

        # Remove enrollment
        e_svc.remove_enrollment(exam_id=1, student_id=2)
        assert exam1.student_count == 1
        assert len(e_svc.list_students_for_exam(1)) == 1


# ==============================================================================
# 7. SCHEDULING DATA SERVICE & CONFLICT MATRIX TESTS
# ==============================================================================

class TestSchedulingDataService:
    def test_load_problem_data_assembly_and_conflict_matrix(self, session):
        # 1. Populate minimal problem
        lvl = AcademicLevel(id=1, code="LVL-1", name="Level 1", year_number=1)
        e1 = Exam(id=1, course_code="CS1", title="Exam 1", duration_minutes=90, student_count=2, academic_level_id=1)
        e2 = Exam(id=2, course_code="CS2", title="Exam 2", duration_minutes=90, student_count=2, academic_level_id=1)
        e3 = Exam(id=3, course_code="CS3", title="Exam 3", duration_minutes=90, student_count=1, academic_level_id=1)

        s1 = Student(id=1, student_number="S1", student_name="Alice")
        s2 = Student(id=2, student_number="S2", student_name="Bob")

        # Enrollments:
        # Alice is in CS1, CS2
        # Bob is in CS1, CS2, CS3
        # => CS1 and CS2 share 2 students (Alice, Bob)
        # => CS1 and CS3 share 1 student (Bob)
        # => CS2 and CS3 share 1 student (Bob)
        en1 = Enrollment(id=1, exam_id=1, student_id=1)
        en2 = Enrollment(id=2, exam_id=2, student_id=1)
        en3 = Enrollment(id=3, exam_id=1, student_id=2)
        en4 = Enrollment(id=4, exam_id=2, student_id=2)
        en5 = Enrollment(id=5, exam_id=3, student_id=2)

        room = Room(id=1, room_code="R1", capacity=100, penalty=0)
        slot = TimeSlot(id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=120)
        proctor = Proctor(id="P1", proctor_name="Dr. Smith", max_exams=5, is_active=True)
        avail = ProctorAvailability(id=1, proctor_id="P1", time_slot_id=1, available=True)
        constraint = BenchmarkConstraint(id=1, constraint_type="EXCLUSION", exam_a_id=1, exam_b_id=2, raw_line="EXCLUSION 1 2")

        session.add_all([lvl, e1, e2, e3, s1, s2, en1, en2, en3, en4, en5, room, slot, proctor, avail, constraint])
        session.flush()

        # 2. Load problem data
        svc = SchedulingDataService(session)
        data = svc.load_problem_data()

        assert len(data.exams) == 3
        assert len(data.students) == 2
        assert len(data.rooms) == 1
        assert len(data.time_slots) == 1
        assert len(data.proctors) == 1

        # 3. Verify Conflict Matrix
        assert data.student_conflict_count(1, 2) == 2
        assert data.has_student_conflict(1, 2) is True

        assert data.student_conflict_count(1, 3) == 1
        assert data.student_conflict_count(2, 3) == 1

        # Non-conflicting nonexistent
        assert data.student_conflict_count(1, 999) == 0

        # 4. Verify Constraints separation
        assert len(data.exclusion_constraints) == 1
        assert (1, 2) in data.exclusion_constraints


# ==============================================================================
# 8. DATA READINESS VALIDATION TESTS
# ==============================================================================

class TestDataReadinessValidation:
    def test_complete_valid_dataset_is_ready(self, session):
        lvl = AcademicLevel(id=1, code="LVL-1", name="Level 1", year_number=1)
        e = Exam(id=1, course_code="C1", title="Title 1", duration_minutes=90, student_count=20, academic_level_id=1)
        r = Room(id=1, room_code="HALL-1", capacity=50, penalty=0)
        ts = TimeSlot(id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=120)
        p = Proctor(id="P1", proctor_name="Proctor 1", max_exams=5, is_active=True)
        pa = ProctorAvailability(id=1, proctor_id="P1", time_slot_id=1, available=True)
        session.add_all([lvl, e, r, ts, p, pa])
        session.flush()

        readiness = DataReadinessService(session)
        result = readiness.validate_database()

        assert result.is_ready is True
        assert result.error_count == 0

    def test_readiness_catches_missing_entities(self):
        readiness = DataReadinessService()
        empty_data = SchedulingProblemData()
        result = readiness.validate_problem_data(empty_data)

        assert result.is_ready is False
        assert any("No exams found" in err for err in result.errors)
        assert any("No examination rooms found" in err for err in result.errors)
        assert any("No time slots found" in err for err in result.errors)
        assert any("No proctors found" in err for err in result.errors)

    def test_readiness_catches_invalid_durations_and_capacities(self):
        readiness = DataReadinessService()

        # Problem data with negative room capacity and exam duration exceeding slot
        bad_data = SchedulingProblemData(
            academic_levels={1: AcademicLevelDTO(1, "L1", "Level 1", 1)},
            exams={
                1: ExamDTO(id=1, course_code="C1", title="T1", duration_minutes=180, student_count=10, academic_level_id=1),
                2: ExamDTO(id=2, course_code="C2", title="T2", duration_minutes=-10, student_count=10, academic_level_id=1),
            },
            rooms={
                1: RoomDTO(id=1, room_code="R1", capacity=-20, penalty=-5),
            },
            time_slots={
                1: TimeSlotDTO(id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=120),
            },
            proctors={
                "P1": ProctorDTO(id="P1", proctor_name="P1", max_exams=5),
            },
        )

        result = readiness.validate_problem_data(bad_data)
        assert result.is_ready is False
        assert any("non-positive duration" in err for err in result.errors)
        assert any("exceeds longest time slot" in err for err in result.errors)
        assert any("invalid capacity" in err for err in result.errors)
        assert any("negative penalty" in err for err in result.errors)

    def test_readiness_catches_broken_foreign_references(self):
        readiness = DataReadinessService()

        data_with_broken_refs = SchedulingProblemData(
            academic_levels={1: AcademicLevelDTO(1, "L1", "Level 1", 1)},
            exams={
                1: ExamDTO(id=1, course_code="C1", title="T1", duration_minutes=60, student_count=10, academic_level_id=999),
            },
            rooms={
                1: RoomDTO(id=1, room_code="R1", capacity=50, penalty=0),
            },
            time_slots={
                1: TimeSlotDTO(id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=120),
            },
            proctors={
                "P1": ProctorDTO(id="P1", proctor_name="P1", max_exams=5),
            },
        )

        result = readiness.validate_problem_data(data_with_broken_refs)
        assert result.is_ready is False
        assert any("references non-existent academic level 999" in err for err in result.errors)
