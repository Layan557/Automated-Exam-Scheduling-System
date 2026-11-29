"""
Placeholder Views for Schedule Generator and Timetable Inspector
================================================================
University of Hail — Automated Exam Scheduling System
"""

import streamlit as st


def render_generator_placeholder() -> None:
    """Renders the Schedule Generator placeholder view."""
    st.title("⚙️ Automated Timetable Generator")
    st.caption("Constraint-Based Examination Timetable Optimization Engine (Google OR-Tools CP-SAT)")
    st.markdown("---")

    st.info(
        "🚧 **SCHEDULE GENERATOR**\n\n"
        "The underlying application backend (`ScheduleGenerationService`) is fully developed and operational, "
        "featuring multi-criteria optimization across SC1–SC6 and independent post-solution validation."
    )


def render_timetable_placeholder() -> None:
    """Renders the Timetable Inspector placeholder view."""
    st.title("📅 Interactive Timetable Inspector")
    st.caption("Multi-Dimensional Timetable Inspection Grids & Conflict Visualizer")
    st.markdown("---")

    st.info(
        "🚧 **TIMETABLE INSPECTOR**\n\n"
        "Allows Examination Committee members to inspect solved schedules across multiple projections."
    )


