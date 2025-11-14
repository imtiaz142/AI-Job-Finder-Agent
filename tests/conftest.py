"""Pytest configuration and fixtures for testing."""

import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Generator

import pytest
from sqlmodel import SQLModel, Session, create_engine

from db.models import Job, Platform, JobType, RemoteStatus


@pytest.fixture(scope="session")
def test_database_url() -> str:
    """
    Create a temporary test database URL.

    Returns:
        SQLite database URL for testing
    """
    # Create a temporary file for the test database
    temp_db = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
    temp_db.close()
    db_path = Path(temp_db.name)
    
    # Return SQLite URL
    yield f"sqlite:///{db_path.absolute()}"
    
    # Cleanup: remove the temporary database file
    if db_path.exists():
        db_path.unlink()


@pytest.fixture(scope="session")
def test_engine(test_database_url: str):
    """
    Create a test database engine.

    Args:
        test_database_url: Test database URL fixture

    Yields:
        SQLAlchemy engine instance
    """
    engine = create_engine(
        test_database_url,
        echo=False,
        connect_args={"check_same_thread": False},
    )
    
    # Create all tables
    SQLModel.metadata.create_all(engine)
    
    yield engine
    
    # Cleanup: drop all tables and close engine
    SQLModel.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def db_session(test_engine) -> Generator[Session, None, None]:
    """
    Create a database session for testing.

    This fixture creates a new session for each test and rolls back
    all changes after the test completes.

    Args:
        test_engine: Test database engine fixture

    Yields:
        Database session
    """
    connection = test_engine.connect()
    transaction = connection.begin()
    session = Session(connection)
    
    yield session
    
    # Rollback transaction and close session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def sample_job_data() -> dict:
    """
    Sample job data for testing.

    Returns:
        Dictionary with sample job data
    """
    return {
        "title": "Senior Python Developer",
        "company": "Tech Corp",
        "platform": Platform.LINKEDIN,
        "url": "https://linkedin.com/jobs/12345",
        "salary": "$100,000 - $150,000",
        "location": "San Francisco, CA",
        "job_type": JobType.FULL_TIME,
        "remote_status": RemoteStatus.REMOTE,
        "description": "We are looking for an experienced Python developer...",
        "date_posted": datetime(2024, 1, 15, 10, 0, 0),
    }


@pytest.fixture
def sample_job(db_session: Session, sample_job_data: dict) -> Job:
    """
    Create a sample job in the database.

    Args:
        db_session: Database session fixture
        sample_job_data: Sample job data fixture

    Returns:
        Job instance saved in the database
    """
    job = Job(**sample_job_data)
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return job


@pytest.fixture
def multiple_jobs(db_session: Session) -> list[Job]:
    """
    Create multiple sample jobs in the database.

    Args:
        db_session: Database session fixture

    Returns:
        List of Job instances
    """
    jobs_data = [
        {
            "title": "Python Developer",
            "company": "Company A",
            "platform": Platform.LINKEDIN,
            "url": "https://linkedin.com/jobs/1",
            "salary": "$80,000 - $100,000",
            "location": "New York, NY",
            "job_type": JobType.FULL_TIME,
            "remote_status": RemoteStatus.HYBRID,
            "description": "Python developer position",
        },
        {
            "title": "Full Stack Developer",
            "company": "Company B",
            "platform": Platform.INDEED,
            "url": "https://indeed.com/jobs/2",
            "salary": "$90,000 - $120,000",
            "location": "Remote",
            "job_type": JobType.FULL_TIME,
            "remote_status": RemoteStatus.REMOTE,
            "description": "Full stack developer position",
        },
        {
            "title": "Data Scientist Intern",
            "company": "Company C",
            "platform": Platform.UPWORK,
            "url": "https://upwork.com/jobs/3",
            "salary": None,
            "location": "Boston, MA",
            "job_type": JobType.INTERNSHIP,
            "remote_status": RemoteStatus.ONSITE,
            "description": "Data science internship",
        },
    ]
    
    jobs = [Job(**data) for data in jobs_data]
    for job in jobs:
        db_session.add(job)
    db_session.commit()
    
    for job in jobs:
        db_session.refresh(job)
    
    return jobs


@pytest.fixture
def mock_openai_api_key(monkeypatch):
    """
    Mock OpenAI API key for testing.

    Args:
        monkeypatch: Pytest monkeypatch fixture
    """
    monkeypatch.setenv("OPENAI_API_KEY", "test-api-key-12345")


@pytest.fixture
def mock_settings(monkeypatch):
    """
    Mock application settings for testing.

    Args:
        monkeypatch: Pytest monkeypatch fixture
    """
    # Override settings to use test values
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./test_jobs.db")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("OPENAI_API_KEY", "test-api-key")
    monkeypatch.setenv("SCRAPING_TIMEOUT", "10")
    monkeypatch.setenv("SCRAPING_RETRY_ATTEMPTS", "1")


@pytest.fixture
def temp_file() -> Generator[Path, None, None]:
    """
    Create a temporary file for testing.

    Yields:
        Path to temporary file
    """
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".txt")
    temp_file.close()
    file_path = Path(temp_file.name)
    
    yield file_path
    
    # Cleanup
    if file_path.exists():
        file_path.unlink()


@pytest.fixture
def temp_dir() -> Generator[Path, None, None]:
    """
    Create a temporary directory for testing.

    Yields:
        Path to temporary directory
    """
    temp_dir = tempfile.mkdtemp()
    dir_path = Path(temp_dir)
    
    yield dir_path
    
    # Cleanup
    if dir_path.exists():
        import shutil
        shutil.rmtree(dir_path)

