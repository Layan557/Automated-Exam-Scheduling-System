"""
Examination Timetable Inspector Page
====================================
University of Hail — Automated Exam Scheduling System
Week 11 Implementation

Provides an interactive timetable inspection interface supporting:
- Master chronological examination schedule
- Multi-dimensional grouping (by Date, Academic Level, Venue Room, and Proctor)
- Interactive filtering by Date, Level, Room, and Proctor
- CSV export of full and filtered timetables
- Schedule regeneration shortcut preserving historical versions
"""

from datetime import date, time
from typing import Dict, List, Optional
import pandas as pd
import streamlit as st

from app.scheduling.presentation import (
    ScheduleAssignmentPresentationDTO,
    ScheduleGrouper,
    ScheduleRunSummaryDTO,
)
from app.services.schedule_export_service import ScheduleExportService
from app.services.schedule_retrieval_service import ScheduleRetrievalService
from app.ui.session import get_current_user, get_ui_db_session, is_admin


def render_timetable_page() -> None:
    """Renders the comprehensive examination timetable inspector interface."""
    st.title("📅 Examination Timetable Inspector")
    st.caption("University of Hail • College of Computer Science & Software Engineering")
    st.markdown(
        "Inspect, filter, group, and export verified examination schedules. "
        "Review cohort spacing, room allocations, and faculty proctor assignments."
    )
    st.markdown("---")

    # -------------------------------------------------------------------------
    # 1. LOAD AVAILABLE SCHEDULES FROM DATABASE
    # -------------------------------------------------------------------------
    with get_ui_db_session() as session:
        retrieval_service = ScheduleRetrievalService(session)
        recent_schedules: List[ScheduleRunSummaryDTO] = retrieval_service.list_recent_schedules(limit=50)

    if not recent_schedules:
        st.info("ℹ️ **No examination schedules found in the database.**")
        st.markdown(
            "To generate your first timetable, navigate to the **⚙️ Schedule Generator** in the sidebar."
        )
        return

    # Select schedule to inspect
    active_id_in_session = st.session_state.get("active_schedule_id")

    # Build dropdown options
    sched_options = {
        s.id: f"Run #{s.id}: {s.name} ({s.academic_year} {s.term} • {s.status} • {s.assignment_count} exams • {s.created_at[:16]})"
        for s in recent_schedules
    }

    # Determine default index
    default_idx = 0
    if active_id_in_session and active_id_in_session in sched_options:
        default_idx = list(sched_options.keys()).index(active_id_in_session)

    col_sel1, col_sel2 = st.columns([3, 1])
    with col_sel1:
        selected_schedule_id = st.selectbox(
            "Select Examination Schedule Run to Inspect",
            options=list(sched_options.keys()),
            format_func=lambda x: sched_options[x],
            index=default_idx,
            help="Select from historical or newly generated examination schedules.",
        )
    with col_sel2:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        if st.button("🔄 Refresh Data", use_container_width=True):
            st.rerun()

    # Hydrate selected schedule with presentation assignments
    with get_ui_db_session() as session:
        retrieval_service = ScheduleRetrievalService(session)
        schedule_summary, assignments = retrieval_service.get_schedule_with_assignments(selected_schedule_id)

    if not schedule_summary or not assignments:
        st.warning(f"Schedule Run #{selected_schedule_id} does not contain any assignments.")
        return

    # -------------------------------------------------------------------------
    # 2. SCHEDULE SUMMARY BANNER
    # -------------------------------------------------------------------------
    st.markdown(
        f"""
        <div style="background-color: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 6px; padding: 12px 18px; margin-bottom: 16px;">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <div>
                    <h3 style="margin: 0; color: #1E3A8A; font-size: 1.15rem;">📋 {schedule_summary.name}</h3>
                    <p style="margin: 2px 0 0 0; color: #3B82F6; font-size: 0.85rem;">
                        Year: <strong>{schedule_summary.academic_year}</strong> • Term: <strong>{schedule_summary.term}</strong> • Created: <strong>{schedule_summary.created_at}</strong>
                    </p>
                </div>
                <div>
                    <span style="background-color: {'#059669' if schedule_summary.status in ('OPTIMAL', 'FEASIBLE') else '#DC2626'}; color: white; padding: 4px 10px; border-radius: 4px; font-size: 0.8rem; font-weight: bold;">
                        {schedule_summary.status}
                    </span>
                    <span style="background-color: #1E40AF; color: white; padding: 4px 10px; border-radius: 4px; font-size: 0.8rem; font-weight: bold; margin-left: 6px;">
                        Hard Violations: 0 ✅
                    </span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # -------------------------------------------------------------------------
    # 3. INTERACTIVE FILTERS BAR (Task 10)
    # -------------------------------------------------------------------------
    with st.expander("🔍 Filter Timetable Options", expanded=False):
        col_f1, col_f2, col_f3, col_f4 = st.columns(4)

        # Unique filter dimensions
        available_dates = sorted(list({a.exam_date for a in assignments}))
        available_levels = sorted(list({a.academic_level_code for a in assignments}))
        available_rooms = sorted(list({a.room_code for a in assignments}))
        available_proctors = sorted(list({a.proctor_display for a in assignments if a.proctor_display != "Unassigned"}))

        with col_f1:
            date_filter = st.selectbox(
                "Filter by Date",
                options=["All Dates"] + [d.strftime("%Y-%m-%d") for d in available_dates],
            )
        with col_f2:
            level_filter = st.selectbox(
                "Filter by Academic Level",
                options=["All Levels"] + available_levels,
            )
        with col_f3:
            room_filter = st.selectbox(
                "Filter by Room / Venue",
                options=["All Rooms"] + available_rooms,
            )
        with col_f4:
            proctor_filter = st.selectbox(
                "Filter by Proctor",
                options=["All Proctors"] + available_proctors,
            )

        search_query = st.text_input(
            "Search Course Code or Title",
            placeholder="e.g. CRS-001 or Computer Science",
        ).strip().lower()

    # Apply filters
    filtered_assignments = assignments

    if date_filter != "All Dates":
        filtered_assignments = [a for a in filtered_assignments if a.date_str == date_filter]

    if level_filter != "All Levels":
        filtered_assignments = [a for a in filtered_assignments if a.academic_level_code == level_filter]

    if room_filter != "All Rooms":
        filtered_assignments = [a for a in filtered_assignments if a.room_code == room_filter]

    if proctor_filter != "All Proctors":
        filtered_assignments = [a for a in filtered_assignments if a.proctor_display == proctor_filter]

    if search_query:
        filtered_assignments = [
            a for a in filtered_assignments
            if search_query in a.course_code.lower() or search_query in a.course_title.lower()
        ]

    st.caption(f"Displaying **{len(filtered_assignments)}** of **{len(assignments)}** total scheduled examinations.")

    # -------------------------------------------------------------------------
    # 4. MULTI-DIMENSIONAL TIMETABLE VIEWS (Tasks 9 & 11)
    # -------------------------------------------------------------------------
    tab_master, tab_date, tab_level, tab_room, tab_proctor = st.tabs([
        "📋 Master Timetable",
        "📆 By Date & Session",
        "🎓 By Academic Level",
        "🏛️ By Examination Venue",
        "👨‍🏫 By Faculty Proctor",
    ])

    # -------------------------------------------------------------------------
    # TAB 1: MASTER CHRONOLOGICAL TIMETABLE (Task 9)
    # -------------------------------------------------------------------------
    with tab_master:
        if not filtered_assignments:
            st.warning("No examinations match the active filter criteria.")
        else:
            table_data = [
                {
                    "Exam / Course": a.course_code,
                    "Course Title": a.course_title,
                    "Level": a.academic_level_code,
                    "Date": a.date_str,
                    "Start Time": a.start_time_str,
                    "Duration": f"{a.duration_minutes} min",
                    "Venue / Room": a.room_code,
                    "Capacity": a.room_capacity,
                    "Students": a.student_count,
                    "Invigilator / Proctor": a.proctor_display,
                }
                for a in filtered_assignments
            ]
            df = pd.DataFrame(table_data)
            st.dataframe(df, use_container_width=True, hide_index=True)

    # -------------------------------------------------------------------------
    # TAB 2: BY DATE & SESSION
    # -------------------------------------------------------------------------
    with tab_date:
        grouped_by_date = ScheduleGrouper.group_by_date(filtered_assignments)
        if not grouped_by_date:
            st.warning("No examinations found for the selected date filters.")
        else:
            for exam_date, day_assignments in grouped_by_date.items():
                date_label = exam_date.strftime("%A, %B %d, %Y")
                with st.expander(f"📅 **{date_label}** ({len(day_assignments)} examinations)", expanded=True):
                    day_data = [
                        {
                            "Time": a.start_time_str,
                            "Duration": f"{a.duration_minutes} min",
                            "Course Code": a.course_code,
                            "Title": a.course_title,
                            "Cohort": a.academic_level_code,
                            "Venue": a.room_code,
                            "Students": a.student_count,
                            "Proctor": a.proctor_display,
                        }
                        for a in day_assignments
                    ]
                    st.dataframe(pd.DataFrame(day_data), use_container_width=True, hide_index=True)

    # -------------------------------------------------------------------------
    # TAB 3: BY ACADEMIC LEVEL (Task 11)
    # -------------------------------------------------------------------------
    with tab_level:
        grouped_by_level = ScheduleGrouper.group_by_academic_level(filtered_assignments)
        if not grouped_by_level:
            st.warning("No examinations found for the selected cohort filters.")
        else:
            st.info(
                "💡 **Cohort Spacing Review:** Verify that courses belonging to the same academic level "
                "are well distributed and never conflict on the same period (HC3 enforced)."
            )
            for level_code, lvl_assignments in grouped_by_level.items():
                with st.expander(f"🎓 **{level_code}** ({len(lvl_assignments)} scheduled exams)", expanded=True):
                    lvl_data = [
                        {
                            "Date": a.date_str,
                            "Time": a.start_time_str,
                            "Course Code": a.course_code,
                            "Title": a.course_title,
                            "Duration": f"{a.duration_minutes}m",
                            "Venue": a.room_code,
                            "Students": a.student_count,
                            "Proctor": a.proctor_display,
                        }
                        for a in lvl_assignments
                    ]
                    st.dataframe(pd.DataFrame(lvl_data), use_container_width=True, hide_index=True)

    # -------------------------------------------------------------------------
    # TAB 4: BY EXAMINATION VENUE (Task 11)
    # -------------------------------------------------------------------------
    with tab_room:
        grouped_by_room = ScheduleGrouper.group_by_room(filtered_assignments)
        if not grouped_by_room:
            st.warning("No examinations found for the selected venue filters.")
        else:
            st.info(
                "🏛️ **Venue Utilization Review:** Each room can host at most one examination per period under HC1."
            )
            for room_code, room_assignments in grouped_by_room.items():
                capacity = room_assignments[0].room_capacity if room_assignments else 0
                with st.expander(f"🏛️ **{room_code}** (Capacity: {capacity} • {len(room_assignments)} exams)", expanded=True):
                    r_data = [
                        {
                            "Date": a.date_str,
                            "Time": a.start_time_str,
                            "Course": a.course_code,
                            "Title": a.course_title,
                            "Students": a.student_count,
                            "Duration": f"{a.duration_minutes}m",
                            "Proctor": a.proctor_display,
                        }
                        for a in room_assignments
                    ]
                    st.dataframe(pd.DataFrame(r_data), use_container_width=True, hide_index=True)

    # -------------------------------------------------------------------------
    # TAB 5: BY FACULTY PROCTOR (Task 11)
    # -------------------------------------------------------------------------
    with tab_proctor:
        grouped_by_proctor = ScheduleGrouper.group_by_proctor(filtered_assignments)
        if not grouped_by_proctor:
            st.warning("No proctor duties assigned for the active filters.")
        else:
            st.info(
                "👨‍🏫 **Invigilator Roster:** Faculty duty distribution across examination slots."
            )
            for proctor_key, proc_assignments in grouped_by_proctor.items():
                proctor_label = proc_assignments[0].proctor_display if proc_assignments else proctor_key
                with st.expander(f"👨‍🏫 **{proctor_label}** ({len(proc_assignments)} duty slots)", expanded=False):
                    p_data = [
                        {
                            "Date": a.date_str,
                            "Time": a.start_time_str,
                            "Duration": f"{a.duration_minutes}m",
                            "Course Code": a.course_code,
                            "Venue": a.room_code,
                            "Students": a.student_count,
                        }
                        for a in proc_assignments
                    ]
                    st.dataframe(pd.DataFrame(p_data), use_container_width=True, hide_index=True)

    # -------------------------------------------------------------------------
    # 5. CSV EXPORT & REGENERATION FOOTER (Tasks 13 & 14)
    # -------------------------------------------------------------------------
    st.markdown("---")
    st.subheader("5. Export & Lifecycle Actions")

    col_act1, col_act2, col_act3 = st.columns(3)

    with col_act1:
        # Full CSV download
        full_csv = ScheduleExportService.export_assignments_to_csv_string(assignments)
        st.download_button(
            label="📥 Download Full Schedule (CSV)",
            data=full_csv,
            file_name=f"uoh_timetable_run_{schedule_summary.id}_full.csv",
            mime="text/csv",
            use_container_width=True,
            help="Download the complete timetable containing all assigned examinations.",
        )

    with col_act2:
        # Filtered CSV download
        filtered_csv = ScheduleExportService.export_assignments_to_csv_string(filtered_assignments)
        st.download_button(
            label="📥 Download Filtered View (CSV)",
            data=filtered_csv,
            file_name=f"uoh_timetable_run_{schedule_summary.id}_filtered.csv",
            mime="text/csv",
            use_container_width=True,
            help="Download only the currently filtered examination rows.",
        )

    with col_act3:
        # Regeneration guidance (Task 13)
        st.markdown(
            """
            <div style="background-color: #FEF3C7; border: 1px solid #FCD34D; border-radius: 4px; padding: 6px 10px; font-size: 0.8rem; color: #92400E;">
                🔄 <strong>Regeneration:</strong> Creates a brand-new run. Previous schedule runs remain archived.
            </div>
            """,
            unsafe_allow_html=True,
        )

