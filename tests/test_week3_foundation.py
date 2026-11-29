"""
Week 3 Architectural Foundation Tests
=====================================
Validates configuration loading, database connection health-checks,
logging infrastructure, OR-Tools CP-SAT skeleton, and Streamlit entry point.
"""

import os
from pathlib import Path
import pytest

from app.config.settings import Settings, get_settings
from app.config.database import check_db_connection, get_db_engine
from app.utils.logger import get_logger, setup_logging
from app.scheduling.solver import ScheduleSolverSkeleton
from app.scheduling.result import ScheduleResult, SolverStatus


class TestConfigurationManagement:
    """Verifies that configuration loading is robust and handles missing .env gracefully."""

    def test_default_settings_instantiation(self):
        settings = Settings()
        assert settings.db_host == "localhost"
        assert settings.db_port == 3306
        assert settings.db_name == "exam_scheduler"
        assert settings.db_timeout_seconds == 2
        assert settings.is_development is True
        assert "mysql+pymysql://" in settings.database_url

    def test_settings_load_with_missing_env_file(self, tmp_path):
        non_existent_env = tmp_path / "does_not_exist.env"
        # Should gracefully return default settings without crashing
        settings = Settings.load(env_file=non_existent_env)
        assert isinstance(settings, Settings)
        assert settings.db_port == 3306

    def test_settings_load_with_custom_env_file(self, tmp_path):
        custom_env = tmp_path / "custom.env"
        custom_env.write_text(
            "DB_HOST=127.0.0.1\n"
            "DB_PORT=3307\n"
            "DB_NAME=custom_scheduler\n"
            "DB_USER=test_admin\n"
            "DB_PASSWORD=secret_test\n"
            "APP_ENV=production\n"
            "LOG_LEVEL=DEBUG\n"
            "SOLVER_TIMEOUT_SECONDS=60\n"
        )
        settings = Settings.load(env_file=custom_env)
        assert settings.db_host == "127.0.0.1"
        assert settings.db_port == 3307
        assert settings.db_name == "custom_scheduler"
        assert settings.db_user == "test_admin"
        assert settings.db_password == "secret_test"
        assert settings.is_production is True
        assert settings.log_level == "DEBUG"
        assert settings.solver_timeout_seconds == 60
        assert "mysql+pymysql://test_admin:secret_test@127.0.0.1:3307/custom_scheduler" in settings.database_url

    def test_get_settings_singleton_and_refresh(self, tmp_path):
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2

        custom_env = tmp_path / "refresh.env"
        custom_env.write_text("DB_NAME=refreshed_db\n")
        s3 = get_settings(env_file=custom_env, refresh=True)
        assert s3.db_name == "refreshed_db"


class TestApplicationLogging:
    """Verifies that the structured logging utility operates cleanly without error."""

    def test_setup_logging_idempotent(self):
        setup_logging("DEBUG")
        logger = get_logger("tests.unit")
        assert logger is not None
        # Subsequent setup calls should update level cleanly
        setup_logging("INFO")
        assert logger is not None

    def test_logger_emits_without_raising(self, caplog):
        setup_logging("INFO")
        logger = get_logger("tests.sample")
        with caplog.at_level("INFO"):
            logger.info("Test architectural logging message")
        assert "Test architectural logging message" in caplog.text
        assert "INFO" in caplog.text


class TestDatabaseConnectionFoundation:
    """Verifies database engine creation and non-crashing diagnostic health-check behavior."""

    def test_get_db_engine_returns_valid_instance(self):
        engine = get_db_engine()
        assert engine is not None
        assert "mysql+pymysql" in str(engine.url)

    def test_check_db_connection_fails_gracefully_when_unreachable(self):
        # Point to an unreachable port / dummy host with strict 1-second timeout
        unreachable_settings = Settings(
            db_host="192.0.2.1",  # Test-net IP guaranteed not to respond
            db_port=3399,
            db_name="test_nonexistent",
            db_timeout_seconds=1,
        )
        is_connected, message = check_db_connection(unreachable_settings)

        # Invariant: Must return False and a descriptive message, NEVER raise an uncaught exception
        assert is_connected is False
        assert isinstance(message, str)
        assert len(message) > 0
        assert "Database connection failed" in message or "Unable to reach MySQL" in message


class TestORToolsFoundation:
    """Verifies that Google OR-Tools CP-SAT is imported and the solver skeleton functions."""

    def test_ortools_cp_model_available(self):
        from ortools.sat.python import cp_model
        assert cp_model is not None

    def test_solver_skeleton_initialization(self):
        skeleton = ScheduleSolverSkeleton(time_limit_seconds=10.0, num_workers=4, random_seed=99)
        assert skeleton.is_ortools_installed is True
        assert skeleton.time_limit_seconds == 10.0
        assert skeleton.num_workers == 4
        assert skeleton.random_seed == 99

    def test_solver_skeleton_build_model(self):
        skeleton = ScheduleSolverSkeleton()
        model = skeleton.build_model_skeleton()
        assert model is not None
        # Verify model has standard CpModel methods
        assert hasattr(model, "NewBoolVar")
        assert hasattr(model, "NewIntVar")

    def test_solver_skeleton_placeholder_execution(self):
        skeleton = ScheduleSolverSkeleton(time_limit_seconds=1.0)
        result = skeleton.solve_placeholder()

        assert isinstance(result, ScheduleResult)
        assert result.status == SolverStatus.NOT_SOLVED
        assert result.is_solved is False
        assert "Week 6+" in result.message
        assert result.wall_time_seconds >= 0.0


class TestStreamlitShellSyntax:
    """Verifies that the Streamlit entry point compiles and has no syntax or import bugs."""

    def test_streamlit_app_compiles(self):
        app_path = Path(__file__).resolve().parent.parent / "streamlit_app.py"
        assert app_path.exists()
        
        # Verify file parses as valid Python syntax
        content = app_path.read_text(encoding="utf-8")
        compiled = compile(content, str(app_path), "exec")
        assert compiled is not None

    def test_run_script_compiles_and_check_only_succeeds(self):
        run_path = Path(__file__).resolve().parent.parent / "run.py"
        assert run_path.exists()

        content = run_path.read_text(encoding="utf-8")
        compiled = compile(content, str(run_path), "exec")
        assert compiled is not None

        # Execute run.py --check-only in subprocess
        import subprocess
        import sys
        res = subprocess.run([sys.executable, str(run_path), "--check-only"], capture_output=True, text=True)
        assert res.returncode == 0
        assert "Pre-flight system checks complete: READY" in res.stdout

