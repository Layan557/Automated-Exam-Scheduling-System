"""
Schedule Generation Page
========================
University of Hail — Automated Exam Scheduling System
Week 11 Implementation

Provides the administrative user interface for configuring, triggering, and inspecting
the CP-SAT examination schedule generation service. Strictly decoupled from solver logic;
all scheduling workflows execute via ScheduleGenerationService.
"""

from typing import List, Optional
import streamlit as st

from app.repositories import (
    ExamRepository,
    ProctorRepository,
    RoomRepository,
    StudentRepository,
    TimeSlotRepository,
)
from app.scheduling.config import SoftConstraintWeights
from app.scheduling.diagnostics import IssueCategory, IssueSeverity, PreSolveDiagnostics, SchedulingIssue
from app.scheduling.result import SolverStatus
from app.scheduling.score import SoftConstraintScore
from app.services.readiness_service import DataReadinessResult, DataReadinessService
from app.services.schedule_export_service import ScheduleExportService
from app.services.schedule_generation_service import (
    ScheduleGenerationConfig,
    ScheduleGenerationResult,
    ScheduleGenerationService,
)
from app.services.scheduling_data_service import SchedulingDataService
from app.ui.session import get_current_user, get_ui_db_session, is_admin


def render_schedule_generation_page() -> None:
    """Renders the main schedule generation user interface."""
    st.title("⚙️ Examination Schedule Generation Engine")
    st.caption("University of Hail • College of Computer Science & Software Engineering")
    st.markdown(
        "Configure solver parameters, verify dataset readiness, execute Google OR-Tools CP-SAT "
        "constraint optimization, and inspect independent validation results."
    )
    st.markdown("---")

    user = get_current_user()
    if not is_admin():
        st.warning(
            "🔒 **Restricted Access:** Generating schedules requires Administrator privileges "
            "(Head of Examination Committee). Committee Assistants can inspect timetables and "
            "review previous runs in read-only mode."
        )

    # -------------------------------------------------------------------------
    # SECTION 1: PRE-SOLVE DATA READINESS & STATISTICAL AUDIT (Tasks 1 & 5)
    # -------------------------------------------------------------------------
    st.subheader("1. Pre-Scheduling Dataset Audit")

    with get_ui_db_session() as session:
        total_exams = ExamRepository(session).count()
        total_students = StudentRepository(session).count()
        total_rooms = RoomRepository(session).count()
        total_slots = TimeSlotRepository(session).count()
        total_proctors = ProctorRepository(session).count()

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("📚 Exams", f"{total_exams:,}")
    col2.metric("👨‍🎓 Students", f"{total_students:,}")
    col3.metric("🏛️ Venues / Rooms", f"{total_rooms:,}")
    col4.metric("⏰ Time Slots", f"{total_slots:,}")
    col5.metric("👨‍🏫 Proctors", f"{total_proctors:,}")

    # Maximum simultaneous theoretical capacity
    max_theoretical_capacity = total_rooms * total_slots

    # Pre-solve diagnostic checks
    has_capacity_overflow = total_exams > max_theoretical_capacity

    if total_exams == 0 or total_rooms == 0 or total_slots == 0:
        st.error(
            "🚫 **Blocking Data Error:** Missing prerequisite entities. Ensure examinations, "
            "venues, and time slots are registered before generating schedules."
        )
        return

    # -------------------------------------------------------------------------
    # SECTION 2: SOLVER CONFIGURATION CONTROLS (Tasks 2 & 3)
    # -------------------------------------------------------------------------
    st.markdown("---")
    st.subheader("2. Solver Parameters & Optimization Settings")

    col_cfg1, col_cfg2 = st.columns(2)

    with col_cfg1:
        st.markdown("##### 🎯 Generation Scope & Institutional Context")
        scope_choice = st.radio(
            "Scheduling Scope",
            options=[
                "Selected Pilot / Cohort (Recommended)",
                "Full Catalog (All Registered Examinations)",
            ],
            index=0 if has_capacity_overflow else 1,
            help=(
                "Pilot scope schedules a subset of courses (e.g. 5–30) to quickly verify feasibility "
                "within available room-period slots. Full Catalog schedules every registered course."
            ),
        )

        selected_max_exams: Optional[int] = None
        if "Pilot" in scope_choice:
            default_pilot = min(20, max_theoretical_capacity)
            selected_max_exams = st.number_input(
                "Number of Examinations to Schedule",
                min_value=2,
                max_value=max(2, min(total_exams, max_theoretical_capacity)),
                value=min(default_pilot, 15),
                step=1,
                help=f"Theoretical maximum simultaneous capacity: {max_theoretical_capacity} exams.",
            )
            st.info(
                f"ℹ️ Pilot scope active: Solver will schedule the first **{selected_max_exams}** courses "
                f"across all {total_rooms} rooms and {total_slots} time slots."
            )
        else:
            if has_capacity_overflow:
                st.error(
                    f"⚠️ **Infeasibility Alert (HC1 Bound):** Total examinations ({total_exams}) "
                    f"exceeds total room-period slots ({total_rooms} rooms × {total_slots} slots = "
                    f"{max_theoretical_capacity}). Institutional Room Exclusivity prevents solving "
                    "the entire catalog without additional rooms or dates. Please select Pilot Scope."
                )

        schedule_name = st.text_input(
            "Schedule Name / Run Label",
            value=f"Term 1 Final Schedule ({'Pilot' if selected_max_exams else 'Full'})",
            help="Descriptive name recorded in the schedule history.",
        )

        col_sub1, col_sub2 = st.columns(2)
        with col_sub1:
            academic_year = st.text_input("Academic Year", value="2025-2026")
        with col_sub2:
            term_name = st.text_input("Academic Term", value="Term 1")

    with col_cfg2:
        st.markdown("##### ⚙️ Mathematical Solver Controls")

        optimization_mode = st.radio(
            "Optimization Engine Mode",
            options=[
                "🚀 Optimization Enabled (Solve & Optimize Soft Constraints)",
                "⚡ Rapid Feasible Search (First Valid Clash-Free Timetable)",
            ],
            index=0,
            help=(
                "Optimization Mode seeks to minimize student consecutive exams, spread out papers, "
                "and balance proctor workloads. Feasible Mode returns as soon as a clash-free timetable is proven."
            ),
        )
        is_optimization_enabled = "Optimization Enabled" in optimization_mode

        time_limit_seconds = st.slider(
            "Maximum Solving Time Limit (Seconds)",
            min_value=5,
            max_value=180,
            value=30 if is_optimization_enabled else 15,
            step=5,
            help="CP-SAT solver will return the best verified solution found within this time limit.",
        )

        save_to_db = st.checkbox(
            "Persist Schedule Run to Database",
            value=True,
            help="Saves the generated assignments and solver run metrics to the permanent database.",
        )

        admin_notes = st.text_area(
            "Administrative Notes (Optional)",
            value="",
            placeholder="e.g. Conducted for Term 1 examination committee preliminary review.",
            height=70,
        )

    # -------------------------------------------------------------------------
    # SECTION 3: ADVANCED SOFT-CONSTRAINT WEIGHTS (Task 3)
    # -------------------------------------------------------------------------
    with st.expander("🎛️ Advanced Soft-Constraint Penalty Weights (Optimization Preferences)", expanded=False):
        st.markdown(
            "Customize the relative penalty weights for institutional quality criteria (SC1–SC6). "
            "Higher weights instruct the solver to prioritize avoiding that specific condition."
        )
        col_w1, col_w2, col_w3 = st.columns(3)

        with col_w1:
            w_student_consec = st.number_input("SC4: Student Consecutive Exams (High Priority)", min_value=0, max_value=50, value=5)
            w_proctor_bal = st.number_input("SC3: Faculty Proctor Workload Balance", min_value=0, max_value=50, value=2)

        with col_w2:
            w_day_dist = st.number_input("SC1: Day Distribution (Pacing)", min_value=0, max_value=50, value=1)
            w_room_util = st.number_input("SC2: Room Utilization (Seat Conservation)", min_value=0, max_value=50, value=1)

        with col_w3:
            w_period_pen = st.number_input("SC5: Period Inconvenience Penalty", min_value=0, max_value=50, value=1)
            w_room_pen = st.number_input("SC6: Secondary Room Usage Penalty", min_value=0, max_value=50, value=1)

    soft_weights = SoftConstraintWeights(
        day_distribution=w_day_dist,
        room_utilization=w_room_util,
        proctor_balance=w_proctor_bal,
        student_consecutive=w_student_consec,
        period_penalty=w_period_pen,
        room_penalty=w_room_pen,
    )

    # -------------------------------------------------------------------------
    # SECTION 4: GENERATION WORKFLOW & EXECUTION (Tasks 4 & 5)
    # -------------------------------------------------------------------------
    st.markdown("---")
    st.subheader("3. Execute Schedule Generation")

    can_generate = is_admin() and not (selected_max_exams is None and has_capacity_overflow)

    if not can_generate and not is_admin():
        st.info("ℹ️ Login as an Administrator to execute schedule generation.")
    elif not can_generate and has_capacity_overflow:
        st.warning("⚠️ Full catalog exceeds room capacity. Please switch to Pilot Scope to generate.")

    gen_clicked = st.button(
        "🚀 Generate Examination Schedule",
        type="primary",
        disabled=not can_generate,
        use_container_width=True,
    )

    if gen_clicked:
        with st.status("Executing Schedule Generation Pipeline...", expanded=True) as status_box:
            st.write("📥 Step 1/7: Loading scheduling data and constructing problem instance...")
            with get_ui_db_session() as session:
                generation_service = ScheduleGenerationService(session)

                st.write("🔍 Step 2/7: Running pre-solve readiness validation and diagnostic audit...")
                st.write("📐 Step 3/7: Precomputing candidate assignments & building Google OR-Tools CP-SAT model...")
                st.write(f"⚙️ Step 4/7: Solving constraint model (Time limit: {time_limit_seconds}s, Mode: {'Optimized' if is_optimization_enabled else 'Feasible'})...")

                config = ScheduleGenerationConfig(
                    term_name=term_name,
                    academic_year=academic_year,
                    schedule_name=schedule_name.strip() or "Generated Schedule",
                    optimization_enabled=is_optimization_enabled,
                    time_limit_seconds=float(time_limit_seconds),
                    soft_weights=soft_weights,
                    save_to_database=save_to_db,
                    notes=admin_notes.strip() or None,
                    max_exams=selected_max_exams,
                )

                result = generation_service.generate_schedule(config)

                st.write("🛡️ Step 5/7: Executing independent post-solution hard constraint validator (HC1–HC9)...")
                st.write("📊 Step 6/7: Calculating soft-constraint penalty breakdown and quality metrics...")
                if result.is_valid and result.schedule_id:
                    st.write(f"💾 Step 7/7: Persisting validated schedule to database (Run ID: #{result.schedule_id})...")
                    status_box.update(label="Schedule Generation Completed Successfully!", state="complete", expanded=False)
                elif result.status in ("INFEASIBLE", "INVALID_INPUT"):
                    status_box.update(label=f"Generation Halted: {result.status}", state="error", expanded=True)
                elif result.status == "TIMEOUT":
                    status_box.update(label="Solver Timeout Reached", state="error", expanded=True)
                else:
                    status_box.update(label=f"Generation Ended: {result.status}", state="error", expanded=True)

        st.session_state["latest_generation_result"] = result
        if result.schedule_id:
            st.session_state["active_schedule_id"] = result.schedule_id

    # -------------------------------------------------------------------------
    # SECTION 5: DISPLAY SOLVER RESULT & METRICS (Tasks 6, 7, 8, 15)
    # -------------------------------------------------------------------------
    result: Optional[ScheduleGenerationResult] = st.session_state.get("latest_generation_result")

    if result is not None:
        st.markdown("---")
        st.subheader("4. Solver Outcome & Diagnostic Report")

        # Task 6 Wording requirements
        if result.solver_status == SolverStatus.OPTIMAL:
            st.success("🏆 **Optimal solution found according to the configured objective.**")
        elif result.solver_status == SolverStatus.FEASIBLE or result.status == "FEASIBLE":
            st.info("ℹ️ **Feasible solution generated.** (Feasible timetable verified; not proven mathematically optimal within the configured time limit).")
        elif result.solver_status == SolverStatus.INFEASIBLE or result.status == "INFEASIBLE":
            st.error("❌ **Solver reports the current problem as infeasible.** No assignment combination satisfies all mandatory hard constraints.")
        elif result.solver_status == SolverStatus.UNKNOWN or result.status == "TIMEOUT":
            st.warning("⏱️ **No conclusive solution was obtained within configured time limits.** Consider increasing time limit or relaxing soft constraints.")
        elif result.status == "INVALID_INPUT":
            st.error("🚫 **Input data rejected by pre-solve diagnostics.** Correct the data issues below before attempting to solve.")
        else:
            st.error(f"⚠️ **Generation Status:** {result.status} — {result.message}")

        # Metrics Summary Row
        m_col1, m_col2, m_col3, m_col4, m_col5, m_col6 = st.columns(6)
        m_col1.metric("Solver Status", result.solver_status.value if hasattr(result.solver_status, "value") else str(result.solver_status))
        m_col2.metric("Execution Time", f"{result.execution_time_seconds:.2f}s")
        m_col3.metric("Exams Scheduled", f"{len(result.assignments)}")

        # Task 15: Conflict Validation Display
        # Show "Hard Violations: 0" ONLY after independent validator confirms it!
        val_res = result.validation_result
        if val_res is not None and val_res.is_valid and val_res.total_violations == 0:
            m_col4.metric("Hard Violations", "0 ✅", help="Independently verified by HardConstraintValidator: 0 violations across HC1–HC9.")
        elif val_res is not None:
            m_col4.metric("Hard Violations", f"{val_res.total_violations} ❌", help="Hard constraint violations detected by independent validator!")
        else:
            m_col4.metric("Hard Violations", "N/A", help="No valid schedule was generated.")

        obj_display = f"{result.objective_value:.1f}" if result.objective_value is not None else "N/A"
        m_col5.metric("Objective Score", obj_display, help="Weighted sum of soft constraint penalty points (lower is better).")
        m_col6.metric("Optimization", "Optimized" if is_optimization_enabled else "Feasible Only")

        # Independent Validator Banner
        if val_res is not None and val_res.is_valid:
            st.success(
                "🛡️ **Independent Post-Solution Validator:** Confirmed **0 hard-constraint violations**. "
                "Room exclusivity, faculty availability, student clash prevention, and period durations strictly satisfied."
            )
        elif val_res is not None and not val_res.is_valid:
            st.error(
                f"🚨 **Independent Validation Failed:** {val_res.total_violations} hard-constraint violations detected! "
                "This schedule has been marked invalid and was NOT persisted as a valid timetable."
            )

        # ---------------------------------------------------------------------
        # Task 7: Soft-Constraint Penalty Breakdown
        # ---------------------------------------------------------------------
        score: Optional[SoftConstraintScore] = result.penalty_breakdown
        if score is not None and result.is_valid:
            st.markdown("##### 📊 Penalty Breakdown (Optimization Quality Metrics)")
            st.caption("Calculated by independent soft constraint evaluation model (lower penalties indicate higher quality).")

            p_col1, p_col2, p_col3, p_col4 = st.columns(4)
            p_col1.metric("Total Soft Penalty", f"{score.total_penalty:,}")
            p_col1.caption(f"Weighted Total: {score.weighted_total_penalty:,}")

            p_col2.metric("SC1: Day Distribution", f"{score.day_distribution_penalty:,}")
            p_col2.caption("Exam pacing penalty")

            p_col3.metric("SC2: Room Utilization", f"{score.room_utilization_penalty:,}")
            p_col3.caption(f"{score.total_wasted_seats:,} wasted seats")

            p_col4.metric("SC3: Proctor Balance", f"{score.proctor_balance_penalty:,}")
            p_col4.caption(f"Range: {score.min_proctor_workload}..{score.max_proctor_workload} duties")

            p_col5, p_col6, p_col7 = st.columns(3)
            p_col5.metric("SC4: Student Consecutive", f"{score.student_consecutive_penalty:,}")
            p_col5.caption(f"{score.consecutive_student_events} fatigue events")

            p_col6.metric("SC5: Period Penalties", f"{score.period_penalty:,}")
            p_col6.caption("Unfavored periods")

            p_col7.metric("SC6: Room Penalties", f"{score.room_penalty:,}")
            p_col7.caption("Secondary venues")

        # ---------------------------------------------------------------------
        # Task 8: Structured Issues & Error Display
        # ---------------------------------------------------------------------
        if result.issues:
            st.markdown("##### ⚠️ Diagnostic Issues & Failure Analysis")
            for issue in result.issues:
                cat_color = "red" if issue.is_blocking else "orange"
                st.markdown(
                    f"""
                    <div style="border-left: 4px solid {cat_color}; background-color: #F9FAFB; padding: 10px 14px; margin-bottom: 8px; border-radius: 4px;">
                        <span style="font-weight: bold; color: #111827;">[{issue.category}] {issue.code}</span>
                        <span style="background-color: {'#DC2626' if issue.is_blocking else '#D97706'}; color: white; padding: 1px 6px; border-radius: 3px; font-size: 0.75rem; margin-left: 8px;">{issue.severity}</span>
                        <p style="margin: 4px 0 2px 0; color: #374151;">{issue.message}</p>
                        {f'<p style="margin: 0; color: #4B5563; font-size: 0.85rem;"><strong>Suggested Action:</strong> {issue.suggested_action}</p>' if issue.suggested_action else ''}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        # ---------------------------------------------------------------------
        # Actions: Quick Navigation & Export
        # ---------------------------------------------------------------------
        if result.is_valid and result.schedule_id:
            st.markdown("##### 🎯 Next Steps")
            act_col1, act_col2 = st.columns(2)
            with act_col1:
                st.info(f"Schedule Run **#{result.schedule_id}** is saved in the database. Open the Timetable Inspector to review.")
            with act_col2:
                if result.presentation_assignments:
                    csv_data = ScheduleExportService.export_assignments_to_csv_string(result.presentation_assignments)
                    st.download_button(
                        label="📥 Download Generated Timetable (CSV)",
                        data=csv_data,
                        file_name=f"uoh_exam_schedule_run_{result.schedule_id}.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )
