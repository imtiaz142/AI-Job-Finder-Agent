"""Centralized logging setup and utilities."""

import logging
import sys
from pathlib import Path
from typing import Optional

from utils.config import get_settings

# Get settings
settings = get_settings()


def setup_logger(
    name: str = "job_finder",
    log_level: Optional[str] = None,
    log_file: Optional[Path] = None,
) -> logging.Logger:
    """
    Set up and configure a logger with console and optional file handlers.

    Args:
        name: Logger name (default: "job_finder")
        log_level: Logging level (default: from settings)
        log_file: Optional log file path (default: from settings)

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, log_level or settings.log_level, logging.INFO))

    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()

    # Create formatter
    formatter = logging.Formatter(
        fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler (if log file is configured)
    log_file_path = log_file or settings.get_log_file_path()
    if log_file_path:
        # Ensure log directory exists
        log_file_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.FileHandler(log_file_path, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    # Prevent propagation to root logger
    logger.propagate = False

    return logger


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    Get a logger instance. If the logger doesn't exist, it will be created.

    Args:
        name: Logger name (default: "job_finder")

    Returns:
        Logger instance
    """
    logger_name = name or "job_finder"
    logger = logging.getLogger(logger_name)

    # If logger has no handlers, set it up
    if not logger.handlers:
        logger = setup_logger(logger_name)

    return logger


# Create default logger instance
default_logger = setup_logger()

