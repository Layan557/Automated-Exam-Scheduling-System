"""
Executive Scheduling Dashboard
==============================
University of Hail — Automated Exam Scheduling System
Week 10 Implementation

Displays real-time database metrics, automated readiness audit status, and latest
solved timetable summary without hardcoded demo figures.
"""

import streamlit as st

from app.repositories import (
    ExamRepository,
    ProctorRepository,
    RoomRepository,
    StudentRepository,
    TimeSlotRepository,
)
from app.services import DataReadinessService, ScheduleRetrievalService
from app.ui.session import get_ui_db_session, get_current_user


def render_dashboard_page() -> None:
    """Renders the central system metrics, dataset counts, and scheduling readiness report."""
    user = get_current_user()
    st.title("📊 Examination Committee Dashboard")
    st.caption(
        f"Active Session: **{user.full_name}** | Role: **{user.role}** | "
        "Real-Time Relational Data & Timetable Status"
    )
    st.markdown("---")

    try:
        with get_ui_db_session() as session:
            # 1. Fetch real entity counts from database
            exam_repo = ExamRepository(session)
            student_repo = StudentRepository(session)
            room_repo = RoomRepository(session)
            slot_repo = TimeSlotRepository(session)
            proctor_repo = ProctorRepository(session)

            exam_count = exam_repo.count()
            student_count = student_repo.count()
            room_count = room_repo.count()
            slot_count = slot_repo.count()
            proctor_count = proctor_repo.count()

            # 2. Fetch Latest Schedule Run
            retrieval_svc = ScheduleRetrievalService(session)
            latest_run_info = retrieval_svc.get_latest_schedule()

            # 3. Perform Pre-Scheduling Readiness Audit
            readiness_svc = DataReadinessService(session)
            readiness = readiness_svc.validate_database()

    except Exception as exc:
        st.error(f"Failed to query database metrics: {exc}")
        return

    # Metric Cards (Row 1)
    st.subheader("🏛️ Institutional Entities Inventory")
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric(label="Courses / Exams", value=f"{exam_count:,}")
    with col2:
        st.metric(label="Registered Students", value=f"{student_count:,}")
    with col3:
        st.metric(label="Examination Halls", value=f"{room_count:,}")
    with col4:
        st.metric(label="Time Slots / Periods", value=f"{slot_count:,}")
    with col5:
        st.metric(label="Faculty Proctors", value=f"{proctor_count:,}")

    st.markdown("---")

    # Section 2: Scheduling Readiness Status Banner
    st.subheader("🔍 Pre-Scheduling Readiness Audit")
    if readiness.is_ready:
        st.success(
            "✅ **SYSTEM READY FOR SCHEDULING:** All required entities, duration limits, "
            "room capacities, and proctor assignments satisfy operational invariants."
        )
    else:
        st.error(
            f"❌ **DATASET NOT READY:** {readiness.error_count} blocking error(s) detected. "
            "Resolve these issues in the management tabs before generating timetables."
        )
        with st.expander("Inspect Pre-Scheduling Errors", expanded=True):
            for err in readiness.errors:
                st.markdown(f"- 🔴 {err}")

    if readiness.warnings:
        with st.expander(f"⚠️ Operational Warnings ({len(readiness.warnings)})"):
            for w in readiness.warnings:
                st.markdown(f"- 🟡 {w}")

    st.markdown("---")

    # Section 3: Latest Timetable Status
    st.subheader("📅 Latest Timetable Generation Status")
    if latest_run_info is not None:
        summary, assignments = latest_run_info
        status_color = "🟢" if summary.status == "OPTIMAL" else "🔵" if summary.status == "FEASIBLE" else "🔴"

        with st.container(border=True):
            col_a, col_b, col_c, col_d = st.columns(4)
            with col_a:
                st.write(f"**Session Name:** {summary.name}")
                st.write(f"**Academic Period:** {summary.term} ({summary.academic_year})")
            with col_b:
                st.write(f"**Solver Status:** {status_color} `{summary.status}`")
                st.write(f"**Solve Time:** `{summary.wall_time_seconds:.3f}s`")
            with col_c:
                st.write(f"**Assigned Exams:** `{len(assignments)}` of `{exam_count}`")
                st.write(f"**Hard Conflicts:** `{summary.conflict_count}`")
            with col_d:
                penalty_label = f"{summary.objective_score:.0f}" if summary.objective_score is not None else "N/A"
                st.write(f"**Penalty Score:** `{penalty_label}`")
                st.write(f"**Created At:** {summary.created_at}")
    else:
        st.info("ℹ️ No generated exam schedules have been persisted yet. Timetables will be generated in Week 11.")

    # Section 4: Operational Workflow Guide
    st.markdown("---")
    st.subheader("📌 Examination Committee Workflow")
    st.markdown(
        """
        1. **Course Management**: Audit registered course codes, academic levels, durations, and student cohort sizes.
        2. **Room Management**: Configure examination halls, physical seating capacities, and room usage penalties.
        3. **Time Slot Management**: Define official exam dates, start times, and period durations.
        4. **Proctor Management**: Maintain faculty supervisor profiles and maximum duty quotas.
        5. **Proctor Availability**: Capture slot-specific invigilator availability for the academic term.
        6. **Schedule Generation**: *(Available Week 11)* Solve the multi-variable constraint optimization model.
        """
    )

