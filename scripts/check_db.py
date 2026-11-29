#!/usr/bin/env python3
"""
Database Connectivity Diagnostic CLI Utility
============================================
Tests connection to the configured MySQL database instance without crashing.
Reports connection parameters and diagnosis.
"""

import sys
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings, check_db_connection
from app.utils.logger import setup_logging


def main() -> int:
    setup_logging("INFO")
    settings = get_settings()

    print("=" * 70)
    print(" DATABASE CONNECTIVITY DIAGNOSTIC TOOL")
    print(" University of Hail — Automated Exam Scheduling System")
    print("=" * 70)
    print(f" Target Host:     {settings.db_host}:{settings.db_port}")
    print(f" Target Database: {settings.db_name}")
    print(f" Configured User: {settings.db_user}")
    print(f" Connection URL:  {settings.database_url.replace(settings.db_password, '****') if settings.db_password else settings.database_url}")
    print("-" * 70)
    print("Probing connection (timeout: 2s)...")

    is_connected, message = check_db_connection(settings)

    print("-" * 70)
    if is_connected:
        print("[SUCCESS] Database is REACHABLE.")
        print(f"Message:  {message}")
        print("=" * 70)
        return 0
    else:
        print("[DIAGNOSTIC NOTICE] Database is CURRENTLY UNREACHABLE.")
        print(f"Diagnosis: {message}")
        print("\nPossible Causes:")
        print("  1. MySQL service is not running locally.")
        print("  2. Incorrect host, port, user, or password in .env.")
        print("  3. Target database does not exist yet (scheduled for Week 4 setup).")
        print("  4. Network firewall is blocking port 3306.")
        print("=" * 70)
        return 1


if __name__ == "__main__":
    sys.exit(main())
