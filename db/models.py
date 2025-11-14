"""Database models for job listings."""

from datetime import datetime
from enum import Enum
from typing import Optional

from sqlmodel import Field, SQLModel, Column, Text, Index


class Platform(str, Enum):
    """Job platform enumeration."""

    LINKEDIN = "linkedin"
    INDEED = "indeed"
    UPWORK = "upwork"
    FIVERR = "fiverr"
    REMOTEOK = "remoteok"
    CUSTOM = "custom"


class JobType(str, Enum):
    """Job type enumeration."""

    FULL_TIME = "full-time"
    PART_TIME = "part-time"
    INTERNSHIP = "internship"
    CONTRACT = "contract"
    TEMPORARY = "temporary"
    OTHER = "other"


class RemoteStatus(str, Enum):
    """Remote work status enumeration."""

    REMOTE = "remote"
    ONSITE = "onsite"
    HYBRID = "hybrid"
    UNKNOWN = "unknown"


class Job(SQLModel, table=True):
    """
    Job listing model.

    Represents a job posting scraped from various platforms.
    """

    __tablename__ = "jobs"
    __table_args__ = (
        Index("idx_platform", "platform"),
        Index("idx_company", "company"),
        Index("idx_date_scraped", "date_scraped"),
        Index("idx_url", "url"),  # For duplicate detection
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = Field(max_length=500, index=True)
    company: str = Field(max_length=200, index=True)
    platform: Platform = Field(index=True)
    url: str = Field(max_length=1000, index=True)
    salary: Optional[str] = Field(default=None, max_length=100)
    location: Optional[str] = Field(default=None, max_length=200)
    job_type: Optional[JobType] = Field(default=None)
    remote_status: Optional[RemoteStatus] = Field(default=None)
    description: Optional[str] = Field(default=None, sa_column=Column(Text))
    date_scraped: datetime = Field(default_factory=datetime.utcnow, index=True)
    date_posted: Optional[datetime] = Field(default=None)

    def __repr__(self) -> str:
        """String representation of the job."""
        return f"<Job(id={self.id}, title='{self.title}', company='{self.company}', platform='{self.platform}')>"

