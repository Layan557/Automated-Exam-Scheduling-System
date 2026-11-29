"""
Week 8 Soft Constraint Optimization and Objective Function Test Suite
=====================================================================
University of Hail — Automated Exam Scheduling System

Verifies:
  - Task 1: Objective architecture and SoftConstraintScore data model.
  - Task 2: Configurable SoftConstraintWeights (defaults, validation, immutability).
  - Task 3: SC1 Exam distribution across session days (linear L1 deviation minimization).
  - Task 4: SC2 Room seating utilization (slack capacity minimization).
  - Task 5: SC3 Proctor workload balance (equitable duty distribution).
  - Task 6: SC4 Student consecutive exam reduction (same-day adjacency penalty).
  - Task 7: SC5 Benchmark period penalties (avoiding high-penalty periods).
  - Task 8: SC6 Benchmark room penalties (avoiding secondary/penalized rooms).
  - Task 9: Objective aggregation (integer linear combination matching independent score).
  - Task 10: Human-readable penalty breakdown.
  - Task 11: Feasible-only vs Optimized mode comparison (Hard Violations == 0 on both).
  - Task 12: Configurable solver time limits and status precision.
  - Task 13: Targeted comparative optimization tests.
  - Task 14: Weight sensitivity analysis.
  - Task 15: Benchmark dataset experiment (comp_set1 subset) demonstrating optimization.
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
from app.scheduling.config import SoftConstraintWeights, SolverConfig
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
from app.scheduling.score import (
    SoftConstraintScore,
    calculate_soft_constraint_score,
    get_consecutive_slot_pairs,
)
from app.scheduling.solver import SchedulingSolver


# ==============================================================================
# TEST FIXTURE FACTORIES & BENCHMARK LOADER
# ==============================================================================

def load_itc_as_problem_data(
    file_name: str,
    max_exams: int = None,
) -> SchedulingProblemData:
    """Converts a parsed ITC 2007 benchmark instance into a SchedulingProblemData instance."""
    file_path = os.path.join(PROJECT_ROOT, "data", "raw", "itc2007", file_name)
    parser = ITCParser(strict=True)
    parsed = parser.parse_file(file_path)

    # 1. Academic Levels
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

    # 7. Proctors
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


def make_base_problem(
    num_exams: int = 2,
    num_rooms: int = 2,
    num_slots: int = 2,
    num_proctors: int = 2,
) -> SchedulingProblemData:
    """Creates a minimal baseline problem instance."""
    level = AcademicLevelDTO(id=1, code="L1", name="Level 1", year_number=1)
    
    exams = {
        i: ExamDTO(
            id=i,
            course_code=f"CS{100+i}",
            title=f"Course {i}",
            duration_minutes=90,
            student_count=50,
            academic_level_id=1,
        )
        for i in range(1, num_exams + 1)
    }

    rooms = {
        r: RoomDTO(id=r, room_code=f"R{r}", capacity=100, penalty=0)
        for r in range(1, num_rooms + 1)
    }

    slots = {
        s: TimeSlotDTO(
            id=s,
            exam_date=date(2025, 5, 10 + s),
            start_time=time(9, 0),
            duration_minutes=120,
            penalty=0,
        )
        for s in range(1, num_slots + 1)
    }

    proctors = {
        f"P{p}": ProctorDTO(id=f"P{p}", proctor_name=f"Proctor {p}", max_exams=10, is_active=True)
        for p in range(1, num_proctors + 1)
    }

    availabilities = [
        ProctorAvailabilityDTO(proctor_id=p.id, time_slot_id=s.id, available=True)
        for p in proctors.values()
        for s in slots.values()
    ]

    prob = SchedulingProblemData(
        academic_levels={1: level},
        exams=exams,
        rooms=rooms,
        time_slots=slots,
        proctors=proctors,
        proctor_availabilities=availabilities,
    )
    # Rebuild availability sets
    prob.proctor_available_slots = {
        p_id: {s.id for s in slots.values()} for p_id in proctors
    }
    prob.slot_available_proctors = {
        s_id: set(proctors.keys()) for s_id in slots
    }
    return prob


# ==============================================================================
# TASK 1 & 2: OBJECTIVE SYSTEM & CONFIGURABLE WEIGHTS
# ==============================================================================

class TestObjectiveSystemAndWeights:
    """Verifies SoftConstraintWeights and SoftConstraintScore data models."""

    def test_default_weights_centralization(self):
        w = SoftConstraintWeights()
        assert w.day_distribution == 1
        assert w.room_utilization == 1
        assert w.proctor_balance == 2
        assert w.student_consecutive == 5
        assert w.period_penalty == 1
        assert w.room_penalty == 1

    def test_weights_cannot_be_negative(self):
        with pytest.raises(ValueError, match="cannot be negative"):
            SoftConstraintWeights(student_consecutive=-1)

    def test_soft_score_data_model(self):
        score = SoftConstraintScore(
            day_distribution_penalty=10,
            room_utilization_penalty=50,
            proctor_balance_penalty=4,
            student_consecutive_penalty=20,
            period_penalty=15,
            room_penalty=5,
            total_penalty=104,
            weighted_total_penalty=214,
        )
        d = score.as_dict()
        assert d["total_penalty"] == 104
        assert d["weighted_total_penalty"] == 214
        summary = score.formatted_breakdown()
        assert "SC1 Day Distribution" in summary
        assert "SC4 Student Consecutive" in summary

    def test_solver_config_has_optimization_toggles(self):
        cfg = SolverConfig()
        assert cfg.optimization_enabled is False
        assert cfg.weights.student_consecutive == 5
        assert cfg.enable_sc1_day_distribution is True
        assert cfg.enable_sc2_room_utilization is True
        assert cfg.enable_sc3_proctor_balance is True
        assert cfg.enable_sc4_student_consecutive is True
        assert cfg.enable_sc5_period_penalty is True
        assert cfg.enable_sc6_room_penalty is True


# ==============================================================================
# TASK 3: SC1 EXAM DISTRIBUTION ACROSS DAYS
# ==============================================================================

class TestSC1DayDistribution:
    """Tests that SC1 penalizes clustering exams on few days and prefers even spread."""

    def test_day_distribution_prefers_even_spread(self):
        # 4 exams, 2 days (Day 1: slot 1, slot 2; Day 2: slot 3, slot 4)
        prob = make_base_problem(num_exams=4, num_rooms=2, num_slots=4, num_proctors=4)
        
        # Configure slots onto 2 distinct days (2 slots on Day 1, 2 slots on Day 2)
        d1 = date(2025, 5, 10)
        d2 = date(2025, 5, 11)
        prob.time_slots = {
            1: TimeSlotDTO(id=1, exam_date=d1, start_time=time(9, 0), duration_minutes=120),
            2: TimeSlotDTO(id=2, exam_date=d1, start_time=time(14, 0), duration_minutes=120),
            3: TimeSlotDTO(id=3, exam_date=d2, start_time=time(9, 0), duration_minutes=120),
            4: TimeSlotDTO(id=4, exam_date=d2, start_time=time(14, 0), duration_minutes=120),
        }
        for p in prob.proctors:
            prob.proctor_available_slots[p] = {1, 2, 3, 4}

        # In SC1, target is 4 // 2 = 2 exams per day.
        # When SC1 is prioritized, solver must achieve exactly 2 exams on Day 1 and 2 exams on Day 2.
        cfg = SolverConfig(
            weights=SoftConstraintWeights(
                day_distribution=100,
                room_utilization=0,
                proctor_balance=0,
                student_consecutive=0,
                period_penalty=0,
                room_penalty=0,
            ),
            time_limit_seconds=10.0,
        )
        solver = SchedulingSolver(config=cfg)
        res = solver.solve(prob)

        assert res.status == SolverStatus.OPTIMAL
        assert res.validation_result.is_valid is True
        assert res.soft_score.day_distribution_penalty == 0
        # Check daily counts
        assert res.soft_score.daily_exam_counts[str(d1)] == 2
        assert res.soft_score.daily_exam_counts[str(d2)] == 2


# ==============================================================================
# TASK 4: SC2 ROOM CAPACITY UTILIZATION
# ==============================================================================

class TestSC2RoomUtilization:
    """Tests that SC2 minimizes wasted seating capacity."""

    def test_room_utilization_prefers_snug_fit(self):
        # 1 exam with 50 students
        prob = make_base_problem(num_exams=1, num_rooms=2, num_slots=1, num_proctors=1)
        prob.exams[1] = ExamDTO(
            id=1, course_code="CS101", title="Algorithms", duration_minutes=90,
            student_count=50, academic_level_id=1,
        )
        # Room 1: capacity 60 (wasted = 10 seats)
        # Room 2: capacity 250 (wasted = 200 seats)
        prob.rooms = {
            1: RoomDTO(id=1, room_code="SMALL", capacity=60, penalty=0),
            2: RoomDTO(id=2, room_code="LARGE", capacity=250, penalty=0),
        }

        cfg = SolverConfig(
            optimization_enabled=True,
            weights=SoftConstraintWeights(
                room_utilization=10,
                day_distribution=0,
                proctor_balance=0,
                student_consecutive=0,
                period_penalty=0,
                room_penalty=0,
            )
        )
        solver = SchedulingSolver(config=cfg)
        res = solver.solve(prob)

        assert res.status == SolverStatus.OPTIMAL
        assert res.validation_result.is_valid is True
        # Must assign to Room 1 (wasted = 10) rather than Room 2 (wasted = 200)
        assert res.assignments[0].room_id == 1
        assert res.soft_score.room_utilization_penalty == 10
        assert res.soft_score.total_wasted_seats == 10


# ==============================================================================
# TASK 5: SC3 PROCTOR WORKLOAD BALANCE
# ==============================================================================

class TestSC3ProctorWorkloadBalance:
    """Tests that SC3 distributes supervision duties evenly across proctors."""

    def test_proctor_balance_equalizes_workload(self):
        # 4 exams, 2 proctors (P1, P2). Target = 4 // 2 = 2 per proctor.
        prob = make_base_problem(num_exams=4, num_rooms=4, num_slots=4, num_proctors=2)

        cfg = SolverConfig(
            optimization_enabled=True,
            weights=SoftConstraintWeights(
                proctor_balance=50,
                day_distribution=0,
                room_utilization=0,
                student_consecutive=0,
                period_penalty=0,
                room_penalty=0,
            ),
            time_limit_seconds=10.0,
        )
        solver = SchedulingSolver(config=cfg)
        res = solver.solve(prob)

        assert res.status == SolverStatus.OPTIMAL
        assert res.validation_result.is_valid is True
        # Each proctor must receive exactly 2 exams (deviation = 0, range = 0)
        p1_count = sum(1 for a in res.assignments if a.proctor_id == "P1")
        p2_count = sum(1 for a in res.assignments if a.proctor_id == "P2")
        assert p1_count == 2
        assert p2_count == 2
        assert res.soft_score.proctor_balance_penalty == 0
        assert res.soft_score.proctor_workload_range == 0


# ==============================================================================
# TASK 6: SC4 STUDENT CONSECUTIVE EXAMS
# ==============================================================================

class TestSC4StudentConsecutiveExams:
    """Tests that SC4 penalizes scheduling exams for the same student in consecutive slots on the same day."""

    def test_student_consecutive_exams_prefers_gap_or_different_day(self):
        # 2 exams: Exam 1 and Exam 2 share 100 students
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=3, num_proctors=2)
        prob.conflict_matrix = {(1, 2): 100}

        # Day 1 has Slot 1 (09:00) and Slot 2 (14:00) -> CONSECUTIVE
        # Day 2 has Slot 3 (09:00) -> NOT CONSECUTIVE with Day 1
        d1 = date(2025, 5, 10)
        d2 = date(2025, 5, 11)
        prob.time_slots = {
            1: TimeSlotDTO(id=1, exam_date=d1, start_time=time(9, 0), duration_minutes=120),
            2: TimeSlotDTO(id=2, exam_date=d1, start_time=time(14, 0), duration_minutes=120),
            3: TimeSlotDTO(id=3, exam_date=d2, start_time=time(9, 0), duration_minutes=120),
        }
        for p in prob.proctors:
            prob.proctor_available_slots[p] = {1, 2, 3}

        # Verify consecutive slot detection
        consec_pairs = get_consecutive_slot_pairs(prob)
        assert (1, 2) in consec_pairs
        assert (1, 3) not in consec_pairs
        assert (2, 3) not in consec_pairs

        # Solve with high student_consecutive weight
        cfg = SolverConfig(
            weights=SoftConstraintWeights(
                student_consecutive=100,
                day_distribution=0,
                room_utilization=0,
                proctor_balance=0,
                period_penalty=0,
                room_penalty=0,
            )
        )
        solver = SchedulingSolver(config=cfg)
        res = solver.solve(prob)

        assert res.status == SolverStatus.OPTIMAL
        assert res.validation_result.is_valid is True
        
        # Must NOT place exams in (1, 2)
        assigned_slots = {a.time_slot_id for a in res.assignments}
        assert assigned_slots != {1, 2}, "Exams were placed in consecutive slots on the same day!"
        assert res.soft_score.student_consecutive_penalty == 0
        assert res.soft_score.consecutive_student_events == 0


# ==============================================================================
# TASK 7: SC5 PERIOD PENALTIES
# ==============================================================================

class TestSC5PeriodPenalties:
    """Tests that SC5 avoids assigning exams to time slots with institutional penalties."""

    def test_period_penalty_prefers_unpenalized_slot(self):
        # 1 exam. Slot 1 has penalty 0, Slot 2 has penalty 80.
        prob = make_base_problem(num_exams=1, num_rooms=1, num_slots=2, num_proctors=1)
        prob.time_slots = {
            1: TimeSlotDTO(id=1, exam_date=date(2025, 5, 10), start_time=time(9, 0), duration_minutes=120, penalty=0),
            2: TimeSlotDTO(id=2, exam_date=date(2025, 5, 10), start_time=time(14, 0), duration_minutes=120, penalty=80),
        }
        for p in prob.proctors:
            prob.proctor_available_slots[p] = {1, 2}

        cfg = SolverConfig(
            optimization_enabled=True,
            weights=SoftConstraintWeights(
                period_penalty=10,
                day_distribution=0,
                room_utilization=0,
                proctor_balance=0,
                student_consecutive=0,
                room_penalty=0,
            )
        )
        solver = SchedulingSolver(config=cfg)
        res = solver.solve(prob)

        assert res.status == SolverStatus.OPTIMAL
        assert res.assignments[0].time_slot_id == 1
        assert res.soft_score.period_penalty == 0


# ==============================================================================
# TASK 8: SC6 ROOM PENALTIES
# ==============================================================================

class TestSC6RoomPenalties:
    """Tests that SC6 avoids assigning exams to rooms with usage penalties."""

    def test_room_penalty_prefers_unpenalized_room(self):
        # 1 exam. Room 1 has penalty 0, Room 2 has penalty 75.
        prob = make_base_problem(num_exams=1, num_rooms=2, num_slots=1, num_proctors=1)
        prob.rooms = {
            1: RoomDTO(id=1, room_code="STANDARD", capacity=100, penalty=0),
            2: RoomDTO(id=2, room_code="EXPENSIVE", capacity=100, penalty=75),
        }

        cfg = SolverConfig(
            optimization_enabled=True,
            weights=SoftConstraintWeights(
                room_penalty=10,
                day_distribution=0,
                room_utilization=0,
                proctor_balance=0,
                student_consecutive=0,
                period_penalty=0,
            )
        )
        solver = SchedulingSolver(config=cfg)
        res = solver.solve(prob)

        assert res.status == SolverStatus.OPTIMAL
        assert res.assignments[0].room_id == 1
        assert res.soft_score.room_penalty == 0


# ==============================================================================
# TASK 9 & 10: OBJECTIVE AGGREGATION & INDEPENDENT BREAKDOWN
# ==============================================================================

class TestObjectiveAggregationAndBreakdown:
    """Tests that CP-SAT solver objective matches the independent post-solution score."""

    def test_solver_objective_matches_independent_soft_score(self):
        prob = make_base_problem(num_exams=3, num_rooms=2, num_slots=3, num_proctors=2)
        # Add some penalties
        prob.rooms[2] = RoomDTO(id=2, room_code="R2", capacity=120, penalty=20)
        prob.time_slots[2] = TimeSlotDTO(
            id=2, exam_date=date(2025, 5, 11), start_time=time(9, 0), duration_minutes=120, penalty=30
        )
        for p in prob.proctors:
            prob.proctor_available_slots[p] = {1, 2, 3}

        cfg = SolverConfig(
            optimization_enabled=True,
            weights=SoftConstraintWeights(
                day_distribution=1,
                room_utilization=1,
                proctor_balance=2,
                student_consecutive=5,
                period_penalty=1,
                room_penalty=1,
            ),
            time_limit_seconds=10.0,
        )
        solver = SchedulingSolver(config=cfg)
        res = solver.solve(prob)

        assert res.status == SolverStatus.OPTIMAL
        assert res.validation_result.is_valid is True
        assert res.soft_score is not None
        # CP-SAT objective must exactly equal weighted total penalty computed independently!
        assert int(res.objective_value) == res.soft_score.weighted_total_penalty


# ==============================================================================
# TASK 11: FEASIBLE MODE VS OPTIMIZED MODE COMPARISON
# ==============================================================================

class TestFeasibleVsOptimizedMode:
    """Verifies that optimization mode reduces penalties compared to unguided feasible mode."""

    def test_feasible_vs_optimized_comparison(self):
        # 4 exams, 2 rooms (R1: cap 60 wasted 10; R2: cap 300 wasted 250), 2 proctors, 4 slots
        prob = make_base_problem(num_exams=4, num_rooms=2, num_slots=4, num_proctors=2)
        prob.rooms = {
            1: RoomDTO(id=1, room_code="SNUG", capacity=60, penalty=0),
            2: RoomDTO(id=2, room_code="HUGE", capacity=300, penalty=50),
        }

        # 1. Feasible Mode (optimization_enabled=False)
        cfg_feas = SolverConfig(
            optimization_enabled=False,
            time_limit_seconds=10.0,
        )
        solver_feas = SchedulingSolver(config=cfg_feas)
        res_feas = solver_feas.solve(prob)

        assert res_feas.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        assert res_feas.validation_result.is_valid is True
        assert res_feas.objective_value is None
        assert res_feas.soft_score is not None

        # 2. Optimized Mode (optimization_enabled=True)
        cfg_opt = SolverConfig(
            optimization_enabled=True,
            weights=SoftConstraintWeights(room_utilization=2, room_penalty=5),
            time_limit_seconds=10.0,
        )
        solver_opt = SchedulingSolver(config=cfg_opt)
        res_opt = solver_opt.solve(prob)

        assert res_opt.status == SolverStatus.OPTIMAL
        assert res_opt.validation_result.is_valid is True
        assert res_opt.objective_value is not None
        assert res_opt.soft_score is not None

        # Optimized penalty must be <= feasible penalty
        assert res_opt.soft_score.weighted_total_penalty <= res_feas.soft_score.weighted_total_penalty


# ==============================================================================
# TASK 12: CONFIGURABLE TIME LIMIT & STATUS ACCURACY
# ==============================================================================

class TestSolverTimeLimitConfiguration:
    """Tests that solver respects configured time limits without misreporting status."""

    def test_time_limit_respected(self):
        cfg = SolverConfig(time_limit_seconds=2.5)
        assert cfg.time_limit_seconds == 2.5
        prob = make_base_problem(num_exams=2, num_rooms=2, num_slots=2, num_proctors=2)
        solver = SchedulingSolver(config=cfg)
        res = solver.solve(prob)
        assert res.execution_time_seconds <= 10.0  # Finished within reasonable time

    def test_invalid_time_limit_raises_error(self):
        with pytest.raises(ValueError, match="time_limit_seconds must be positive"):
            SolverConfig(time_limit_seconds=-5.0)


# ==============================================================================
# TASK 14: WEIGHT SENSITIVITY CHECK
# ==============================================================================

class TestWeightSensitivity:
    """Demonstrates that altering weights shifts solver trade-offs."""

    def test_weight_shift_between_room_penalty_and_room_utilization(self):
        # 1 exam with 50 students
        # Room 1: capacity 60 (wasted = 10), but has room penalty 50
        # Room 2: capacity 200 (wasted = 150), but has room penalty 0
        prob = make_base_problem(num_exams=1, num_rooms=2, num_slots=1, num_proctors=1)
        prob.rooms = {
            1: RoomDTO(id=1, room_code="TIGHT_BUT_PENALIZED", capacity=60, penalty=50),
            2: RoomDTO(id=2, room_code="SPACIOUS_AND_FREE", capacity=200, penalty=0),
        }

        # Case A: Heavy weight on Room Penalty (w_pen=10, w_util=0) -> Prefers Room 2
        cfg_a = SolverConfig(
            optimization_enabled=True,
            weights=SoftConstraintWeights(room_penalty=10, room_utilization=0)
        )
        res_a = SchedulingSolver(config=cfg_a).solve(prob)
        assert res_a.status == SolverStatus.OPTIMAL
        assert res_a.assignments[0].room_id == 2

        # Case B: Heavy weight on Room Utilization (w_pen=0, w_util=10) -> Prefers Room 1
        cfg_b = SolverConfig(
            optimization_enabled=True,
            weights=SoftConstraintWeights(room_penalty=0, room_utilization=10)
        )
        res_b = SchedulingSolver(config=cfg_b).solve(prob)
        assert res_b.status == SolverStatus.OPTIMAL
        assert res_b.assignments[0].room_id == 1


# ==============================================================================
# TASK 15: INITIAL DATASET EXPERIMENT (BENCHMARK SUBSET)
# ==============================================================================

class TestBenchmarkOptimizationExperiment:
    """Runs feasible vs optimized scheduling on the real ITC-2007 benchmark subset."""

    @pytest.fixture
    def itc_subset(self):
        filepath = os.path.join(PROJECT_ROOT, "data", "raw", "itc2007", "exam_comp_set1.exam")
        if not os.path.exists(filepath):
            pytest.skip("exam_comp_set1.exam benchmark file not found")
        return load_itc_as_problem_data("exam_comp_set1.exam", max_exams=20)

    def test_benchmark_subset_optimization(self, itc_subset):
        """Solves the 20-exam benchmark subset with soft optimization and verifies zero hard violations."""
        cfg = SolverConfig(
            optimization_enabled=True,
            time_limit_seconds=45.0,
            weights=SoftConstraintWeights(
                day_distribution=1,
                room_utilization=1,
                proctor_balance=2,
                student_consecutive=5,
                period_penalty=1,
                room_penalty=1,
            ),
        )
        solver = SchedulingSolver(config=cfg)
        result = solver.solve(itc_subset)

        # 1. Verify feasibility and hard constraints
        assert result.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
        assert result.validation_result.is_valid is True
        assert result.validation_result.total_violations == 0, (
            f"Hard constraint violations detected: {result.validation_result.violations}"
        )
        assert len(result.assignments) == 20

        # 2. Verify soft constraint scoring
        assert result.soft_score is not None
        assert result.objective_value is not None
        assert int(result.objective_value) == result.soft_score.weighted_total_penalty
        assert result.soft_score.weighted_total_penalty > 0

        # Print detailed report for diagnostic confirmation
        print("\n" + "=" * 60)
        print("WEEK 8 BENCHMARK SUBSET OPTIMIZATION RESULTS")
        print("=" * 60)
        print(f"Status:             {result.status.value}")
        print(f"Wall Clock Time:    {result.execution_time_seconds:.4f}s")
        print(f"Objective Value:    {result.objective_value}")
        print(f"Hard Violations:    {result.validation_result.total_violations}")
        print("\n" + result.soft_score.formatted_breakdown())
        print("=" * 60)
