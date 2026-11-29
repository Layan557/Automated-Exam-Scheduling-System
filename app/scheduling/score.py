"""
Soft Constraint Scoring and Penalty Breakdown
==============================================
University of Hail — Automated Exam Scheduling System
Week 8 Implementation

Defines the SoftConstraintScore model and an independent post-solution
calculator that evaluates schedule quality across all 6 soft constraints:
  - SC1: Exam distribution across days (minimizing variance from average daily count)
  - SC2: Room seating utilization (minimizing wasted seating slack)
  - SC3: Proctor workload balance (minimizing deviation from average duty)
  - SC4: Student consecutive exams (penalizing consecutive exams on the same day)
  - SC5: Institutional period penalties (preserving benchmark/configured values)
  - SC6: Institutional room penalties (preserving benchmark/configured values)

Lower total penalty represents a superior schedule (minimization convention).
"""

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from app.scheduling.config import SoftConstraintWeights
from app.scheduling.problem_instance import SchedulingProblemData
from app.scheduling.result import ExamAssignment


@dataclass
class SoftConstraintScore:
    """
    Detailed penalty score breakdown for a generated examination schedule.
    
    Convention: Minimization. Lower values represent higher quality schedules.
    """
    # Raw individual penalty scores (unweighted)
    day_distribution_penalty: int = 0
    room_utilization_penalty: int = 0
    proctor_balance_penalty: int = 0
    student_consecutive_penalty: int = 0
    period_penalty: int = 0
    room_penalty: int = 0

    # Summary aggregations
    total_penalty: int = 0
    weighted_total_penalty: int = 0

    # Detailed operational metrics
    max_proctor_workload: int = 0
    min_proctor_workload: int = 0
    proctor_workload_range: int = 0
    total_wasted_seats: int = 0
    consecutive_student_events: int = 0
    daily_exam_counts: Dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, int]:
        """Returns standard dictionary representation of the penalty breakdown."""
        return {
            "day_distribution_penalty": self.day_distribution_penalty,
            "room_utilization_penalty": self.room_utilization_penalty,
            "proctor_balance_penalty": self.proctor_balance_penalty,
            "student_consecutive_penalty": self.student_consecutive_penalty,
            "period_penalty": self.period_penalty,
            "room_penalty": self.room_penalty,
            "total_penalty": self.total_penalty,
            "weighted_total_penalty": self.weighted_total_penalty,
        }

    def formatted_breakdown(self) -> str:
        """Produces a clean, human-readable summary of the penalty breakdown."""
        lines = [
            f"Total Penalty (Weighted): {self.weighted_total_penalty}",
            f"Total Penalty (Raw Sum):  {self.total_penalty}",
            "",
            "Penalty Breakdown:",
            f"  - SC1 Day Distribution:      {self.day_distribution_penalty}",
            f"  - SC2 Room Utilization:      {self.room_utilization_penalty} (wasted seats: {self.total_wasted_seats})",
            f"  - SC3 Proctor Workload:      {self.proctor_balance_penalty} (range: {self.min_proctor_workload}..{self.max_proctor_workload})",
            f"  - SC4 Student Consecutive:   {self.student_consecutive_penalty} (events: {self.consecutive_student_events})",
            f"  - SC5 Period Penalties:      {self.period_penalty}",
            f"  - SC6 Room Penalties:        {self.room_penalty}",
        ]
        return "\n".join(lines)


def get_consecutive_slot_pairs(problem_data: SchedulingProblemData) -> Set[Tuple[int, int]]:
    """
    Identifies pairs of time slot IDs (t1, t2) that occur immediately consecutively
    on the exact same calendar date.
    
    Returns a set of canonical pairs (min(t1, t2), max(t1, t2)).
    """
    # Group slots by calendar date
    slots_by_date = defaultdict(list)
    for slot in problem_data.time_slots.values():
        slots_by_date[slot.exam_date].append(slot)

    consecutive_pairs: Set[Tuple[int, int]] = set()
    for d, date_slots in slots_by_date.items():
        # Sort slots on this date strictly by start_time
        sorted_slots = sorted(date_slots, key=lambda s: (s.start_time, s.id))
        for i in range(len(sorted_slots) - 1):
            s1 = sorted_slots[i]
            s2 = sorted_slots[i + 1]
            consecutive_pairs.add((min(s1.id, s2.id), max(s1.id, s2.id)))

    return consecutive_pairs


def calculate_soft_constraint_score(
    problem_data: SchedulingProblemData,
    assignments: List[ExamAssignment],
    weights: Optional[SoftConstraintWeights] = None,
) -> SoftConstraintScore:
    """
    Independently evaluates a timetable solution and computes the complete
    penalty score breakdown across SC1–SC6 without relying on CP-SAT variables.
    
    Args:
        problem_data: Scheduling problem instance DTO.
        assignments: List of extracted ExamAssignment records.
        weights: Configured SoftConstraintWeights (defaults to standard weights).
        
    Returns:
        SoftConstraintScore with individual penalties and aggregated totals.
    """
    w = weights or SoftConstraintWeights()

    if not assignments or not problem_data.exams:
        return SoftConstraintScore()

    # Pre-index assignments by exam_id
    assignment_by_exam: Dict[int, ExamAssignment] = {a.exam_id: a for a in assignments}

    # -------------------------------------------------------------------------
    # SC1: Day Distribution Penalty
    # Target = total_exams // num_days. Penalty = sum(|daily_count - target|).
    # -------------------------------------------------------------------------
    daily_counts: Dict[str, int] = defaultdict(int)
    distinct_dates = sorted(list({s.exam_date for s in problem_data.time_slots.values()}))
    num_days = max(1, len(distinct_dates))
    target_daily_exams = len(problem_data.exams) // num_days

    for a in assignments:
        slot = problem_data.time_slots.get(a.time_slot_id)
        if slot:
            date_str = str(slot.exam_date)
            daily_counts[date_str] += 1

    day_distribution_penalty = 0
    for d in distinct_dates:
        d_str = str(d)
        cnt = daily_counts.get(d_str, 0)
        day_distribution_penalty += abs(cnt - target_daily_exams)

    # -------------------------------------------------------------------------
    # SC2: Room Utilization Penalty
    # Penalty = sum(room.capacity - exam.student_count) for all assignments.
    # -------------------------------------------------------------------------
    room_utilization_penalty = 0
    for a in assignments:
        room = problem_data.rooms.get(a.room_id)
        exam = problem_data.exams.get(a.exam_id)
        if room and exam:
            wasted = max(0, room.capacity - exam.student_count)
            room_utilization_penalty += wasted

    total_wasted_seats = room_utilization_penalty

    # -------------------------------------------------------------------------
    # SC3: Proctor Workload Balance Penalty
    # Target = total_exams // num_active_proctors.
    # Penalty = sum(|assigned_duties - target|) across active proctors.
    # -------------------------------------------------------------------------
    proctor_counts: Dict[str, int] = defaultdict(int)
    for a in assignments:
        proctor_counts[a.proctor_id] += 1

    active_proctors = [p for p in problem_data.proctors.values() if p.is_active]
    num_active_proctors = max(1, len(active_proctors))
    target_proctor_exams = len(problem_data.exams) // num_active_proctors

    proctor_balance_penalty = 0
    workloads = []
    for p in active_proctors:
        cnt = proctor_counts.get(p.id, 0)
        workloads.append(cnt)
        proctor_balance_penalty += abs(cnt - target_proctor_exams)

    max_workload = max(workloads) if workloads else 0
    min_workload = min(workloads) if workloads else 0
    workload_range = max_workload - min_workload

    # -------------------------------------------------------------------------
    # SC4: Student Consecutive Exams Penalty
    # For every pair of conflicting exams (e1, e2) scheduled in consecutive
    # time slots on the same calendar day, penalty = shared_student_count.
    # -------------------------------------------------------------------------
    consecutive_pairs = get_consecutive_slot_pairs(problem_data)
    consecutive_student_events = 0

    for (e1_id, e2_id), shared_count in problem_data.conflict_matrix.items():
        if shared_count <= 0:
            continue
        a1 = assignment_by_exam.get(e1_id)
        a2 = assignment_by_exam.get(e2_id)
        if a1 and a2:
            slot_pair = (min(a1.time_slot_id, a2.time_slot_id), max(a1.time_slot_id, a2.time_slot_id))
            if slot_pair in consecutive_pairs:
                consecutive_student_events += shared_count

    student_consecutive_penalty = consecutive_student_events

    # -------------------------------------------------------------------------
    # SC5: Benchmark Period Penalties
    # Sum of time_slot.penalty for assigned periods.
    # -------------------------------------------------------------------------
    period_penalty = 0
    for a in assignments:
        slot = problem_data.time_slots.get(a.time_slot_id)
        if slot and slot.penalty > 0:
            period_penalty += slot.penalty

    # -------------------------------------------------------------------------
    # SC6: Benchmark Room Penalties
    # Sum of room.penalty for assigned rooms.
    # -------------------------------------------------------------------------
    room_penalty = 0
    for a in assignments:
        room = problem_data.rooms.get(a.room_id)
        if room and room.penalty > 0:
            room_penalty += room.penalty

    # -------------------------------------------------------------------------
    # Total Penalty Aggregation
    # -------------------------------------------------------------------------
    raw_total = (
        day_distribution_penalty
        + room_utilization_penalty
        + proctor_balance_penalty
        + student_consecutive_penalty
        + period_penalty
        + room_penalty
    )

    weighted_total = (
        w.day_distribution * day_distribution_penalty
        + w.room_utilization * room_utilization_penalty
        + w.proctor_balance * proctor_balance_penalty
        + w.student_consecutive * student_consecutive_penalty
        + w.period_penalty * period_penalty
        + w.room_penalty * room_penalty
    )

    return SoftConstraintScore(
        day_distribution_penalty=day_distribution_penalty,
        room_utilization_penalty=room_utilization_penalty,
        proctor_balance_penalty=proctor_balance_penalty,
        student_consecutive_penalty=student_consecutive_penalty,
        period_penalty=period_penalty,
        room_penalty=room_penalty,
        total_penalty=raw_total,
        weighted_total_penalty=weighted_total,
        max_proctor_workload=max_workload,
        min_proctor_workload=min_workload,
        proctor_workload_range=workload_range,
        total_wasted_seats=total_wasted_seats,
        consecutive_student_events=consecutive_student_events,
        daily_exam_counts=dict(daily_counts),
    )
