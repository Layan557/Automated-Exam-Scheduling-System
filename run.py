#!/usr/bin/env python3
"""
Automated Exam Scheduling System — Runner & Environment Validator
==================================================================
University of Hail — College of Computer Science & Software Engineering
Graduation Project (Academic Year 2025–2026)

This script performs complete pre-flight validation before launching the Streamlit app:
1. Verifies Python runtime version (>= 3.10).
2. Checks virtual environment status.
3. Verifies all required dependencies from requirements.txt (auto-installs if requested/missing).
4. Ensures .env configuration file exists (copies from .env.example if missing).
5. Checks canonical dataset availability (runs build_dataset.py if missing).
6. Probes database reachability (non-blocking diagnostic).
7. Launches the interactive Streamlit dashboard (`streamlit_app.py`).

Usage:
    python run.py
    python run.py --check-only    # Only run diagnostics without launching the UI
    python run.py --port 8502     # Forward options to Streamlit
"""

import importlib.util      #التحقق من وجود المكتبات 
import os                  #التعامل مع نظام التشغيل 
from pathlib import Path   # التعامل مع مسارات الملفات والمجلدات
import shutil              # نسخ الملفات
import subprocess          # تشغيل أوامر وبرامج أخرى
import sys                 #الوصول لمعلومات وإعدادات Python

# Configure UTF-8 encoding for Windows terminals
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parent   #الهدف: ضمان أن Python يعرف مكان ملفات المشروع ويقدر يوصل لها.
os.chdir(PROJECT_ROOT)
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def print_header(): #طباعة عنوان المشروع 
    print("=" * 72)
    print("   AUTOMATED EXAM SCHEDULING SYSTEM -- ENVIRONMENT & PRE-FLIGHT CHECK   ")
    print("        University of Hail - College of Computer Science & SE          ")
    print("=" * 72)


def check_python_version() -> bool:     #فحص إصدار Python
    """Verifies that the Python version meets requirements (Python >= 3.10)."""
    major, minor, micro = sys.version_info[:3]
    version_str = f"{major}.{minor}.{micro}"
    print(f"[*] Checking Python version: {version_str}... ", end="")
    if sys.version_info < (3, 10):
        print("FAILED")
        print(f"    [!] Error: Python 3.10 or higher is required (current: {version_str}).")
        return False
    print("OK")
    return True


def check_virtual_environment():    #فحص البيئة الافتراضية
    """Warns if running directly in the system global environment."""
    in_venv = (
        hasattr(sys, "real_prefix")
        or (hasattr(sys, "base_prefix") and sys.base_prefix != sys.prefix)
        or os.environ.get("VIRTUAL_ENV") is not None
    )
    print(f"[*] Checking Virtual Environment... ", end="")
    if in_venv:
        venv_name = os.path.basename(sys.prefix)
        print(f"OK (active: '{venv_name}')")
    else:
        print("NOTICE")
        print("    [!] Warning: You are running in global Python environment.")
        print("        Recommendation: Activate a virtual environment (.venv).")


def check_dependencies(auto_install: bool = True) -> bool:  #فحص المكتبات
    """Verifies that critical dependencies are installed."""
    required_modules = {
        "streamlit": "Streamlit (Web Dashboard)",
        "ortools": "Google OR-Tools (CP-SAT Solver)",
        "sqlalchemy": "SQLAlchemy (ORM & Persistence)",
        "pymysql": "PyMySQL (MySQL Driver)",
        "bcrypt": "Bcrypt (Password Hashing)",
        "pandas": "pandas (Data Processing)",
        "dotenv": "python-dotenv (Configuration)",
        "pytest": "pytest (Automated Testing Framework)",
    }

    print("[*] Checking package dependencies:")
    missing = []
    for mod_name, label in required_modules.items():
        spec = importlib.util.find_spec(mod_name)
        if spec is not None:
            print(f"    - {label:<40} OK")
        else:
            print(f"    - {label:<40} MISSING")
            missing.append(mod_name)

    if missing:
        req_file = PROJECT_ROOT / "requirements.txt"
        print(f"\n[!] Missing {len(missing)} required package(s): {', '.join(missing)}")
        if auto_install and req_file.exists():
            print(f"[*] Attempting to install missing requirements from {req_file.name}...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(req_file)])
                print("[*] Packages successfully installed.")
                return True
            except subprocess.CalledProcessError as e:
                print(f"[!] Failed to install dependencies automatically: {e}")
                print("    Please run: pip install -r requirements.txt")
                return False
        else:
            print("    Please run: pip install -r requirements.txt")
            return False

    return True


def check_environment_file() -> bool:   #فحص ملف الإعدادات
    """Ensures .env exists; copies from .env.example if missing."""
    env_path = PROJECT_ROOT / ".env"
    env_example = PROJECT_ROOT / ".env.example"

    print("[*] Checking configuration file (.env)... ", end="")
    if env_path.exists():
        print("OK")
        return True

    if env_example.exists():
        print("MISSING -> Auto-creating from .env.example... ", end="")
        shutil.copy(env_example, env_path)
        print("OK")
        return True

    print("WARNING (Neither .env nor .env.example found)")
    return True


def check_canonical_datasets() -> bool:     #فحص ملفات البيانات
    """Checks whether processed CSV datasets exist; builds them if missing."""
    processed_dir = PROJECT_ROOT / "data" / "processed"
    supplemental_dir = PROJECT_ROOT / "data" / "supplemental"

    required_files = [
        processed_dir / "exams.csv",
        processed_dir / "rooms.csv",
        processed_dir / "time_slots.csv",
        processed_dir / "students.csv",
        processed_dir / "enrollments.csv",
        supplemental_dir / "proctors.csv",
        supplemental_dir / "academic_levels.csv",
    ]

    print("[*] Checking canonical dataset artifacts... ", end="")
    all_exist = all(f.exists() for f in required_files)
    if all_exist:
        print("OK")
        return True

    print("MISSING")
    build_script = PROJECT_ROOT / "scripts" / "build_dataset.py"
    if build_script.exists():
        print("[*] Dataset artifacts missing. Auto-generating via build_dataset.py...")
        try:
            subprocess.check_call([sys.executable, str(build_script)])
            print("[*] Canonical datasets successfully generated.")
            return True
        except subprocess.CalledProcessError as e:
            print(f"[!] Failed to auto-generate datasets: {e}")
            print("    Please run: python scripts/build_dataset.py manually.")
            return False
    else:
        print(f"[!] Error: Cannot locate dataset generation script at {build_script}")
        return False


def check_database(): #فحص قاعدة البيانات
    """Non-blocking check for database reachability and schema readiness."""
    print("[*] Probing database connectivity... ", end="")
    try:
        from app.config.settings import get_settings
        from app.config.database import check_db_connection, get_db_session
        from sqlalchemy import text

        settings = get_settings()
        connected, msg = check_db_connection(settings)
        sqlite_path = PROJECT_ROOT / "data" / "exam_scheduler.db"

        if connected:
            print(f"ONLINE (MySQL database '{settings.db_name}' at {settings.db_host}:{settings.db_port})")
        elif sqlite_path.exists():
            print(f"ONLINE (Local SQLite database: data/exam_scheduler.db)")
        else:
            print(f"OFFLINE")
            print(f"    Note: {msg}")
            print(f"    Recommendation: Run 'python scripts/init_db.py' to initialize the local database.")
            return

        # Verify entity and admin user presence
        try:
            with get_db_session() as session:
                users_cnt = session.execute(text("SELECT count(*) FROM users")).scalar()
                exams_cnt = session.execute(text("SELECT count(*) FROM exams")).scalar()
                print(f"[*] Verified database state: {exams_cnt} exams, {users_cnt} user account(s).")
                if users_cnt == 0:
                    print("    [!] Warning: No administrative user found. Bootstrapping default admin...")
                    create_admin_script = PROJECT_ROOT / "scripts" / "create_admin.py"
                    if create_admin_script.exists():
                        subprocess.run([
                            sys.executable, str(create_admin_script),
                            "--username", "admin",
                            "--email", "admin@uoh.edu.sa",
                            "--password", "AdminPassword2026!",
                            "--fullname", "Head of Examination Committee",
                        ], check=True)
                        print("    [OK] Default admin user created (admin / AdminPassword2026!)")
        except Exception as query_err:
            print(f"    [!] Database query note: {query_err}")
    except Exception as e:
        print(f"SKIPPED ({e})")


def run_app(extra_args=None):   #تشغيل واجهة النظام
    """Launches the Streamlit application."""
    streamlit_entry = PROJECT_ROOT / "streamlit_app.py"
    if not streamlit_entry.exists():
        print(f"\n[!] Error: Streamlit entry point not found at {streamlit_entry}")
        sys.exit(1)

    print("\n" + "=" * 72)
    print("   ALL PRE-FLIGHT CHECKS PASSED — LAUNCHING STREAMLIT APPLICATION       ")
    print("=" * 72)
    print("Opening dashboard in browser... (Press CTRL+C in this terminal to exit)\n")

    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(streamlit_entry),
        "--server.headless=false",
        "--browser.gatherUsageStats=false",
    ]
    if extra_args:
        cmd.extend(extra_args)

    try:
        subprocess.run(cmd)
    except KeyboardInterrupt:
        print("\n[*] Application terminated by user. Goodbye!")


def main(): #ترتيب تنفيذ الدوال السابقة
    print_header()

    # Parse basic flag
    args = sys.argv[1:]
    check_only = False
    if "--check-only" in args:
        check_only = True
        args.remove("--check-only")

    # 1. Python version
    if not check_python_version():
        sys.exit(1)

    # 2. Virtual environment notice
    check_virtual_environment()

    # 3. Dependencies
    if not check_dependencies(auto_install=True):
        sys.exit(1)

    # 4. Configuration .env
    check_environment_file()

    # 5. Canonical Datasets
    if not check_canonical_datasets() and not check_only:
        sys.exit(1)

    # 6. Database (non-blocking)
    check_database()

    print("[*] Pre-flight system checks complete: READY.")

    # 7. Run App if not --check-only
    if check_only:
        print("\n[+] '--check-only' specified. Exiting without launching Streamlit.")
        sys.exit(0)

    run_app(args)


if __name__ == "__main__":
    main()
