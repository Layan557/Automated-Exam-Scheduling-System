"""
Application Logging Module
==========================
Configures clean, structured logging across all system components.
Avoids noisy data dumps while ensuring visibility for system events:
- Dataset transformations
- Database connectivity attempts
- Solver lifecycle and solution metrics
- Unexpected errors and boundary violations
"""

import logging
import sys
from typing import Optional


_LOG_FORMAT = "%(asctime)s [%(levelname)s] [%(name)s]: %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logging(level_name: Optional[str] = None) -> None:
    """
    Configures root logger with clean console formatting.
    Ensures idempotency by clearing existing handlers if already configured.
    """
    if level_name is None:
        level_name = "INFO"

    numeric_level = getattr(logging, level_name.upper(), logging.INFO)
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    # Avoid duplicate handlers on multiple setup calls
    if not root_logger.handlers:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(numeric_level)
        formatter = logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)
    else:
        for handler in root_logger.handlers:
            handler.setLevel(numeric_level)


def get_logger(name: str) -> logging.Logger:
    """Returns a named logger configured with application formatting."""
    return logging.getLogger(name)
