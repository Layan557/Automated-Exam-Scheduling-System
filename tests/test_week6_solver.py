"""
Week 6 Automated Test Suite — Core Constraint-Based Scheduling Model
===================================================================
University of Hail — Automated Exam Scheduling System
Week 6 Implementation Verification

Validates:
  1. SolverConfig hyperparameter management and bounds validation.
  2. Admissible domain precomputation and candidate filtering (DF-DUR, DF-CAP, DF-PROC).
  3. SchedulingModelBuilder CP-SAT model construction and assignment constraint.
  4. SolutionExtractor correctness and error handling.
  5. StructuralSolutionValidator integrity and violation reporting.
  6. Tiny deterministic feasible test cases (FEASIBLE / OPTIMAL).
  7. Infeasible test cases (exceeded duration, exceeded capacity, unavailable proctor).
  8. Solver performance metrics and statistics collection.
  9. Backwards compatibility for ScheduleSolverSkeleton and ScheduleResult.
"""

from datetime import date, time
import pytest

from app.scheduling.config import SolverConfig
from app.scheduling.model_builder import SchedulingModelBuilder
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
from app.scheduling.result import (
    ExamAssignment,
    ScheduleResult,
    SchedulingResult,
    SolverStatus,
)
from app.scheduling.solution_extractor import (
    SolutionExtractionError,
    SolutionExtractor,
)
from app.scheduling.solver import (
    ScheduleSolverSkeleton,
    SchedulingSolver,
)
from app.scheduling.validators import (
    StructuralSolutionValidator,
    validate_solution,
)
from app.scheduling.variables import CandidateAssignment, SchedulingVariables


# ==============================================================================
# TEST FIXTURE FACTORY: TINY CONTROLLED PROBLEM
# ==============================================================================

def create_tiny_problem_data(
    exam_duration_1: int = 90,
    exam_duration_2: int = 120,
    exam_duration_3: int = 90,
    exam_students_1: int = 30,
    exam_students_2: int = 40,
    exam_students_3: int = 25,
    room_capacity_1: int = 50,
    room_capacity_2: int = 100,
    slot_duration_all: int = 120,
    p1_available_all: bool = True,
    p2_available_all: bool = True,
    p3_available_all: bool = True,
) -> SchedulingProblemData:
    """
    Constructs a controlled, deterministic synthetic test fixture:
      - 3 exams
      - 2 rooms
      - 3 time slots
      - 3 proctors
    Independent of ITC 2007 benchmark files.
    """
    levels = {
        1: AcademicLevelDTO(id=1, code="LVL-1", name="Year 1", year_number=1),
        2: AcademicLevelDTO(id=2, code="LVL-2", name="Year 2", year_number=2),
    }

    exams = {
        1: ExamDTO(
            id=1,
            course_code="CS-101",
            title="Programming I",
            duration_minutes=exam_duration_1,
            student_count=exam_students_1,
            academic_level_id=1,
        ),
        2: ExamDTO(
            id=2,
            course_code="MATH-201",
            title="Linear Algebra",
            duration_minutes=exam_duration_2,
            student_count=exam_students_2,
            academic_level_id=2,
        ),
        3: ExamDTO(
            id=3,
            course_code="CS-102",
            title="Data Structures",
            duration_minutes=exam_duration_3,
            student_count=exam_students_3,
            academic_level_id=1,
        ),
    }

    rooms = {
        1: RoomDTO(id=1, room_code="HALL-101", capacity=room_capacity_1, penalty=0),
        2: RoomDTO(id=2, room_code="HALL-102", capacity=room_capacity_2, penalty=0),
    }

    slots = {
        1: TimeSlotDTO(
            id=1,
            exam_date=date(2026, 6, 1),
            start_time=time(9, 0),
            duration_minutes=slot_duration_all,
            penalty=0,
        ),
        2: TimeSlotDTO(
            id=2,
            exam_date=date(2026, 6, 1),
            start_time=time(13, 0),
            duration_minutes=slot_duration_all,
            penalty=0,
        ),
        3: TimeSlotDTO(
            id=3,
            exam_date=date(2026, 6, 2),
            start_time=time(9, 0),
            duration_minutes=slot_duration_all,
            penalty=0,
        ),
    }

    proctors = {
        "P1": ProctorDTO(id="P1", proctor_name="Dr. Tariq", max_exams=10, is_active=True),
        "P2": ProctorDTO(id="P2", proctor_name="Dr. Noura", max_exams=10, is_active=True),
        "P3": ProctorDTO(id="P3", proctor_name="Dr. Fahad", max_exams=10, is_active=True),
    }

    # Proctors availability maps
    proctor_available_slots = {}
    if p1_available_all:
        proctor_available_slots["P1"] = {1, 2, 3}
    else:
        proctor_available_slots["P1"] = set()

    if p2_available_all:
        proctor_available_slots["P2"] = {1, 2, 3}
    else:
        proctor_available_slots["P2"] = set()

    if p3_available_all:
        proctor_available_slots["P3"] = {1, 2, 3}
    else:
        proctor_available_slots["P3"] = set()

    slot_available_proctors = {1: set(), 2: set(), 3: set()}
    avail_list = []
    for pid, sids in proctor_available_slots.items():
        for sid in sids:
            slot_available_proctors[sid].add(pid)
            avail_list.append(ProctorAvailabilityDTO(proctor_id=pid, time_slot_id=sid, available=True))

    return SchedulingProblemData(
        academic_levels=levels,
        exams=exams,
        rooms=rooms,
        time_slots=slots,
        proctors=proctors,
        proctor_availabilities=avail_list,
        proctor_available_slots=proctor_available_slots,
        slot_available_proctors=slot_available_proctors,
    )


# ==============================================================================
# 1. SOLVER CONFIGURATION TESTS
# ==============================================================================

class TestSolverConfig:
    def test_default_config(self):
        config = SolverConfig()
        assert config.time_limit_seconds == 300.0
        assert config.num_workers == 8
        assert config.random_seed == 42
        assert config.log_search_progress is False
        assert config.stop_after_first_solution is False

    def test_custom_config(self):
        config = SolverConfig(
            time_limit_seconds=60.0,
            num_workers=4,
            random_seed=123,
            log_search_progress=True,
            stop_after_first_solution=True,
        )
        assert config.time_limit_seconds == 60.0
        assert config.num_workers == 4
        assert config.random_seed == 123
        assert config.log_search_progress is True
        assert config.stop_after_first_solution is True

    def test_invalid_config_raises(self):
        with pytest.raises(ValueError, match="time_limit_seconds must be positive"):
            SolverConfig(time_limit_seconds=0.0)

        with pytest.raises(ValueError, match="time_limit_seconds must be positive"):
            SolverConfig(time_limit_seconds=-10.0)

        with pytest.raises(ValueError, match="num_workers must be at least 1"):
            SolverConfig(num_workers=0)


# ==============================================================================
# 2. DOMAIN PRECOMPUTATION AND FILTERING TESTS
# ==============================================================================

class TestDomainPrecomputationAndFiltering:
    def test_duration_filtering_excludes_shorter_periods(self):
        problem = create_tiny_problem_data()
        # Add a 60-minute time slot (Slot 4)
        problem.time_slots[4] = TimeSlotDTO(
            id=4,
            exam_date=date(2026, 6, 2),
            start_time=time(14, 0),
            duration_minutes=60,
        )
        problem.proctor_available_slots["P1"].add(4)
        problem.proctor_available_slots["P2"].add(4)
        problem.proctor_available_slots["P3"].add(4)

        builder = SchedulingModelBuilder(problem)
        domains = builder.precompute_domains()

        # Exam 2 duration is 120m -> should NOT include slot 4 (60m)
        assert 4 not in domains[2].valid_time_slot_ids
        # Exam 1 duration is 90m -> should NOT include slot 4 (60m)
        assert 4 not in domains[1].valid_time_slot_ids

    def test_capacity_filtering_excludes_smaller_rooms(self):
        problem = create_tiny_problem_data()
        # Exam 2 has 40 students. Room 1 has capacity 30 (smaller than 40), Room 2 has capacity 100
        problem.rooms[1] = RoomDTO(id=1, room_code="TINY", capacity=30)
        builder = SchedulingModelBuilder(problem)
        domains = builder.precompute_domains()

        # Exam 2 (40 students) cannot use Room 1 (capacity 30)
        assert 1 not in domains[2].valid_room_ids
        assert 2 in domains[2].valid_room_ids

        # Exam 3 (25 students) CAN use Room 1 (capacity 30)
        assert 1 in domains[3].valid_room_ids
        assert 2 in domains[3].valid_room_ids

    def test_proctor_availability_filters_incompatible_slots(self):
        problem = create_tiny_problem_data()
        # P1 only available in Slot 1, P2 only in Slot 2, P3 unavailable everywhere
        problem.proctor_available_slots["P1"] = {1}
        problem.proctor_available_slots["P2"] = {2}
        problem.proctor_available_slots["P3"] = set()

        builder = SchedulingModelBuilder(problem)
        domains = builder.precompute_domains()

        # For slot 1, only P1 is available
        assert domains[1].valid_proctor_ids_by_slot[1] == ["P1"]
        # For slot 2, only P2 is available
        assert domains[1].valid_proctor_ids_by_slot[2] == ["P2"]
        # For slot 3, zero proctors available
        assert domains[1].valid_proctor_ids_by_slot[3] == []

    def test_inactive_proctor_is_ignored(self):
        problem = create_tiny_problem_data()
        # Mark P1 as inactive
        problem.proctors["P1"] = ProctorDTO(id="P1", proctor_name="Dr. Tariq", is_active=False)

        builder = SchedulingModelBuilder(problem)
        domains = builder.precompute_domains()

        for d in domains.values():
            for p_list in d.valid_proctor_ids_by_slot.values():
                assert "P1" not in p_list


# ==============================================================================
# 3. SCHEDULING MODEL BUILDER TESTS
# ==============================================================================

class TestSchedulingModelBuilder:
    def test_build_context_and_variables(self):
        problem = create_tiny_problem_data()
        builder = SchedulingModelBuilder(problem, SolverConfig(time_limit_seconds=10.0))
        context = builder.build()

        assert context.model is not None
        assert context.candidate_count > 0
        assert context.variables.total_candidates == context.candidate_count
        assert context.variables.total_assignment_vars == context.candidate_count

        # Check each exam has channeled integer variables
        for exam_id in problem.exams:
            assert exam_id in context.variables.slot_vars
            assert exam_id in context.variables.room_vars

    def test_exact_one_assignment_per_exam_built(self):
        problem = create_tiny_problem_data()
        builder = SchedulingModelBuilder(problem)
        context = builder.build()

        # Each exam must have a non-empty candidate list
        for exam_id in problem.exams:
            cands = context.variables.get_candidates_for_exam(exam_id)
            assert len(cands) > 0


# ==============================================================================
# 4. SOLUTION EXTRACTOR TESTS
# ==============================================================================

class TestSolutionExtractor:
    def test_extractor_raises_on_zero_active_variables(self):
        problem = create_tiny_problem_data()
        variables = SchedulingVariables()

        cand = CandidateAssignment(candidate_id=1, exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1")
        variables.candidates[1] = cand
        variables.exam_candidates[1] = [cand]
        variables.assignment_vars[1] = "mock_var_1"

        # Fake solver that returns 0 for all variables
        class MockSolverAllZero:
            def Value(self, var):
                return 0

        extractor = SolutionExtractor()
        with pytest.raises(SolutionExtractionError, match="No assignment variable was active"):
            extractor.extract(MockSolverAllZero(), variables, problem)

    def test_extractor_raises_on_multiple_active_variables(self):
        problem = create_tiny_problem_data()
        variables = SchedulingVariables()

        cand1 = CandidateAssignment(candidate_id=1, exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1")
        cand2 = CandidateAssignment(candidate_id=2, exam_id=1, time_slot_id=2, room_id=1, proctor_id="P1")
        variables.candidates[1] = cand1
        variables.candidates[2] = cand2
        variables.exam_candidates[1] = [cand1, cand2]
        variables.assignment_vars[1] = "mock_var_1"
        variables.assignment_vars[2] = "mock_var_2"

        # Fake solver that returns 1 for both variables
        class MockSolverAllOne:
            def Value(self, var):
                return 1

        extractor = SolutionExtractor()
        with pytest.raises(SolutionExtractionError, match="Multiple assignment variables"):
            extractor.extract(MockSolverAllOne(), variables, problem)


# ==============================================================================
# 5. STRUCTURAL SOLUTION VALIDATOR TESTS
# ==============================================================================

class TestStructuralSolutionValidator:
    def test_valid_assignments_pass_validation(self):
        problem = create_tiny_problem_data()
        assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=2, time_slot_id=2, room_id=2, proctor_id="P2"),
            ExamAssignment(exam_id=3, time_slot_id=3, room_id=1, proctor_id="P3"),
        ]

        is_valid, violations = validate_solution(problem, assignments)
        assert is_valid is True
        assert len(violations) == 0

    def test_missing_exam_detected(self):
        problem = create_tiny_problem_data()
        # Only assign exams 1 and 2, missing exam 3
        assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=2, time_slot_id=2, room_id=2, proctor_id="P2"),
        ]

        is_valid, violations = validate_solution(problem, assignments)
        assert is_valid is False
        assert any("Exam ID 3 was not assigned" in v for v in violations)

    def test_duplicate_exam_detected(self):
        problem = create_tiny_problem_data()
        assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=1, time_slot_id=2, room_id=2, proctor_id="P2"),
            ExamAssignment(exam_id=2, time_slot_id=2, room_id=2, proctor_id="P2"),
            ExamAssignment(exam_id=3, time_slot_id=3, room_id=1, proctor_id="P3"),
        ]

        is_valid, violations = validate_solution(problem, assignments)
        assert is_valid is False
        assert any("Duplicate assignment detected for exam ID 1" in v for v in violations)

    def test_unknown_entity_references_detected(self):
        problem = create_tiny_problem_data()
        assignments = [
            ExamAssignment(exam_id=999, time_slot_id=1, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=2, time_slot_id=888, room_id=1, proctor_id="P1"),
            ExamAssignment(exam_id=3, time_slot_id=1, room_id=777, proctor_id="UNKNOWN_P"),
        ]

        is_valid, violations = validate_solution(problem, assignments)
        assert is_valid is False
        assert any("unknown exam ID 999" in v for v in violations)
        assert any("unknown time_slot_id 888" in v for v in violations)
        assert any("unknown room_id 777" in v for v in violations)
        assert any("unknown proctor_id 'UNKNOWN_P'" in v for v in violations)

    def test_capacity_and_duration_breach_detected(self):
        problem = create_tiny_problem_data()
        # Room 1 has capacity 50; Exam 2 has 40 students -> change room capacity to 20
        problem.rooms[1] = RoomDTO(id=1, room_code="R1", capacity=20)
        # Slot 1 duration 120m; Exam 2 duration 120m -> change slot duration to 60m
        problem.time_slots[1] = TimeSlotDTO(
            id=1, exam_date=date(2026, 6, 1), start_time=time(9, 0), duration_minutes=60
        )

        assignments = [
            ExamAssignment(exam_id=1, time_slot_id=1, room_id=2, proctor_id="P1"), # Exam 1 duration 90 > slot 60
            ExamAssignment(exam_id=2, time_slot_id=2, room_id=1, proctor_id="P2"), # Exam 2 students 40 > room 20
            ExamAssignment(exam_id=3, time_slot_id=3, room_id=2, proctor_id="P3"),
        ]

        is_valid, violations = validate_solution(problem, assignments)
        assert is_valid is False
        assert any("HC5 Duration Breach" in v for v in violations)
        assert any("HC4 Capacity Breach" in v for v in violations)


# ==============================================================================
# 6. BASIC SOLVER TESTS — FEASIBLE TINY PROBLEM
# ==============================================================================

class TestTinyFeasibleProblem:
    def test_solve_tiny_feasible_case(self):
        problem = create_tiny_problem_data()
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=10.0, num_workers=1))

        result: SchedulingResult = solver.solve(problem)

        # 1. Status must be FEASIBLE or OPTIMAL
        assert result.status in (SolverStatus.FEASIBLE, SolverStatus.OPTIMAL)
        assert result.is_solved is True

        # 2. Exactly 3 assignments extracted (one per exam)
        assert len(result.assignments) == 3
        assigned_exams = {a.exam_id for a in result.assignments}
        assert assigned_exams == {1, 2, 3}

        # 3. Structural validation passes with 0 violations
        assert len(result.hard_constraint_violations) == 0

        # 4. Performance metrics captured
        assert result.execution_time_seconds > 0.0
        assert result.solver_statistics.candidate_assignment_count > 0
        assert result.solver_statistics.total_exams == 3
        assert result.objective_value is None  # Soft optimization not in Week 6

        # 5. Each assignment references valid domain entities
        for a in result.assignments:
            assert a.exam_id in problem.exams
            assert a.time_slot_id in problem.time_slots
            assert a.room_id in problem.rooms
            assert a.proctor_id in problem.proctors

            exam = problem.exams[a.exam_id]
            slot = problem.time_slots[a.time_slot_id]
            room = problem.rooms[a.room_id]

            assert slot.duration_minutes >= exam.duration_minutes
            assert room.capacity >= exam.student_count
            assert problem.is_proctor_available(a.proctor_id, a.time_slot_id)


# ==============================================================================
# 7. INFEASIBLE PROBLEM TESTS
# ==============================================================================

class TestInfeasibleProblems:
    def test_infeasible_when_exam_duration_exceeds_all_slots(self):
        # Exam 1 has duration 240 minutes, but all slots are 120 minutes
        problem = create_tiny_problem_data(exam_duration_1=240, slot_duration_all=120)
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0))

        result = solver.solve(problem)
        assert result.status == SolverStatus.INFEASIBLE
        assert result.is_solved is False
        assert len(result.assignments) == 0
        assert any("exceeds all available time slot durations" in w for w in result.warnings)

    def test_infeasible_when_exam_students_exceed_all_room_capacities(self):
        # Exam 2 has 500 students, but max room capacity is 100
        problem = create_tiny_problem_data(exam_students_2=500, room_capacity_1=50, room_capacity_2=100)
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0))

        result = solver.solve(problem)
        assert result.status == SolverStatus.INFEASIBLE
        assert result.is_solved is False
        assert len(result.assignments) == 0
        assert any("exceeds all available room capacities" in w for w in result.warnings)

    def test_infeasible_when_proctors_completely_unavailable(self):
        # All proctors have zero availability
        problem = create_tiny_problem_data(
            p1_available_all=False,
            p2_available_all=False,
            p3_available_all=False,
        )
        solver = SchedulingSolver(SolverConfig(time_limit_seconds=5.0))

        result = solver.solve(problem)
        assert result.status == SolverStatus.INFEASIBLE
        assert result.is_solved is False
        assert len(result.assignments) == 0


# ==============================================================================
# 8. SOLVER EDGE CASES & REPRODUCIBILITY
# ==============================================================================

class TestSolverEdgeCases:
    def test_empty_exam_problem_returns_optimal(self):
        problem = SchedulingProblemData()
        solver = SchedulingSolver()

        result = solver.solve(problem)
        assert result.status == SolverStatus.OPTIMAL
        assert len(result.assignments) == 0
        assert result.message == "No exams to schedule."

    def test_deterministic_seed_reproducibility(self):
        problem = create_tiny_problem_data()
        solver1 = SchedulingSolver(SolverConfig(random_seed=42, time_limit_seconds=5.0))
        solver2 = SchedulingSolver(SolverConfig(random_seed=42, time_limit_seconds=5.0))

        res1 = solver1.solve(problem)
        res2 = solver2.solve(problem)

        assert res1.status == res2.status
        assert len(res1.assignments) == len(res2.assignments)
        assert [(a.exam_id, a.time_slot_id, a.room_id, a.proctor_id) for a in res1.assignments] == \
               [(a.exam_id, a.time_slot_id, a.room_id, a.proctor_id) for a in res2.assignments]


# ==============================================================================
# 9. BACKWARDS COMPATIBILITY TESTS
# ==============================================================================

class TestBackwardsCompatibility:
    def test_schedule_solver_skeleton(self):
        skeleton = ScheduleSolverSkeleton(time_limit_seconds=5.0, num_workers=2, random_seed=99)
        assert skeleton.is_ortools_installed is True

        model = skeleton.build_model_skeleton()
        assert model is not None

        result = skeleton.solve_placeholder()
        assert isinstance(result, ScheduleResult)
        assert result.status == SolverStatus.NOT_SOLVED
        assert result.execution_time_seconds >= 0.0

    def test_schedule_result_properties(self):
        res = SchedulingResult(
            status=SolverStatus.FEASIBLE,
            execution_time_seconds=1.23,
            assignments=[
                ExamAssignment(exam_id=1, time_slot_id=2, room_id=3, proctor_id="P1")
            ],
            hard_constraint_violations=["Warning 1"],
        )
        assert res.is_solved is True
        assert res.wall_time_seconds == 1.23
        assert res.violations == ["Warning 1"]
        assert res.exam_assignments == {1: {"period_id": 2, "room_id": 3, "proctor_id": "P1"}}
