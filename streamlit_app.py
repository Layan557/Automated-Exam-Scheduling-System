"""
Automated Exam Scheduling System — Web Application
==================================================
University of Hail — College of Computer Science and Software Engineering
Graduation Project — Examination Committee Automation Platform

Week 10 Implementation:
- Authentication & Session State Protection
- Role Authorization (ADMIN vs ASSISTANT)
- Executive Scheduling Dashboard
- Course & Examination Management
- Room Venue Management
- Period & Time-Slot Management
- Faculty Proctor Management
- Proctor Availability Matrix (HC6)
"""

from pathlib import Path
import sys
import streamlit as st

# Ensure project root is available in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import check_db_connection, get_settings
from app.ui.pages import (
    render_courses_page,
    render_dashboard_page,
    render_login_page,
    render_proctor_availability_page,
    render_proctors_page,
    render_rooms_page,
    render_schedule_generation_page,
    render_schedule_history_page,
    render_time_slots_page,
    render_timetable_page,
)
from app.ui.session import (
    get_current_user,
    init_session_state,
    is_authenticated,
    logout_user,
)

# -----------------------------------------------------------------------------
# Streamlit Page Configuration
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Automated Exam Scheduler | University of Hail",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize Session State
init_session_state()

# -----------------------------------------------------------------------------
# Authentication Guard (Task 3 & 4)
# -----------------------------------------------------------------------------
if not is_authenticated():
    render_login_page()
    st.stop()

# -----------------------------------------------------------------------------
# Authenticated Shell & Sidebar Navigation (Task 5 & 6)
# -----------------------------------------------------------------------------
user = get_current_user()

st.sidebar.markdown(
    """
    <div style="text-align: center; padding-bottom: 0.5rem;">
        <h2 style="margin: 0; color: #1E3A8A; font-size: 1.3rem;">🎓 UoH Exam Scheduler</h2>
        <p style="margin: 0; color: #6B7280; font-size: 0.8rem;">College of Computer Science</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.sidebar.markdown("---")

# User Badge
st.sidebar.markdown(f"👤 **{user.full_name}**")
role_color = "#1E40AF" if user.is_admin else "#047857"
role_badge = f'<span style="background-color: {role_color}; color: white; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem; font-weight: bold;">{user.role}</span>'
st.sidebar.markdown(f"Role: {role_badge}", unsafe_allow_html=True)
st.sidebar.caption(f"User: `{user.username}`")

st.sidebar.markdown("---")

# Navigation Menu
nav_options = [
    "📊 Dashboard",
    "📚 Courses & Exams",
    "🏛️ Rooms & Venues",
    "⏰ Time Slots",
    "👨‍🏫 Proctors",
    "📋 Proctor Availability",
    "⚙️ Schedule Generator",
    "📅 Timetable Inspector",
    "📜 Schedule History",
]

# Set active page from session or default
current_nav = st.session_state.get("current_nav_page", "📊 Dashboard")
default_idx = nav_options.index(current_nav) if current_nav in nav_options else 0

selected_nav = st.sidebar.radio(
    "Main Navigation",
    options=nav_options,
    index=default_idx,
    label_visibility="collapsed",
)
st.session_state["current_nav_page"] = selected_nav

st.sidebar.markdown("---")

# Database status indicator in sidebar
settings = get_settings()
db_connected, _ = check_db_connection(settings)
sqlite_exists = Path("data/exam_scheduler.db").exists()

if db_connected:
    st.sidebar.success("🟢 Database Connected (MySQL)")
elif sqlite_exists:
    st.sidebar.success("🟢 Local Database Connected (SQLite)")
else:
    st.sidebar.error("🔴 Database Offline")

# Logout button (Task 5)
if st.sidebar.button("🚪 Sign Out", type="secondary", use_container_width=True):
    logout_user()
    st.rerun()

st.sidebar.caption("Automated Exam Scheduling System • v1.1 (Week 11)")

# -----------------------------------------------------------------------------
# Main Page Router
# -----------------------------------------------------------------------------
if selected_nav == "📊 Dashboard":
    render_dashboard_page()
elif selected_nav == "📚 Courses & Exams":
    render_courses_page()
elif selected_nav == "🏛️ Rooms & Venues":
    render_rooms_page()
elif selected_nav == "⏰ Time Slots":
    render_time_slots_page()
elif selected_nav == "👨‍🏫 Proctors":
    render_proctors_page()
elif selected_nav == "📋 Proctor Availability":
    render_proctor_availability_page()
elif selected_nav == "⚙️ Schedule Generator":
    render_schedule_generation_page()
elif selected_nav == "📅 Timetable Inspector":
    render_timetable_page()
elif selected_nav == "📜 Schedule History":
    render_schedule_history_page()
