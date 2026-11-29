"""
Login Screen
============
University of Hail — Automated Exam Scheduling System
Week 10 Implementation

Renders the administrative authentication portal with University of Hail branding,
secure password submission, and uniform invalid credential diagnostics.
"""

import streamlit as st

from app.services.auth_service import AuthService
from app.ui.session import get_ui_db_session, login_user


def render_login_page() -> None:
    """Renders the centered login card and processes credential verification."""
    st.markdown(
        """
        <div style="text-align: center; margin-top: 2rem; margin-bottom: 2rem;">
            <h1 style="font-size: 2.2rem; color: #1E3A8A; margin-bottom: 0.2rem;">
                🎓 Automated Exam Scheduling System
            </h1>
            <h3 style="font-size: 1.1rem; color: #4B5563; font-weight: normal; margin-top: 0;">
                University of Hail — College of Computer Science & Software Engineering
            </h3>
            <p style="color: #6B7280; font-size: 0.95rem;">
                Examination Committee Decision Support & Optimization Platform
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns([1, 1.4, 1])

    with col2:
        with st.container(border=True):
            st.subheader("🔐 Administrative Sign In")
            st.caption("Enter your credentials to access system dashboards and configuration.")

            with st.form("login_form", clear_on_submit=False):
                username = st.text_input("Username", placeholder="e.g. admin or assistant_user").strip()
                password = st.text_input("Password", type="password", placeholder="Enter your password")
                submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)

                if submitted:
                    if not username or not password:
                        st.error("Please enter both username and password.")
                    else:
                        try:
                            with get_ui_db_session() as session:
                                auth_svc = AuthService(session)
                                user = auth_svc.authenticate(username, password)

                                if user:
                                    login_user(user)
                                    st.success(f"Welcome back, {user.full_name}!")
                                    st.rerun()
                                else:
                                    # Generic error to prevent user enumeration
                                    st.error("Invalid username or password. Please try again.")
                        except Exception as exc:
                            st.error(f"Authentication service error: {exc}")

            st.markdown("---")
            with st.expander("ℹ️ Initial Setup & Demo Credentials Help"):
                st.markdown(
                    """
                    **First-time Administrator Setup:**
                    If an administrator account has not been created in the database, initialize it via CLI:
                    ```bash
                    python scripts/create_admin.py --username admin --password AdminPassword2026!
                    ```
                    *Role Permissions:*
                    - **ADMIN**: Full access to create, edit, delete master entities and generate schedules.
                    - **ASSISTANT**: View master records and manage proctor availability matrices.
                    """
                )

