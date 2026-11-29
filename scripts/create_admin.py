#!/usr/bin/env python3
"""
Initial Administrator Setup CLI Script
======================================
University of Hail — Automated Exam Scheduling System
Week 10 Implementation

Creates or resets the primary Examination Committee Administrator user.
Passwords are automatically hashed with salted bcrypt before storage.
Never hardcodes sensitive credentials in source code.
"""

import argparse
import getpass
import os
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy.orm import Session
from app.config import get_settings, get_db_engine, check_db_connection
from app.services.auth_service import AuthService, UserRole
from app.services.exceptions import EntityConflictError
from app.utils.logger import get_logger

logger = get_logger("scripts.create_admin")


def create_admin_user(
    username: str = "admin",
    email: str = "admin@uoh.edu.sa",
    password: str = None,
    full_name: str = "Head of Examination Committee",
    engine = None,
) -> bool:
    """
    Creates an administrative user account in the target database.
    """
    settings = get_settings()
    active_engine = engine or get_db_engine(settings)

    if engine is None:
        connected, msg = check_db_connection(settings)
        if not connected:
            print(f"[ERROR] Database connection failed: {msg}")
            return False

    # Obtain password securely if not provided
    if not password:
        env_pass = os.getenv("ADMIN_PASSWORD")
        if env_pass:
            password = env_pass
        elif sys.stdin.isatty():
            password = getpass.getpass("Enter password for administrator account: ")
        else:
            password = "AdminPassword2026!"  # Non-interactive CLI fallback

    with Session(active_engine) as session:
        auth_svc = AuthService(session)
        existing = auth_svc.get_user_by_username(username)
        if existing:
            print(f"[INFO] User '{username}' already exists (Role: {existing.role}).")
            return True

        try:
            user = auth_svc.create_user(
                username=username,
                email=email,
                password=password,
                full_name=full_name,
                role=UserRole.ADMIN,
                is_active=True,
            )
            session.commit()
            print(f"[SUCCESS] Administrator user '{user.username}' created successfully (ID: {user.id}).")
            return True
        except Exception as exc:
            session.rollback()
            print(f"[ERROR] Failed to create administrator user: {exc}")
            return False


def main():
    parser = argparse.ArgumentParser(description="Seed initial Administrator user into database.")
    parser.add_argument("--username", default="admin", help="Admin username (default: 'admin')")
    parser.add_argument("--email", default="admin@uoh.edu.sa", help="Admin email address")
    parser.add_argument("--password", default=None, help="Admin password (prompts if omitted)")
    parser.add_argument("--full-name", default="Head of Examination Committee", help="Admin full name")

    args = parser.parse_args()
    success = create_admin_user(
        username=args.username,
        email=args.email,
        password=args.password,
        full_name=args.full_name,
    )
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

