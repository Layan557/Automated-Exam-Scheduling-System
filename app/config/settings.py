"""
Settings Configuration Module
=============================
Loads strongly typed application configuration from environment variables and .env files.
"""

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
 

@dataclass(frozen=True)
class Settings:
    """Strongly typed application configuration settings."""

    # Database
    db_host: str = "localhost"
    db_port: int = 3306
    db_name: str = "exam_scheduler"
    db_user: str = "exam_scheduler"
    db_password: str = ""
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_timeout_seconds: int = 2

    # Application
    app_env: str = "development"
    log_level: str = "INFO"

    # Solver
    solver_timeout_seconds: int = 300
    solver_num_threads: int = 8
    solver_random_seed: int = 42

    @property
    def is_development(self) -> bool:
        return self.app_env.lower() in ("development", "dev")

    @property
    def is_testing(self) -> bool:
        return self.app_env.lower() in ("testing", "test")

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in ("production", "prod")

    @property
    def database_url(self) -> str:
        """Constructs SQLAlchemy connection URL (honoring DATABASE_URL environment override if set)."""
        env_override = os.getenv("DATABASE_URL")
        if env_override:
            return env_override
        user = self.db_user or ""
        password = f":{self.db_password}" if self.db_password else ""
        auth = f"{user}{password}@" if user else ""
        return f"mysql+pymysql://{auth}{self.db_host}:{self.db_port}/{self.db_name}"

    @classmethod
    def load(cls, env_file: Optional[Path] = None) -> "Settings":
        """Loads configuration from an environment file if present, else OS environment."""
        if env_file is not None and env_file.exists():
            load_dotenv(dotenv_path=env_file, override=True)
        else:
            # Default auto-discovery for .env in current or parent working directory
            load_dotenv(override=False)

        def _get_int(key: str, default: int) -> int:
            val = os.getenv(key)
            if val is None or val.strip() == "":
                return default
            try:
                return int(val)
            except ValueError:
                return default

        return cls(
            db_host=os.getenv("DB_HOST", "localhost"),
            db_port=_get_int("DB_PORT", 3306),
            db_name=os.getenv("DB_NAME", "exam_scheduler"),
            db_user=os.getenv("DB_USER", "exam_scheduler"),
            db_password=os.getenv("DB_PASSWORD", ""),
            db_pool_size=_get_int("DB_POOL_SIZE", 5),
            db_max_overflow=_get_int("DB_MAX_OVERFLOW", 10),
            db_timeout_seconds=_get_int("DB_TIMEOUT_SECONDS", 2),
            app_env=os.getenv("APP_ENV", "development"),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
            solver_timeout_seconds=_get_int("SOLVER_TIMEOUT_SECONDS", 300),
            solver_num_threads=_get_int("SOLVER_NUM_THREADS", 8),
            solver_random_seed=_get_int("SOLVER_RANDOM_SEED", 42),
        )


_cached_settings: Optional[Settings] = None


def get_settings(env_file: Optional[Path] = None, refresh: bool = False) -> Settings:
    """Returns singleton cached settings instance unless refresh is True."""
    global _cached_settings
    if _cached_settings is None or refresh:
        _cached_settings = Settings.load(env_file=env_file)
    return _cached_settings
