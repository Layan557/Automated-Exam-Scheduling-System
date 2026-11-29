"""
Schedule History Page
=====================
University of Hail — Automated Exam Scheduling System
Week 11 Implementation

Provides an audit log and historical archive of all CP-SAT solver execution runs.
Allows administrators to review past solve times, objective scores, validation statuses,
and open any historical valid schedule in the Timetable Inspector.
"""

from typing import List, Optional
import pandas as pd
import streamlit as st

from app.scheduling.presentation import ScheduleRunSummaryDTO
from app.services.schedule_export_service import ScheduleExportService
from app.services.schedule_retrieval_service import ScheduleRetrievalService
from app.ui.session import get_ui_db_session


def render_schedule_history_page() -> None:
    """Renders the historical schedule runs archive and audit trail."""
    st.title("📜 Examination Schedule History")
    st.caption("University of Hail • College of Computer Science & Software Engineering")
    st.markdown(
        "Permanent audit trail of all CP-SAT solver execution runs. Every schedule generation "
        "creates an immutable run record preserving execution duration, objective value, and validation status."
    )
    st.markdown("---")

    with get_ui_db_session() as session:
        retrieval_service = ScheduleRetrievalService(session)
        runs: List[ScheduleRunSummaryDTO] = retrieval_service.list_recent_schedules(limit=100)

    if not runs:
        st.info("ℹ️ **No schedule runs have been recorded in the database yet.**")
        st.markdown("Generate a schedule from the **⚙️ Schedule Generator** to populate history.")
        return

    # Statistical Overview Cards
    total_runs = len(runs)
    valid_runs = sum(1 for r in runs if r.is_valid)
    latest_run = runs[0]

    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    col_m1.metric("Total Generation Runs", f"{total_runs}")
    col_m2.metric("Valid Schedules", f"{valid_runs}")
    col_m3.metric("Latest Status", latest_run.status)
    col_m4.metric("Latest Runtime", f"{latest_run.wall_time_seconds:.2f}s")

    st.markdown("---")
    st.subheader("Historical Generation Runs")

    # Format table for display
    runs_data = [
        {
            "Run ID": f"#{r.id}",
            "Schedule Name": r.name,
            "Year / Term": f"{r.academic_year} {r.term}",
            "Solver Status": r.status,
            "Valid": "✅ Valid" if r.is_valid else "❌ Invalid",
            "Exams": r.assignment_count,
            "Hard Violations": f"{r.conflict_count}",
            "Objective Score": f"{r.objective_score:.1f}" if r.objective_score is not None else "N/A",
            "Solve Time": f"{r.wall_time_seconds:.2f}s",
            "Mode": "Optimized" if r.optimization_enabled else "Feasible Only",
            "Generated At": r.created_at,
        }
        for r in runs
    ]

    df_runs = pd.DataFrame(runs_data)
    st.dataframe(df_runs, use_container_width=True, hide_index=True)

    # -------------------------------------------------------------------------
    # INSPECT HISTORICAL RUN
    # -------------------------------------------------------------------------
    st.markdown("---")
    st.subheader("Inspect Specific Schedule Run")

    run_options = {
        r.id: f"Run #{r.id}: {r.name} ({r.academic_year} {r.term} • {r.status} • {r.created_at})"
        for r in runs
    }

    col_insp1, col_insp2 = st.columns([3, 1])
    with col_insp1:
        chosen_run_id = st.selectbox(
            "Select Run to Inspect",
            options=list(run_options.keys()),
            format_func=lambda x: run_options[x],
        )

    with col_insp2:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        if st.button("📅 Open in Timetable Inspector", type="primary", use_container_width=True):
            st.session_state["active_schedule_id"] = chosen_run_id
            st.session_state["current_nav_page"] = "📅 Timetable Inspector"
            st.success(f"Selected Run #{chosen_run_id}. Navigate to Timetable Inspector to view.")
            st.rerun()

    # -------------------------------------------------------------------------
    # EXPORT RUN HISTORY SUMMARY
    # -------------------------------------------------------------------------
    st.markdown("---")
    col_exp1, col_exp2 = st.columns([2, 1])
    with col_exp1:
        st.caption("Download the complete historical audit log of all scheduling runs as a CSV report.")
    with col_exp2:
        summary_csv = ScheduleExportService.export_runs_summary_to_csv_string(runs)
        st.download_button(
            label="📥 Download Run History Summary (CSV)",
            data=summary_csv,
            file_name="uoh_schedule_run_history.csv",
            mime="text/csv",
            use_container_width=True,
        )

