"""
Week 7 Hard Constraint Implementation and Validation Test Suite
================================================================
University of Hail — Automated Exam Scheduling System

Verifies:
  - Task 2: HC1 Room Collision (CP-SAT prevention + Validator detection)
  - Task 3: HC2 Proctor Collision (CP-SAT prevention + Validator detection)
  - Task 4: HC3 Academic Level Conflict (CP-SAT prevention + Validator detection)
  - Task 5: HC4 Room Capacity Compatibility (CP-SAT filtering + Validator detection)
  - Task 6: HC5 Exam Duration Compatibility (CP-SAT filtering + Validator detection)
  - Task 7: HC6 Proctor Availability (CP-SAT prevention + Validator detection)
  - Task 8: HC7 Valid Period Assignment (Domain filtering + Validator detection)
  - Task 9: HC8 Room Availability (Active check + Non-applicable benchmark documentation)
  - Task 10: HC9 Student Conflict Timetabling (Precomputed pairs + CP-SAT + Validator)
  - Task 11: Benchmark Constraint EXAM_COINCIDENCE (CP-SAT + Validator)
  - Task 12: Benchmark Constraint EXCLUSION (CP-SAT + Validator)
  - Task 13: Benchmark Constraint AFTER (Chronological ordering + CP-SAT + Validator)
  - Task 14: Benchmark Constraint ROOM_EXCLUSIVE (CP-SAT + Validator)
  - Task 15: Post-Solution Hard Constraint Validator (Independent verification)
  - Task 16: Comprehensive Hard Constraint Unit & Boundary Tests
  - Task 17: Solve against ITC 2007 Benchmark Instance (simple_set & comp_set1 subset)
             Confirming Hard Constraint Violations == 0 for all feasible schedules.
"""

from collections import defaultdict
from datetime import date, time
import os
import sys
import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.data.itc_parser import ITCParser, ParsedDataset
from app.scheduling.config import SolverConfig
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
from app.scheduling.solver import SchedulingSolver
from app.scheduling.validators import (
    HardConstraintValidationResult,
    HardConstraintValidator,
    HardConstraintViolation,
    validate_hard_constraints,
)


# ==============================================================================
# TEST FIXTURE FACTORIES
# ==============================================================================

def make_base_problem(
    num_exams: int = 2,
    num_rooms: int = 2,
    num_slots: int = 2,
    num_proctors: int = 2,
    exam_duration: int = 90,
    slot_duration: int = 120,
    exam_students: int = 30,
    room_capacity: int = 50,
    same_academic_level: bool = False,
) -> SchedulingProblemData:
    """Constructs a minimal configurable problem instance for constraint testing."""
    levels = {
        1: AcademicLevelDTO(id=1, code="LVL-1", name="Year 1", year_number=1),
        2: AcademicLevelDTO(id=2, code="LVL-2", name="Year 2", year_number=2),
    }

    exams = {}
    for i in range(1, num_exams + 1):
        lvl = 1 if same_academic_level else (1 if i % 2 != 0 else 2)
        exams[i] = ExamDTO(
            id=i,
            course_code=f"CRS-{100 + i}",
            title=f"Course {i}",
            duration_minutes=exam_duration,
            student_count=exam_students,
            academic_level_id=lvl,
        )

    rooms = {}
    for r in range(1, num_rooms + 1):
        rooms[r] = RoomDTO(id=r, room_code=f"HALL-{r}", capacity=room_capacity, penalty=0)

    slots = {}
    for s in range(1, num_slots + 1):
        slots[s] = TimeSlotDTO(
            id=s,
            exam_date=date(2026, 6, 1 + (s - 1) // 3),
            start_time=time(9 + ((s - 1) % 3) * 3, 0),
            duration_minutes=slot_duration,
            penalty=0,
        )

    proctors = {}
    avail_list = []
    proctor_available_slots = defaultdict(set)
    slot_available_proctors = defaultdict(set)

    for p in range(1, num_proctors + 1):
        pid = f"P{p}"
        proctors[pid] = ProctorDTO(id=pid, proctor_name=f"Proctor {p}", max_exams=10, is_active=True)
        for s in slots:
            proctor_available_slots[pid].add(s)
            slot_available_proctors[s].add(pid)
            avail_list.append(ProctorAvailabilityDTO(proctor_id=pid, time_slot_id=s, available=True))

    return SchedulingProblemData(
        academic_levels=levels,
        exams=exams,
        rooms=rooms,
        time_slots=slots,
        proctors=proctors,
        proctor_availabilities=avail_list,
        proctor_available_slots=dict(proctor_available_slots),
        slot_available_proctors=dict(slot_available_proctors),
    )


def load_itc_as_problem_data(
    file_name: str,
    max_exams: int = None,
) -> SchedulingProblemData:
    """Converts a parsed ITC 2007 benchmark instance into a SchedulingProblemData instance."""
    file_path = os.path.join(PROJECT_ROOT, "data", "raw", "itc2007", file_name)
    parser = ITCParser(strict=True)
    parsed = parser.parse_file(file_path)

    # 1. Academic Levels (ITC lacks academic levels; synthesized to demonstrate HC3)
    levels = {
        1: AcademicLevelDTO(id=1, code="LVL-1", name="Undergraduate Year 1", year_number=1),
        2: AcademicLevelDTO(id=2, code="LVL-2", name="Undergraduate Year 2", year_number=2),
        3: AcademicLevelDTO(id=3, code="LVL-3", name="Undergraduate Year 3", year_number=3),
        4: AcademicLevelDTO(id=4, code="LVL-4", name="Undergraduate Year 4", year_number=4),
    }

    # 2. Exams
    parsed_exams = parsed.exams[:max_exams] if max_exams else parsed.exams
    exam_id_set = {e.exam_id for e in parsed_exams}

    exams = {}
    for e in parsed_exams:
        lvl_id = (e.exam_id % 4) + 1
        exams[e.exam_id] = ExamDTO(
            id=e.exam_id,
            course_code=f"CRS-{e.exam_id:03d}",
            title=f"Course Examination {e.exam_id}",
            duration_minutes=e.duration,
            student_count=e.student_count,
            academic_level_id=lvl_id,
        )

    # 3. Rooms
    rooms = {}
    for r in parsed.rooms:
        rooms[r.room_id] = RoomDTO(
            id=r.room_id,
            room_code=f"R-{r.room_id}",
            capacity=r.capacity,
            penalty=r.penalty,
        )

    # 4. Time Slots
    slots = {}
    for p in parsed.periods:
        # Parse DD:MM:YYYY and HH:MM:SS
        d_parts = [int(x) for x in p.date.split(":")]
        exam_date = date(d_parts[2], d_parts[1], d_parts[0])
        t_parts = [int(x) for x in p.start_time.split(":")]
        start_t = time(t_parts[0], t_parts[1], t_parts[2])
        slots[p.period_id] = TimeSlotDTO(
            id=p.period_id,
            exam_date=exam_date,
            start_time=start_t,
            duration_minutes=p.duration,
            penalty=p.penalty,
        )

    # 5. Benchmark constraints (filter to selected exams)
    bench_constraints = []
    exclusive_exams = set()
    cid = 1
    for c in parsed.period_constraints:
        if c.exam_a_id in exam_id_set and (c.exam_b_id is None or c.exam_b_id in exam_id_set):
            bench_constraints.append(BenchmarkConstraintDTO(
                id=cid,
                constraint_type=c.constraint_type,
                exam_a_id=c.exam_a_id,
                exam_b_id=c.exam_b_id,
            ))
            cid += 1

    for c in parsed.room_constraints:
        if c.exam_a_id in exam_id_set:
            bench_constraints.append(BenchmarkConstraintDTO(
                id=cid,
                constraint_type=c.constraint_type,
                exam_a_id=c.exam_a_id,
                exam_b_id=None,
            ))
            if c.constraint_type == "ROOM_EXCLUSIVE":
                exclusive_exams.add(c.exam_a_id)
            cid += 1

    # 6. Student Enrollments and Conflict Matrix
    student_exams = defaultdict(set)
    enrollments = []
    enr_id = 1
    for e in parsed_exams:
        for sid in e.student_ids:
            s_num = int(sid) if (isinstance(sid, int) or (isinstance(sid, str) and sid.isdigit())) else enr_id
            student_exams[sid].add(e.exam_id)
            enrollments.append(EnrollmentDTO(id=enr_id, exam_id=e.exam_id, student_id=s_num))
            enr_id += 1

    conflict_matrix = defaultdict(int)
    for sid, e_set in student_exams.items():
        e_list = sorted(e_set)
        for i in range(len(e_list)):
            for j in range(i + 1, len(e_list)):
                pair = (e_list[i], e_list[j])
                conflict_matrix[pair] += 1

    # 7. Proctors (benchmark lacks proctor data; generate adequate pool)
    num_proctors = max(len(rooms) * 2, 10)
    proctors = {}
    avail_list = []
    proctor_available_slots = defaultdict(set)
    slot_available_proctors = defaultdict(set)

    for p in range(1, num_proctors + 1):
        pid = f"PROC-{p:02d}"
        proctors[pid] = ProctorDTO(id=pid, proctor_name=f"Proctor {p}", max_exams=50, is_active=True)
        for s in slots:
            proctor_available_slots[pid].add(s)
            slot_available_proctors[s].add(pid)
            avail_list.append(ProctorAvailabilityDTO(proctor_id=pid, time_slot_id=s, available=True))

    return SchedulingProblemData(
        academic_levels=levels,
        exams=exams,
        rooms=rooms,
        time_slots=slots,
        proctors=proctors,
        proctor_availabilities=avail_list,
        proctor_available_slots=dict(proctor_available_slots),
        slot_available_proctors=dict(slot_available_proctors),
        benchmark_constraints=bench_constraints,
        conflict_matrix=dict(conflict_matrix),
        room_exclusive_exams=exclusive_exams,
    )


# ==============================================================================
# TASK 2: HC1 ROOM COLLISION TESTS
# ==============================================================================

class TestHC1RoomCollision:
    """
    HC1: A room cannot host two exams in the same time slot.
    For any room R and period P: sum_{exams} assigned to (R, P) <= 1.
    """

    def test_solver_prevents_room_collision_infeasible_when_crowded(self):
        """2 exams, 1 room, 1 slot -> Room collision unavoidable, solver must report INFEASIBLE."""
        prob = make_base_problem(num_exams=2, num_rooms=1, num_slots=1, num_proctors=2)
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status == SolverStatus.INFEASIBLE
        assert len(res.assignments) == 0

    def test_solver_succeeds_when_adequate_rooms(self):
        """2 exams, 2 rooms, 1 slot -> Feasible, exams placed in different rooms."""
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=1, num_proctors=2)
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        assert len(res.assignments) == 2
        # Verify rooms are distinct
        assigned_rooms = [a.room_id for a in res.assignments]
        assert len(set(assigned_rooms)) == 2
        assert len(res.hard_constraint_violations) == 0

    def test_validator_detects_deliberate_room_collision(self):
        """Validator directly detects two exams assigned to the same room and slot."""
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=2, num_proctors=2)
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=2, time_slot_id=1, room_id=1, proctor_id="P2"),  # Collision on (Slot 1, Room 1)
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert any(v.constraint == "HC1_ROOM_COLLISION" for v in val_res.violations)
        hc1_v = [v for v in val_res.violations if v.constraint == "HC1_ROOM_COLLISION"][0]
        assert hc1_v.room == 1
        assert hc1_v.time_slot == 1
        assert set(hc1_v.exams) == {1, 2}


# ==============================================================================
# TASK 3: HC2 PROCTOR COLLISION TESTS
# ==============================================================================

class TestHC2ProctorCollision:
    """
    HC2: A proctor cannot supervise two examinations simultaneously.
    For any proctor Q and period P: sum_{exams} assigned to (Q, P) <= 1.
    """

    def test_solver_prevents_proctor_collision_infeasible_when_proctor_shortage(self):
        """2 exams, 2 rooms, 1 slot, but only 1 proctor -> Proctor collision unavoidable, must be INFEASIBLE."""
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=1, num_proctors=1)
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status == SolverStatus.INFEASIBLE

    def test_solver_succeeds_when_adequate_proctors(self):
        """2 exams, 2 rooms, 1 slot, 2 proctors -> Feasible with distinct proctors."""
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=1, num_proctors=2)
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        proctors_assigned = [a.proctor_id for a in res.assignments]
        assert len(set(proctors_assigned)) == 2
        assert len(res.hard_constraint_violations) == 0

    def test_validator_detects_deliberate_proctor_collision(self):
        """Validator detects a proctor double-booked at the same time slot."""
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=2, num_proctors=2)
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=2, time_slot_id=1, room_id=2, proctor_id="P1"),  # Proctor P1 double-booked
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert any(v.constraint == "HC2_PROCTOR_COLLISION" for v in val_res.violations)
        hc2_v = [v for v in val_res.violations if v.constraint == "HC2_PROCTOR_COLLISION"][0]
        assert hc2_v.proctor == "P1"
        assert hc2_v.time_slot == 1
        assert set(hc2_v.exams) == {1, 2}


# ==============================================================================
# TASK 4: HC3 SAME ACADEMIC LEVEL CONFLICT TESTS
# ==============================================================================

class TestHC3AcademicLevelConflict:
    """
    HC3: Two exams belonging to the same academic level cannot be scheduled simultaneously.
    If level(A) == level(B), then period(A) != period(B).
    (Supplemental project-specific logic; not an original ITC2007 field).
    """

    def test_solver_prevents_same_level_collision_infeasible_with_one_slot(self):
        """2 exams belonging to level 1, 2 rooms, 2 proctors, but only 1 slot -> INFEASIBLE."""
        prob = make_base_problem(
            num_exams=2, num_rooms=2, num_slots=1, num_proctors=2, same_academic_level=True
        )
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status == SolverStatus.INFEASIBLE

    def test_solver_permits_different_levels_same_slot(self):
        """2 exams with different levels can share Slot 1 in different rooms."""
        prob = make_base_problem(
            num_exams=2, num_rooms=2, num_slots=1, num_proctors=2, same_academic_level=False
        )
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        assert len(res.assignments) == 2
        assert res.assignments[0].time_slot_id == res.assignments[1].time_slot_id == 1
        assert len(res.hard_constraint_violations) == 0

    def test_validator_detects_deliberate_same_level_collision(self):
        """Validator detects two exams of the same level scheduled at the same time slot."""
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=2, num_proctors=2, same_academic_level=True)
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=2, time_slot_id=1, room_id=2, proctor_id="P2"),  # Both level 1 at Slot 1
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert any(v.constraint == "HC3_LEVEL_CONFLICT" for v in val_res.violations)
        hc3_v = [v for v in val_res.violations if v.constraint == "HC3_LEVEL_CONFLICT"][0]
        assert hc3_v.time_slot == 1
        assert set(hc3_v.exams) == {1, 2}


# ==============================================================================
# TASK 5: HC4 ROOM CAPACITY TESTS
# ==============================================================================

class TestHC4RoomCapacity:
    """
    HC4: room.capacity >= exam.student_count.
    An exam with 120 students cannot be scheduled in a room with 100 capacity.
    """

    def test_solver_filters_out_under_capacity_rooms(self):
        """Exam 1 has 120 students; Room 1 has 100 capacity; Room 2 has 150 capacity.
        Solver must choose Room 2, never Room 1.
        """
        prob = make_base_problem(num_exams=1, num_rooms=2, num_slots=1, num_proctors=1)
        prob.exams[1] = ExamDTO(
            id=1, course_code="CS-BIG", title="Large Exam", duration_minutes=90, student_count=120, academic_level_id=1
        )
        prob.rooms[1] = RoomDTO(id=1, room_code="HALL-SMALL", capacity=100)
        prob.rooms[2] = RoomDTO(id=2, room_code="HALL-LARGE", capacity=150)

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        assert len(res.assignments) == 1
        assert res.assignments[0].room_id == 2  # Must select Room 2 (capacity 150)
        assert len(res.hard_constraint_violations) == 0

    def test_solver_infeasible_if_no_room_has_sufficient_capacity(self):
        """Exam has 120 students; all rooms have 100 capacity -> INFEASIBLE."""
        prob = make_base_problem(num_exams=1, num_rooms=1, num_slots=1, num_proctors=1)
        prob.exams[1] = ExamDTO(
            id=1, course_code="CS-BIG", title="Large Exam", duration_minutes=90, student_count=120, academic_level_id=1
        )
        prob.rooms[1] = RoomDTO(id=1, room_code="HALL-SMALL", capacity=100)

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status == SolverStatus.INFEASIBLE

    def test_validator_detects_deliberate_room_capacity_breach(self):
        """Validator detects when exam cohort size exceeds assigned venue capacity."""
        prob = make_base_problem(num_exams=1, num_rooms=1, num_slots=1, num_proctors=1)
        prob.exams[1] = ExamDTO(
            id=1, course_code="CS-BIG", title="Large Exam", duration_minutes=90, student_count=120, academic_level_id=1
        )
        prob.rooms[1] = RoomDTO(id=1, room_code="HALL-SMALL", capacity=100)

        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1")
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert any(v.constraint == "HC4_ROOM_CAPACITY" for v in val_res.violations)
        hc4_v = [v for v in val_res.violations if v.constraint == "HC4_ROOM_CAPACITY"][0]
        assert hc4_v.room == 1
        assert 1 in hc4_v.exams


# ==============================================================================
# TASK 6: HC5 EXAM DURATION TESTS
# ==============================================================================

class TestHC5ExamDuration:
    """
    HC5: time_slot.duration >= exam.duration.
    An exam with 120 minutes duration cannot be scheduled in a 90 minute slot.
    """

    def test_solver_filters_out_short_slots(self):
        """Exam duration = 120m; Slot 1 = 90m; Slot 2 = 120m -> Solver picks Slot 2."""
        prob = make_base_problem(num_exams=1, num_rooms=1, num_slots=2, num_proctors=1)
        prob.exams[1] = ExamDTO(
            id=1, course_code="CS-LONG", title="Long Exam", duration_minutes=120, student_count=30, academic_level_id=1
        )
        prob.time_slots[1] = TimeSlotDTO(
            id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=90
        )
        prob.time_slots[2] = TimeSlotDTO(
            id=2, exam_date=date(2026, 6, 1), start_time=time(13, 0), duration_minutes=120
        )

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        assert len(res.assignments) == 1
        assert res.assignments[0].time_slot_id == 2  # Must select Slot 2
        assert len(res.hard_constraint_violations) == 0

    def test_solver_infeasible_if_no_slot_has_sufficient_duration(self):
        """Exam duration = 120m; all available slots = 90m -> INFEASIBLE."""
        prob = make_base_problem(num_exams=1, num_rooms=1, num_slots=1, num_proctors=1)
        prob.exams[1] = ExamDTO(
            id=1, course_code="CS-LONG", title="Long Exam", duration_minutes=120, student_count=30, academic_level_id=1
        )
        prob.time_slots[1] = TimeSlotDTO(
            id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=90
        )

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status == SolverStatus.INFEASIBLE

    def test_validator_detects_deliberate_duration_breach(self):
        """Validator detects when exam duration exceeds assigned period length."""
        prob = make_base_problem(num_exams=1, num_rooms=1, num_slots=1, num_proctors=1)
        prob.exams[1] = ExamDTO(
            id=1, course_code="CS-LONG", title="Long Exam", duration_minutes=120, student_count=30, academic_level_id=1
        )
        prob.time_slots[1] = TimeSlotDTO(
            id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=90
        )

        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1")
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert any(v.constraint == "HC5_EXAM_DURATION" for v in val_res.violations)
        hc5_v = [v for v in val_res.violations if v.constraint == "HC5_EXAM_DURATION"][0]
        assert hc5_v.time_slot == 1
        assert 1 in hc5_v.exams


# ==============================================================================
# TASK 7: HC6 PROCTOR AVAILABILITY TESTS
# ==============================================================================

class TestHC6ProctorAvailability:
    """
    HC6: An exam can only use proctor Q in slot P if availability(Q, P) == True.
    """

    def test_solver_respects_proctor_availability(self):
        """Proctor P1 available only in Slot 1; Proctor P2 available only in Slot 2.
        Exams must be paired strictly with their available slots.
        """
        prob = make_base_problem(num_exams=2, num_rooms=1, num_slots=2, num_proctors=2)
        # P1 only in slot 1; P2 only in slot 2
        prob.proctor_available_slots = {"P1": {1}, "P2": {2}}
        prob.slot_available_proctors = {1: {"P1"}, 2: {"P2"}}

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        for a in res.assignments:
            if a.time_slot_id == 1:
                assert a.proctor_id == "P1"
            elif a.time_slot_id == 2:
                assert a.proctor_id == "P2"
        assert len(res.hard_constraint_violations) == 0

    def test_solver_infeasible_when_proctor_completely_unavailable(self):
        """Proctor P1 has no availability in any slot -> INFEASIBLE."""
        prob = make_base_problem(num_exams=1, num_rooms=1, num_slots=1, num_proctors=1)
        prob.proctor_available_slots = {"P1": set()}
        prob.slot_available_proctors = {1: set()}

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status == SolverStatus.INFEASIBLE

    def test_validator_detects_deliberate_proctor_unavailability(self):
        """Validator detects when a proctor is assigned during an unavailable period."""
        prob = make_base_problem(num_exams=1, num_rooms=1, num_slots=2, num_proctors=1)
        prob.proctor_available_slots = {"P1": {1}}  # P1 available in Slot 1 only
        prob.slot_available_proctors = {1: {"P1"}, 2: set()}

        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=2, room_id=1, proctor_id="P1")  # Assigned to Slot 2
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert any(v.constraint == "HC6_PROCTOR_AVAILABILITY" for v in val_res.violations)
        hc6_v = [v for v in val_res.violations if v.constraint == "HC6_PROCTOR_AVAILABILITY"][0]
        assert hc6_v.proctor == "P1"
        assert hc6_v.time_slot == 2


# ==============================================================================
# TASK 8: HC7 VALID PERIOD ASSIGNMENT TESTS
# ==============================================================================

class TestHC7ValidPeriodAssignment:
    """
    HC7: An exam must not be assigned outside its valid period domain.
    """

    def test_validator_detects_unknown_period_id(self):
        """Validator detects when an assignment references an invalid time slot ID."""
        prob = make_base_problem(num_exams=1, num_rooms=1, num_slots=1, num_proctors=1)
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=999, room_id=1, proctor_id="P1")
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert any("unknown time_slot_id 999" in v.description for v in val_res.violations)


# ==============================================================================
# TASK 9: HC8 ROOM AVAILABILITY TESTS
# ==============================================================================

class TestHC8RoomAvailability:
    """
    HC8: Room availability where applicable.
    In ITC 2007 Track 1 benchmarks, rooms are uniformly available across all periods;
    period-specific room unavailability matrices do not exist in the source data.
    Our implementation enforces that rooms are active and verified.
    """

    def test_room_availability_in_benchmark_documented(self):
        """Verify that rooms in parsed ITC instances are universally available."""
        prob = load_itc_as_problem_data("simple_set.exam")
        # Every room is available in every period in standard ITC2007
        assert len(prob.rooms) == 6
        for r_id, room in prob.rooms.items():
            assert room.capacity > 0

    def test_validator_detects_unknown_room_reference(self):
        """Validator detects when an assignment references a non-existent room."""
        prob = make_base_problem(num_exams=1, num_rooms=1, num_slots=1, num_proctors=1)
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=777, proctor_id="P1")
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert any("unknown room_id 777" in v.description for v in val_res.violations)


# ==============================================================================
# TASK 10: HC9 STUDENT EXAM CONFLICT TESTS
# ==============================================================================

class TestHC9StudentConflict:
    """
    HC9: If Student S is enrolled in Exams A and B, period(A) != period(B).
    Conflict pairs are built efficiently from enrollment data.
    """

    def test_solver_prevents_student_conflict_infeasible_when_single_slot(self):
        """Exams 1 and 2 share enrolled students, but only 1 slot is available -> INFEASIBLE."""
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=1, num_proctors=2)
        # Register student clash: Student S1 enrolled in both Exam 1 and Exam 2
        prob.conflict_matrix = {(1, 2): 1}

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status == SolverStatus.INFEASIBLE

    def test_solver_succeeds_when_distinct_slots_available(self):
        """Exams 1 and 2 share students; 2 slots available -> Solver assigns them to different slots."""
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=2, num_proctors=2)
        prob.conflict_matrix = {(1, 2): 5}  # 5 shared students

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        assert len(res.assignments) == 2
        slot_a = [a.time_slot_id for a in res.assignments if a.exam_id == 1][0]
        slot_b = [a.time_slot_id for a in res.assignments if a.exam_id == 2][0]
        assert slot_a != slot_b
        assert len(res.hard_constraint_violations) == 0

    def test_validator_detects_deliberate_student_conflict(self):
        """Validator detects when two exams sharing enrolled students are placed in the same slot."""
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=2, num_proctors=2)
        prob.conflict_matrix = {(1, 2): 10}

        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=2, time_slot_id=1, room_id=2, proctor_id="P2"),  # Both in Slot 1
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert any(v.constraint == "HC9_STUDENT_CONFLICT" for v in val_res.violations)
        hc9_v = [v for v in val_res.violations if v.constraint == "HC9_STUDENT_CONFLICT"][0]
        assert hc9_v.time_slot == 1
        assert set(hc9_v.exams) == {1, 2}


# ==============================================================================
# TASKS 11-14: ITC 2007 BENCHMARK INSTITUTIONAL HARD CONSTRAINTS
# ==============================================================================

class TestBenchmarkInstitutionalConstraints:
    """
    Tests for ITC 2007 institutional hard constraints:
      - Task 11: EXAM_COINCIDENCE
      - Task 12: EXCLUSION
      - Task 13: AFTER
      - Task 14: ROOM_EXCLUSIVE
    """

    def test_exam_coincidence_solver_and_validator(self):
        """EXAM_COINCIDENCE: Exams A and B must be scheduled in the SAME period."""
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=2, num_proctors=2)
        prob.benchmark_constraints = [
            BenchmarkConstraintDTO(id=1, constraint_type="EXAM_COINCIDENCE", exam_a_id=1, exam_b_id=2)
        ]

        # 1. Solver assigns to identical slot
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        slot_map = {a.exam_id: a.time_slot_id for a in res.assignments}
        assert slot_map[1] == slot_map[2]
        assert len(res.hard_constraint_violations) == 0

        # 2. Validator detects violation if forced to different slots
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=2, time_slot_id=2, room_id=2, proctor_id="P2"),
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert any(v.constraint == "BC_EXAM_COINCIDENCE" for v in val_res.violations)

    def test_exclusion_solver_and_validator(self):
        """EXCLUSION: Exams A and B must NOT coincide in the same period."""
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=2, num_proctors=2)
        prob.benchmark_constraints = [
            BenchmarkConstraintDTO(id=1, constraint_type="EXCLUSION", exam_a_id=1, exam_b_id=2)
        ]

        # 1. Solver assigns to different slots
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        slot_map = {a.exam_id: a.time_slot_id for a in res.assignments}
        assert slot_map[1] != slot_map[2]
        assert len(res.hard_constraint_violations) == 0

        # 2. Validator detects violation if placed in same slot
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=2, time_slot_id=1, room_id=2, proctor_id="P2"),
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert any(v.constraint == "BC_EXCLUSION" for v in val_res.violations)

    def test_after_precedence_solver_and_validator(self):
        """AFTER: Exam A must be scheduled AFTER Exam B (chronological rank_a > rank_b)."""
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=3, num_proctors=2)
        prob.benchmark_constraints = [
            BenchmarkConstraintDTO(id=1, constraint_type="AFTER", exam_a_id=1, exam_b_id=2)
        ]

        # 1. Solver respects chronological ordering
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        slot_map = {a.exam_id: a.time_slot_id for a in res.assignments}
        ranks = prob.get_chronological_slot_ranks()
        assert ranks[slot_map[1]] > ranks[slot_map[2]]
        assert len(res.hard_constraint_violations) == 0

        # 2. Validator detects violation if A occurs at or before B
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1"),  # Slot 1 is before Slot 2
            ExamAssignment(exam_id=2, time_slot_id=2, room_id=2, proctor_id="P2"),
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert any(v.constraint == "BC_AFTER" for v in val_res.violations)

    def test_room_exclusive_solver_and_validator(self):
        """ROOM_EXCLUSIVE: Exam requires exclusive occupancy of its assigned room."""
        prob = make_base_problem(num_exams=2, num_rooms=1, num_slots=2, num_proctors=2)
        prob.room_exclusive_exams = {1}
        prob.benchmark_constraints = [
            BenchmarkConstraintDTO(id=1, constraint_type="ROOM_EXCLUSIVE", exam_a_id=1, exam_b_id=None)
        ]

        # 1. Solver schedules in different slots (since only 1 room exists)
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        slot_map = {a.exam_id: a.time_slot_id for a in res.assignments}
        assert slot_map[1] != slot_map[2]
        assert len(res.hard_constraint_violations) == 0

        # 2. Validator detects violation if room is shared simultaneously
        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=2, time_slot_id=1, room_id=1, proctor_id="P2"),
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert any(v.constraint == "BC_ROOM_EXCLUSIVE" for v in val_res.violations)


# ==============================================================================
# TASK 15: INDEPENDENT POST-SOLUTION HARD CONSTRAINT VALIDATOR TESTS
# ==============================================================================

class TestHardConstraintValidatorDirect:
    """Direct tests verifying that the validator functions independently of CP-SAT."""

    def test_clean_schedule_passes_with_zero_violations(self):
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=2, num_proctors=2)
        valid_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=2, time_slot_id=2, room_id=2, proctor_id="P2"),
        ]
        val_res = validate_hard_constraints(prob, valid_assignments)
        assert val_res.is_valid is True
        assert len(val_res.violations) == 0
        assert val_res.total_violations == 0

    def test_violation_as_dict_format_matches_specifications(self):
        """Verify Task 15 violation dictionary format: constraint, exams, room, time_slot, proctor, description."""
        v = HardConstraintViolation(
            constraint="HC1_ROOM_COLLISION",
            exams=[1, 2],
            room=1,
            time_slot=3,
            description="Room double-booking test.",
        )
        d = v.as_dict()
        assert d["constraint"] == "HC1_ROOM_COLLISION"
        assert d["exams"] == [1, 2]
        assert d["room"] == 1
        assert d["time_slot"] == 3
        assert d["description"] == "Room double-booking test."

    def test_multi_violation_schedule_reports_all_distinct_types(self):
        """Construct a severely corrupted schedule and ensure all distinct violation types are collected."""
        prob = make_base_problem(num_exams=2, num_rooms=1, num_slots=1, num_proctors=1, same_academic_level=True)
        prob.conflict_matrix = {(1, 2): 4}
        prob.exams[1] = ExamDTO(
            id=1, course_code="CS-101", title="C1", duration_minutes=180, student_count=200, academic_level_id=1
        )
        prob.rooms[1] = RoomDTO(id=1, room_code="HALL-1", capacity=50)  # Under capacity
        prob.time_slots[1] = TimeSlotDTO(
            id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=60  # Under duration
        )

        bad_assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=2, time_slot_id=1, room_id=1, proctor_id="P1"),
        ]
        val_res = validate_hard_constraints(prob, bad_assignments)
        assert val_res.is_valid is False
        assert "HC1_ROOM_COLLISION" in val_res.violation_count_by_type
        assert "HC2_PROCTOR_COLLISION" in val_res.violation_count_by_type
        assert "HC3_LEVEL_CONFLICT" in val_res.violation_count_by_type
        assert "HC4_ROOM_CAPACITY" in val_res.violation_count_by_type
        assert "HC5_EXAM_DURATION" in val_res.violation_count_by_type
        assert "HC9_STUDENT_CONFLICT" in val_res.violation_count_by_type


# ==============================================================================
# TASK 17: RUN AGAINST INITIAL ITC BENCHMARK INSTANCE
# ==============================================================================

class TestITCBenchmarkSolving:
    """
    Solves against real ITC 2007 benchmark instances and validates that:
    Hard Constraint Violations = 0 for any schedule reported as feasible.
    """

    def test_solve_simple_set_contradictory_coincidence_detected_as_infeasible(self):
        """
        data/raw/itc2007/simple_set.exam contains an inherent logical contradiction:
        Line 24 declares '3, EXAM_COINCIDENCE, 4' (period(3) == period(4)),
        but Exam 3 and Exam 4 share enrolled students (e.g. 4124, 5935, 12677),
        which under HC9 requires period(3) != period(4).
        The CP-SAT solver must mathematically detect this impossibility and report INFEASIBLE.
        """
        prob = load_itc_as_problem_data("simple_set.exam")
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0, num_workers=1))
        res = solver.solve(prob)
        assert res.status == SolverStatus.INFEASIBLE
        assert len(res.assignments) == 0

    def test_solve_simple_set_feasible_when_coincidence_contradiction_removed(self):
        """
        When the contradictory coincidence constraint between clashing exams is removed,
        simple_set.exam must solve to FEASIBLE/OPTIMAL with ZERO hard violations.
        """
        prob = load_itc_as_problem_data("simple_set.exam")
        # Filter out the contradictory coincidence constraints (3, 4) and (5, 6)
        prob.benchmark_constraints = [
            c for c in prob.benchmark_constraints
            if not ("COINCIDENCE" in c.constraint_type.upper() and (c.exam_a_id, c.exam_b_id) in [(3, 4), (5, 6)])
        ]
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=15.0, num_workers=2))
        res = solver.solve(prob)

        assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        assert len(res.assignments) == 7
        assert len(res.hard_constraint_violations) == 0
        assert res.validation_result is not None
        assert res.validation_result.is_valid is True
        assert res.validation_result.total_violations == 0

    def test_solve_exam_comp_set1_documented_subset(self):
        """
        Solves a documented subset (20 exams) of exam_comp_set1.exam:
        Full instance has 607 exams, 54 periods, 7 rooms, 7483 students.
        To ensure reproducible test runtime within CI limits, we solve the first 20 exams
        across the full 54 periods and 7 rooms, checking all hard constraints.
        """
        prob = load_itc_as_problem_data("exam_comp_set1.exam", max_exams=20)
        assert len(prob.exams) == 20
        assert len(prob.rooms) == 7
        assert len(prob.time_slots) == 54

        solver = SchedulingSolver(SolverConfig(time_limit_seconds=20.0, num_workers=2))
        res = solver.solve(prob)

        assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        assert len(res.assignments) == 20

        # Week 7 Success Criterion: Zero Hard Violations
        assert len(res.hard_constraint_violations) == 0
        assert res.validation_result is not None
        assert res.validation_result.is_valid is True
        assert res.validation_result.total_violations == 0
