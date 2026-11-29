"""
Streamlit Session Management and Authentication State
=====================================================
University of Hail — Automated Exam Scheduling System
Week 10 Implementation

Manages user authentication lifecycle, role state, and database session bindings
within the Streamlit session state container.
"""

from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Optional
import streamlit as st
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import check_db_connection, get_db_session, get_settings
from app.services.auth_service import UserDTO, UserRole

_local_sqlite_engine: Optional[Engine] = None
_local_sqlite_factory: Optional[sessionmaker] = None


SESSION_KEY_AUTH = "authenticated"
SESSION_KEY_USER_ID = "user_id"
SESSION_KEY_USERNAME = "username"
SESSION_KEY_FULL_NAME = "full_name"
SESSION_KEY_ROLE = "role"
SESSION_KEY_EMAIL = "email"
SESSION_KEY_NAV = "current_nav_page"


def init_session_state() -> None:
    """Initializes authentication and navigation session state variables if absent."""
    if SESSION_KEY_AUTH not in st.session_state:
        st.session_state[SESSION_KEY_AUTH] = False
    if SESSION_KEY_USER_ID not in st.session_state:
        st.session_state[SESSION_KEY_USER_ID] = None
    if SESSION_KEY_USERNAME not in st.session_state:
        st.session_state[SESSION_KEY_USERNAME] = None
    if SESSION_KEY_FULL_NAME not in st.session_state:
        st.session_state[SESSION_KEY_FULL_NAME] = None
    if SESSION_KEY_ROLE not in st.session_state:
        st.session_state[SESSION_KEY_ROLE] = None
    if SESSION_KEY_EMAIL not in st.session_state:
        st.session_state[SESSION_KEY_EMAIL] = None
    if SESSION_KEY_NAV not in st.session_state:
        st.session_state[SESSION_KEY_NAV] = "Dashboard"


def is_authenticated() -> bool:
    """Checks whether an active, authenticated user session exists."""
    init_session_state()
    return bool(st.session_state.get(SESSION_KEY_AUTH, False))


def get_current_user() -> Optional[UserDTO]:
    """Reconstructs the active UserDTO from session state."""
    if not is_authenticated():
        return None
    return UserDTO(
        id=st.session_state.get(SESSION_KEY_USER_ID, 0),
        username=st.session_state.get(SESSION_KEY_USERNAME, ""),
        email=st.session_state.get(SESSION_KEY_EMAIL, ""),
        full_name=st.session_state.get(SESSION_KEY_FULL_NAME, ""),
        role=st.session_state.get(SESSION_KEY_ROLE, UserRole.ASSISTANT),
        is_active=True,
    )


def is_admin() -> bool:
    """Checks whether the currently logged-in user possesses the ADMIN role."""
    user = get_current_user()
    return user is not None and user.is_admin


def is_assistant() -> bool:
    """Checks whether the currently logged-in user possesses the ASSISTANT role."""
    user = get_current_user()
    return user is not None and user.is_assistant


def login_user(user: UserDTO) -> None:
    """Establishes an authenticated session for the provided UserDTO."""
    st.session_state[SESSION_KEY_AUTH] = True
    st.session_state[SESSION_KEY_USER_ID] = user.id
    st.session_state[SESSION_KEY_USERNAME] = user.username
    st.session_state[SESSION_KEY_FULL_NAME] = user.full_name
    st.session_state[SESSION_KEY_ROLE] = user.role
    st.session_state[SESSION_KEY_EMAIL] = user.email
    st.session_state[SESSION_KEY_NAV] = "Dashboard"


def logout_user() -> None:
    """Terminates the current user session and clears all security state."""
    st.session_state[SESSION_KEY_AUTH] = False
    st.session_state[SESSION_KEY_USER_ID] = None
    st.session_state[SESSION_KEY_USERNAME] = None
    st.session_state[SESSION_KEY_FULL_NAME] = None
    st.session_state[SESSION_KEY_ROLE] = None
    st.session_state[SESSION_KEY_EMAIL] = None
    st.session_state[SESSION_KEY_NAV] = "Dashboard"


@contextmanager
def get_ui_db_session() -> Generator[Session, None, None]:
    """
    Context manager providing a transactional database session for Streamlit UI actions.
    If MySQL is reachable, connects via standard engine.
    If MySQL is offline and local development SQLite database exists, falls back to it.
    Automatically commits on success or rolls back on exception, closing cleanly.
    """
    global _local_sqlite_engine, _local_sqlite_factory

    cfg = get_settings()
    connected, _ = check_db_connection(cfg)

    if connected:
        session = get_db_session()
    else:
        sqlite_file = Path("data/exam_scheduler.db")
        if sqlite_file.exists():
            if _local_sqlite_engine is None:
                _local_sqlite_engine = create_engine(
                    f"sqlite:///{sqlite_file.as_posix()}",
                    connect_args={"check_same_thread": False},
                    future=True,
                )

                @event.listens_for(_local_sqlite_engine, "connect")
                def set_sqlite_pragma(dbapi_connection, connection_record):
                    cursor = dbapi_connection.cursor()
                    cursor.execute("PRAGMA foreign_keys=ON")
                    cursor.close()

                _local_sqlite_factory = sessionmaker(
                    bind=_local_sqlite_engine, autoflush=False, autocommit=False
                )
            session = _local_sqlite_factory()
        else:
            session = get_db_session()

    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

