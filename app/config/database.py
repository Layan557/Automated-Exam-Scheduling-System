"""
Database Connection Foundation
==============================
Provides resilient SQLAlchemy 2.0 connection engine and connectivity health-checks.
Decoupled from table schemas, ensuring non-blocking failure reporting when MySQL is offline.
"""

from pathlib import Path
from typing import Optional, Tuple
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker, Session

from app.config.settings import Settings, get_settings
from app.utils.logger import get_logger

logger = get_logger("app.config.database")

_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker] = None


def get_db_engine(settings: Optional[Settings] = None, refresh: bool = False) -> Engine:
    """
    Constructs or returns the cached singleton SQLAlchemy engine.
    Uses connection pooling suitable for desktop and server environments.
    """
    global _engine, _session_factory
    if _engine is None or refresh:
        cfg = settings or get_settings()
        db_url = cfg.database_url
        if "mysql" in db_url:
            connected, _ = check_db_connection(cfg)
            if not connected:
                sqlite_path = Path("data/exam_scheduler.db").resolve()
                if sqlite_path.exists():
                    logger.warning("Primary MySQL offline. Falling back to local SQLite: %s", sqlite_path)
                    db_url = f"sqlite:///{sqlite_path.as_posix()}"

        logger.info("Initializing database engine for %s", db_url)
        if "sqlite" in db_url:
            from sqlalchemy import event
            _engine = create_engine(
                db_url,
                connect_args={"check_same_thread": False},
                future=True,
            )
            @event.listens_for(_engine, "connect")
            def set_sqlite_pragma(dbapi_connection, connection_record):
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()
        else:
            connect_args = {"connect_timeout": cfg.db_timeout_seconds}
            if "mysql" in db_url:
                connect_args["init_command"] = "SET sql_mode=CONCAT_WS(',', @@sql_mode, 'NO_AUTO_VALUE_ON_ZERO')"

            _engine = create_engine(
                db_url,
                pool_size=cfg.db_pool_size,
                max_overflow=cfg.db_max_overflow,
                pool_pre_ping=True,
                connect_args=connect_args,
                future=True,
            )
        _session_factory = sessionmaker(bind=_engine, autoflush=False, autocommit=False)
    return _engine


def get_db_session(engine: Optional[Engine] = None) -> Session:
    """Provides a transactional database session."""
    global _session_factory
    if _session_factory is None:
        get_db_engine()
    return _session_factory()


def check_db_connection(settings: Optional[Settings] = None) -> Tuple[bool, str]:
    """
    Performs a lightweight connectivity health-check against the configured database.
    Does not crash on network or authorization errors; returns a structured status tuple.

    Returns:
        (True, success_message) if connection succeeds.
        (False, diagnostic_error_message) if connection fails.
    """
    cfg = settings or get_settings()
    logger.debug("Checking database connectivity to %s:%d/%s", cfg.db_host, cfg.db_port, cfg.db_name)

    # Use an isolated engine instance with a strict timeout to prevent thread blocking
    test_connect_args = {"check_same_thread": False} if "sqlite" in cfg.database_url else {"connect_timeout": cfg.db_timeout_seconds}
    test_engine = create_engine(
        cfg.database_url,
        pool_pre_ping=False,
        connect_args=test_connect_args,
        future=True,
    )

    try:
        with test_engine.connect() as conn:
            val = conn.execute(text("SELECT 1")).scalar()
            db_label = "SQLite" if "sqlite" in cfg.database_url else f"MySQL database '{cfg.db_name}' at {cfg.db_host}:{cfg.db_port}"
            msg = f"Successfully connected to {db_label} (Probe result: {val})."
            logger.info(msg)
            return True, msg
    except SQLAlchemyError as exc:
        err_type = type(exc).__name__
        msg = (
            f"Database connection failed [{err_type}]: Unable to reach MySQL at "
            f"{cfg.db_host}:{cfg.db_port} for database '{cfg.db_name}'. "
            f"Details: {exc.orig if hasattr(exc, 'orig') else str(exc)}"
        )
        logger.warning(msg)
        return False, msg
    except Exception as exc:  # Catch network/socket errors outside SQLAlchemy hierarchy
        msg = f"Unexpected error while attempting database connection: {str(exc)}"
        logger.error(msg)
        return False, msg
    finally:
        test_engine.dispose()
