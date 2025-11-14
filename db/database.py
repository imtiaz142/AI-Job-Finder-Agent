"""Database connection and initialization logic."""

from typing import Generator

from sqlalchemy import text
from sqlmodel import SQLModel, create_engine, Session
from utils.config import get_settings
from utils.logger import get_logger

from db.models import Job

# Get settings and logger
settings = get_settings()
logger = get_logger(__name__)

# Global engine instance
_engine = None


def get_engine():
    """
    Get or create the database engine.

    Returns:
        SQLAlchemy engine instance
    """
    global _engine
    if _engine is None:
        database_url = settings.get_database_url()
        logger.info(f"Creating database engine with URL: {database_url}")
        _engine = create_engine(
            database_url,
            echo=False,  # Set to True for SQL query logging
            connect_args={"check_same_thread": False} if "sqlite" in database_url else {},
        )
    return _engine


def init_db() -> None:
    """
    Initialize the database by creating all tables.

    This function should be called once at application startup.
    """
    engine = get_engine()
    logger.info("Initializing database tables...")
    SQLModel.metadata.create_all(engine)
    logger.info("Database tables created successfully.")


def get_session() -> Generator[Session, None, None]:
    """
    Get a database session.

    This is a generator function that should be used as a context manager
    or with dependency injection (e.g., in FastAPI).

    Yields:
        Database session
    """
    engine = get_engine()
    with Session(engine) as session:
        yield session


def close_db() -> None:
    """
    Close the database engine connection.

    This should be called when the application is shutting down.
    """
    global _engine
    if _engine is not None:
        logger.info("Closing database engine...")
        _engine.dispose()
        _engine = None
        logger.info("Database engine closed.")


def reset_db() -> None:
    """
    Reset the database by dropping and recreating all tables.

    WARNING: This will delete all data in the database!
    """
    engine = get_engine()
    logger.warning("Resetting database - all data will be lost!")
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    logger.info("Database reset completed.")


def check_db_connection() -> bool:
    """
    Check if the database connection is working.

    Returns:
        True if connection is successful, False otherwise
    """
    try:
        engine = get_engine()
        with Session(engine) as session:
            # Try a simple query
            session.exec(text("SELECT 1"))
        logger.info("Database connection check successful.")
        return True
    except Exception as e:
        logger.error(f"Database connection check failed: {e}")
        return False

