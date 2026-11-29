#!/usr/bin/env python3
"""
Database Schema Initialization CLI Utility
==========================================
Creates all relational database tables defined in SQLAlchemy Base.metadata.
Supports --drop flag to cleanly rebuild schema during development.
"""

import argparse
import sys
from pathlib import Path

# Ensure project root is available in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings, check_db_connection, get_db_engine
from app.models import Base
from app.utils.logger import setup_logging, get_logger

logger = get_logger("scripts.init_db")


def init_database(drop_existing: bool = False, engine=None) -> bool:
    """
    Initializes all database tables registered in Base.metadata.
    
    Args:
        drop_existing: If True, drops all existing tables before recreating.
        engine: Optional custom SQLAlchemy engine (useful for testing).
        
    Returns:
        True if schema was created successfully, False otherwise.
    """
    settings = get_settings()
    active_engine = engine or get_db_engine(settings)

    print("=" * 70)
    print(" RELATIONAL DATABASE SCHEMA INITIALIZATION")
    print(" University of Hail — Automated Exam Scheduling System")
    print("=" * 70)
    print(f" Target Database: {settings.db_name} at {settings.db_host}:{settings.db_port}")
    print(f" Registered Tables ({len(Base.metadata.tables)}): {', '.join(sorted(Base.metadata.tables.keys()))}")
    print("-" * 70)

    # First probe connectivity
    if engine is None:
        connected, msg = check_db_connection(settings)
        if not connected:
            print("[ERROR] Cannot initialize database: MySQL server is unreachable.")
            print(f"Diagnosis: {msg}")
            print("\nPlease ensure MySQL is running or configure .env settings.")
            return False

    try:
        if drop_existing:
            print("[INFO] Dropping existing database tables (--drop specified)...")
            Base.metadata.drop_all(bind=active_engine)
            print("[SUCCESS] Existing tables dropped cleanly.")

        print("[INFO] Creating database tables...")
        Base.metadata.create_all(bind=active_engine)
        print("[SUCCESS] All tables created successfully!")
        print("=" * 70)
        return True
    except Exception as exc:
        print(f"[ERROR] Failed to initialize database schema: {exc}")
        logger.exception("Database schema creation failed: %s", exc)
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize Automated Exam Scheduler database schema.")
    parser.add_argument(
        "--drop",
        action="store_true",
        help="Drop all existing tables before recreating schema (destructive).",
    )
    args = parser.parse_args()

    setup_logging("INFO")
    success = init_database(drop_existing=args.drop)
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
