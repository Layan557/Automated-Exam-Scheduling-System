"""
UI Layer Package
================
University of Hail — Automated Exam Scheduling System
Week 10 Implementation

Provides Streamlit web interface pages, session state management, and role protection.
"""

from app.ui.session import (
    get_current_user,
    init_session_state,
    is_admin,
    is_assistant,
    is_authenticated,
    login_user,
    logout_user,
)

__all__ = [
    "init_session_state",
    "is_authenticated",
    "get_current_user",
    "is_admin",
    "is_assistant",
    "login_user",
    "logout_user",
]
