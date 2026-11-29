"""
UI Pages Package
================
University of Hail — Automated Exam Scheduling System
"""

from app.ui.pages.courses import render_courses_page
from app.ui.pages.dashboard import render_dashboard_page
from app.ui.pages.login import render_login_page
from app.ui.pages.proctor_availability import render_proctor_availability_page
from app.ui.pages.proctors import render_proctors_page
from app.ui.pages.rooms import render_rooms_page
from app.ui.pages.schedule_generation import render_schedule_generation_page
from app.ui.pages.schedule_history import render_schedule_history_page
from app.ui.pages.time_slots import render_time_slots_page
from app.ui.pages.timetable import render_timetable_page

__all__ = [
    "render_courses_page",
    "render_dashboard_page",
    "render_login_page",
    "render_proctor_availability_page",
    "render_proctors_page",
    "render_rooms_page",
    "render_schedule_generation_page",
    "render_schedule_history_page",
    "render_time_slots_page",
    "render_timetable_page",
]

