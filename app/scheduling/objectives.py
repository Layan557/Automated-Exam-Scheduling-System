"""
Soft Constraint Optimization Objectives
=======================================
University of Hail — Automated Exam Scheduling System
Week 8 Implementation

Translates soft constraint preferences into pure integer linear CP-SAT objective terms:
  - SC1: Day distribution balance (L1 absolute deviation from average daily exams)
  - SC2: Room seating utilization (linear minimization of unused capacity slack)
  - SC3: Proctor workload balance (L1 absolute deviation from average supervision duties)
  - SC4: Student consecutive exam reduction (penalizing adjacent slots on the same date)
  - SC5: Institutional period penalties (linear sum of assigned slot penalties)
  - SC6: Institutional room penalties (linear sum of assigned room penalties)

Enforces exact integer arithmetic without floating-point approximations.
"""

from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from app.scheduling.config import SolverConfig
from app.scheduling.problem_instance import SchedulingProblemData
from app.scheduling.score import get_consecutive_slot_pairs
from app.scheduling.variables import SchedulingVariables
from app.utils.logger import get_logger

logger = get_logger("app.scheduling.objectives")


def add_soft_constraints_and_objective(
    model: Any,
    variables: SchedulingVariables,
    problem_data: SchedulingProblemData,
    config: SolverConfig,
) -> Optional[Any]:
    """
    Constructs the multi-criteria weighted integer objective function in CP-SAT
    and registers model.Minimize(total_objective).
    
    Args:
        model: Google OR-Tools cp_model.CpModel instance.
        variables: Registry of instantiated candidate booleans and coordinates.
        problem_data: Problem data DTO snapshot.
        config: Solver configuration specifying weights and feature toggles.
        
    Returns:
        The aggregated CP-SAT linear expression representing total weighted penalty.
    """
    if not config.optimization_enabled:
        logger.info("Optimization disabled (feasible-only mode). No objective posted.")
        return None

    weights = config.weights
    objective_terms: List[Any] = []

    # -------------------------------------------------------------------------
    # SC1: Day Distribution Penalty
    # Objective: Avoid clustering examinations onto a small number of days.
    # Formulation: L1 distance sum(|exams_on_day_d - target|)
    # -------------------------------------------------------------------------
    if config.enable_sc1_day_distribution and weights.day_distribution > 0:
        distinct_dates = sorted(list({s.exam_date for s in problem_data.time_slots.values()}))
        num_days = max(1, len(distinct_dates))
        target_daily = len(problem_data.exams) // num_days

        # Pre-group candidate variables by slot exam_date
        cands_by_date = defaultdict(list)
        for cand in variables.candidates.values():
            slot = problem_data.time_slots.get(cand.time_slot_id)
            if slot:
                cands_by_date[slot.exam_date].append(variables.assignment_vars[cand.candidate_id])

        day_dev_terms = []
        for d in distinct_dates:
            date_vars = cands_by_date.get(d, [])
            if date_vars:
                daily_cnt = model.NewIntVar(0, len(problem_data.exams), f"sc1_cnt_{d}")
                model.Add(daily_cnt == sum(date_vars))
                diff_var = model.NewIntVar(-len(problem_data.exams), len(problem_data.exams), f"sc1_diff_{d}")
                model.Add(diff_var == daily_cnt - target_daily)
                dev = model.NewIntVar(0, len(problem_data.exams), f"sc1_dev_{d}")
                model.AddAbsEquality(dev, diff_var)
                day_dev_terms.append(dev)
            else:
                # 0 exams on this day, constant deviation is target_daily
                day_dev_terms.append(target_daily)

        if day_dev_terms:
            sc1_term = weights.day_distribution * sum(day_dev_terms)
            objective_terms.append(sc1_term)
            logger.debug("SC1 Day Distribution registered with weight %d.", weights.day_distribution)

    # -------------------------------------------------------------------------
    # SC2: Room Seating Capacity Utilization
    # Objective: Minimize wasted seat capacity (room.capacity - exam.student_count).
    # Formulation: Linear sum over candidate booleans
    # -------------------------------------------------------------------------
    if config.enable_sc2_room_utilization and weights.room_utilization > 0:
        room_waste_terms = []
        for cand in variables.candidates.values():
            room = problem_data.rooms.get(cand.room_id)
            exam = problem_data.exams.get(cand.exam_id)
            if room and exam:
                wasted = max(0, room.capacity - exam.student_count)
                if wasted > 0:
                    var = variables.assignment_vars[cand.candidate_id]
                    room_waste_terms.append(wasted * var)

        if room_waste_terms:
            sc2_term = weights.room_utilization * sum(room_waste_terms)
            objective_terms.append(sc2_term)
            logger.debug(
                "SC2 Room Utilization registered (%d positive slack candidates) with weight %d.",
                len(room_waste_terms), weights.room_utilization
            )

    # -------------------------------------------------------------------------
    # SC3: Proctor Workload Balance
    # Objective: Distribute exam supervision duties equitably across proctors.
    # Formulation: L1 distance sum(|proctor_duties_p - target|)
    # -------------------------------------------------------------------------
    if config.enable_sc3_proctor_balance and weights.proctor_balance > 0:
        active_proctors = [p for p in problem_data.proctors.values() if p.is_active]
        num_proctors = max(1, len(active_proctors))
        target_duties = len(problem_data.exams) // num_proctors

        # Pre-group candidate variables by proctor_id
        cands_by_proctor = defaultdict(list)
        for cand in variables.candidates.values():
            cands_by_proctor[cand.proctor_id].append(variables.assignment_vars[cand.candidate_id])

        proctor_dev_terms = []
        for p in active_proctors:
            p_vars = cands_by_proctor.get(p.id, [])
            if p_vars:
                duties_var = model.NewIntVar(0, len(problem_data.exams), f"sc3_duties_{p.id}")
                model.Add(duties_var == sum(p_vars))
                diff_var = model.NewIntVar(-len(problem_data.exams), len(problem_data.exams), f"sc3_diff_{p.id}")
                model.Add(diff_var == duties_var - target_duties)
                pdev = model.NewIntVar(0, len(problem_data.exams), f"sc3_dev_{p.id}")
                model.AddAbsEquality(pdev, diff_var)
                proctor_dev_terms.append(pdev)
            else:
                proctor_dev_terms.append(target_duties)

        if proctor_dev_terms:
            sc3_term = weights.proctor_balance * sum(proctor_dev_terms)
            objective_terms.append(sc3_term)
            logger.debug("SC3 Proctor Workload Balance registered with weight %d.", weights.proctor_balance)

    # -------------------------------------------------------------------------
    # SC4: Student Consecutive Examination Reduction
    # Objective: Penalize same-day consecutive examinations for enrolled students.
    # Formulation: Boolean activation of adjacent slots for conflicting pairs
    # -------------------------------------------------------------------------
    if config.enable_sc4_student_consecutive and weights.student_consecutive > 0:
        consecutive_pairs = get_consecutive_slot_pairs(problem_data)
        consec_terms = []
        counter = 0

        for (e1_id, e2_id), shared_count in problem_data.conflict_matrix.items():
            if shared_count <= 0:
                continue

            # Check each consecutive slot pair (s1, s2)
            for (s1, s2) in consecutive_pairs:
                # Direction 1: e1 in s1, e2 in s2
                cands_e1_s1 = variables.exam_slot_candidates.get((e1_id, s1), [])
                cands_e2_s2 = variables.exam_slot_candidates.get((e2_id, s2), [])
                if cands_e1_s1 and cands_e2_s2:
                    y1 = sum(variables.assignment_vars[c.candidate_id] for c in cands_e1_s1)
                    y2 = sum(variables.assignment_vars[c.candidate_id] for c in cands_e2_s2)
                    b1 = model.NewBoolVar(f"sc4_b_{counter}")
                    counter += 1
                    model.Add(b1 <= y1)
                    model.Add(b1 <= y2)
                    model.Add(b1 >= y1 + y2 - 1)
                    consec_terms.append(shared_count * b1)

                # Direction 2: e1 in s2, e2 in s1
                cands_e1_s2 = variables.exam_slot_candidates.get((e1_id, s2), [])
                cands_e2_s1 = variables.exam_slot_candidates.get((e2_id, s1), [])
                if cands_e1_s2 and cands_e2_s1:
                    y3 = sum(variables.assignment_vars[c.candidate_id] for c in cands_e1_s2)
                    y4 = sum(variables.assignment_vars[c.candidate_id] for c in cands_e2_s1)
                    b2 = model.NewBoolVar(f"sc4_b_{counter}")
                    counter += 1
                    model.Add(b2 <= y3)
                    model.Add(b2 <= y4)
                    model.Add(b2 >= y3 + y4 - 1)
                    consec_terms.append(shared_count * b2)

        if consec_terms:
            sc4_term = weights.student_consecutive * sum(consec_terms)
            objective_terms.append(sc4_term)
            logger.debug(
                "SC4 Student Consecutive registered (%d potential conflict adjacencies) with weight %d.",
                len(consec_terms), weights.student_consecutive
            )

    # -------------------------------------------------------------------------
    # SC5: Benchmark Period Penalties
    # Objective: Minimize assignments to penalized periods.
    # Formulation: Linear sum over period penalties
    # -------------------------------------------------------------------------
    if config.enable_sc5_period_penalty and weights.period_penalty > 0:
        period_pen_terms = []
        for cand in variables.candidates.values():
            slot = problem_data.time_slots.get(cand.time_slot_id)
            if slot and slot.penalty > 0:
                var = variables.assignment_vars[cand.candidate_id]
                period_pen_terms.append(slot.penalty * var)

        if period_pen_terms:
            sc5_term = weights.period_penalty * sum(period_pen_terms)
            objective_terms.append(sc5_term)
            logger.debug(
                "SC5 Period Penalties registered (%d candidates in penalized periods) with weight %d.",
                len(period_pen_terms), weights.period_penalty
            )

    # -------------------------------------------------------------------------
    # SC6: Benchmark Room Penalties
    # Objective: Minimize assignments to secondary or penalized rooms.
    # Formulation: Linear sum over room penalties
    # -------------------------------------------------------------------------
    if config.enable_sc6_room_penalty and weights.room_penalty > 0:
        room_pen_terms = []
        for cand in variables.candidates.values():
            room = problem_data.rooms.get(cand.room_id)
            if room and room.penalty > 0:
                var = variables.assignment_vars[cand.candidate_id]
                room_pen_terms.append(room.penalty * var)

        if room_pen_terms:
            sc6_term = weights.room_penalty * sum(room_pen_terms)
            objective_terms.append(sc6_term)
            logger.debug(
                "SC6 Room Penalties registered (%d candidates in penalized rooms) with weight %d.",
                len(room_pen_terms), weights.room_penalty
            )

    # -------------------------------------------------------------------------
    # Post Aggregated Objective to CP-SAT Model
    # -------------------------------------------------------------------------
    if objective_terms:
        total_obj_expr = sum(objective_terms)
        model.Minimize(total_obj_expr)
        logger.info(
            "Registered total weighted objective function across %d active soft constraint criteria.",
            len(objective_terms)
        )
        return total_obj_expr
    else:
        logger.info("No soft constraint penalties were active. Running purely feasible.")
        return None
