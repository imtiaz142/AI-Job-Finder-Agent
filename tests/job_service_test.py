"""Unit tests for job service."""

import pytest
from datetime import datetime, timedelta

from sqlmodel import Session

from db.models import Job, Platform, JobType, RemoteStatus
from services.job_service import JobService


class TestJobServiceCRUD:
    """Test CRUD operations in JobService."""

    def test_create_job(self, db_session: Session, sample_job_data: dict):
        """Test creating a job."""
        job = Job(**sample_job_data)
        created_job = JobService.create_job(db_session, job)
        
        assert created_job.id is not None
        assert created_job.title == sample_job_data["title"]
        assert created_job.company == sample_job_data["company"]

    def test_get_job_by_id(self, db_session: Session, sample_job: Job):
        """Test getting a job by ID."""
        retrieved_job = JobService.get_job_by_id(db_session, sample_job.id)
        
        assert retrieved_job is not None
        assert retrieved_job.id == sample_job.id
        assert retrieved_job.title == sample_job.title

    def test_get_job_by_id_not_found(self, db_session: Session):
        """Test getting a non-existent job."""
        job = JobService.get_job_by_id(db_session, 99999)
        assert job is None

    def test_get_job_by_url(self, db_session: Session, sample_job: Job):
        """Test getting a job by URL."""
        retrieved_job = JobService.get_job_by_url(db_session, sample_job.url)
        
        assert retrieved_job is not None
        assert retrieved_job.url == sample_job.url

    def test_get_all_jobs(self, db_session: Session, multiple_jobs: list[Job]):
        """Test getting all jobs."""
        jobs = JobService.get_all_jobs(db_session)
        
        assert len(jobs) >= len(multiple_jobs)
        assert all(isinstance(job, Job) for job in jobs)

    def test_get_all_jobs_with_pagination(self, db_session: Session, multiple_jobs: list[Job]):
        """Test getting all jobs with pagination."""
        jobs = JobService.get_all_jobs(db_session, limit=2, offset=0)
        
        assert len(jobs) <= 2

    def test_update_job(self, db_session: Session, sample_job: Job):
        """Test updating a job."""
        updated_job = JobService.update_job(
            db_session,
            sample_job.id,
            title="Updated Title",
            salary="$200,000"
        )
        
        assert updated_job is not None
        assert updated_job.title == "Updated Title"
        assert updated_job.salary == "$200,000"

    def test_update_job_not_found(self, db_session: Session):
        """Test updating a non-existent job."""
        updated_job = JobService.update_job(db_session, 99999, title="New Title")
        assert updated_job is None

    def test_delete_job(self, db_session: Session, sample_job: Job):
        """Test deleting a job."""
        job_id = sample_job.id
        result = JobService.delete_job(db_session, job_id)
        
        assert result is True
        deleted_job = JobService.get_job_by_id(db_session, job_id)
        assert deleted_job is None

    def test_delete_job_not_found(self, db_session: Session):
        """Test deleting a non-existent job."""
        result = JobService.delete_job(db_session, 99999)
        assert result is False

    def test_count_jobs(self, db_session: Session, multiple_jobs: list[Job]):
        """Test counting jobs."""
        count = JobService.count_jobs(db_session)
        assert count >= len(multiple_jobs)

    def test_get_jobs_by_platform(self, db_session: Session, multiple_jobs: list[Job]):
        """Test getting jobs by platform."""
        jobs = JobService.get_jobs_by_platform(db_session, Platform.LINKEDIN)
        assert all(job.platform == Platform.LINKEDIN for job in jobs)

    def test_get_recent_jobs(self, db_session: Session, sample_job: Job):
        """Test getting recent jobs."""
        recent_jobs = JobService.get_recent_jobs(db_session, days=7)
        assert len(recent_jobs) > 0
        assert all(isinstance(job, Job) for job in recent_jobs)


class TestJobServiceValidation:
    """Test job validation."""

    def test_validate_job_valid(self, sample_job_data: dict):
        """Test validating a valid job."""
        job = Job(**sample_job_data)
        is_valid, error = JobService.validate_job(job)
        
        assert is_valid is True
        assert error is None

    def test_validate_job_missing_title(self, sample_job_data: dict):
        """Test validating a job with missing title."""
        sample_job_data["title"] = ""
        job = Job(**sample_job_data)
        is_valid, error = JobService.validate_job(job)
        
        assert is_valid is False
        assert "title" in error.lower()

    def test_validate_job_missing_company(self, sample_job_data: dict):
        """Test validating a job with missing company."""
        sample_job_data["company"] = ""
        job = Job(**sample_job_data)
        is_valid, error = JobService.validate_job(job)
        
        assert is_valid is False
        assert "company" in error.lower()

    def test_validate_job_sets_date_scraped(self, sample_job_data: dict):
        """Test that validation sets date_scraped if missing."""
        sample_job_data.pop("date_scraped", None)
        job = Job(**sample_job_data)
        job.date_scraped = None
        
        is_valid, _ = JobService.validate_job(job)
        assert is_valid is True
        assert job.date_scraped is not None


class TestJobServiceSaving:
    """Test job saving logic."""

    def test_save_scraped_job(self, db_session: Session, sample_job_data: dict):
        """Test saving a scraped job."""
        job = Job(**sample_job_data)
        saved_job = JobService.save_scraped_job(db_session, job)
        
        assert saved_job is not None
        assert saved_job.id is not None

    def test_save_scraped_jobs(self, db_session: Session, sample_job_data: dict):
        """Test saving multiple scraped jobs."""
        jobs = [
            Job(**{**sample_job_data, "url": f"https://example.com/job{i}"})
            for i in range(3)
        ]
        
        stats = JobService.save_scraped_jobs(db_session, jobs)
        
        assert stats['saved'] == 3
        assert stats['errors'] == 0

    def test_save_scraped_jobs_skip_duplicates(self, db_session: Session, sample_job: Job):
        """Test saving jobs with duplicate skipping."""
        duplicate_job = Job(
            title=sample_job.title,
            company=sample_job.company,
            platform=sample_job.platform,
            url=sample_job.url,  # Same URL
            salary="New Salary"
        )
        
        stats = JobService.save_scraped_jobs(db_session, [duplicate_job], skip_duplicates=True)
        
        assert stats['skipped'] == 1
        assert stats['saved'] == 0

    def test_save_scraped_jobs_update_existing(self, db_session: Session, sample_job: Job):
        """Test saving jobs with update existing."""
        updated_job = Job(
            title=sample_job.title,
            company=sample_job.company,
            platform=sample_job.platform,
            url=sample_job.url,  # Same URL
            salary="Updated Salary"
        )
        
        stats = JobService.save_scraped_jobs(db_session, [updated_job], update_existing=True)
        
        assert stats['updated'] == 1
        assert stats['saved'] == 0
        
        # Verify the job was updated
        retrieved = JobService.get_job_by_id(db_session, sample_job.id)
        assert retrieved.salary == "Updated Salary"


class TestJobServiceDuplicates:
    """Test duplicate detection."""

    def test_detect_duplicate_by_url(self, db_session: Session, sample_job: Job):
        """Test detecting duplicate by URL."""
        duplicate = JobService.detect_duplicate_by_url(db_session, sample_job.url)
        
        assert duplicate is not None
        assert duplicate.url == sample_job.url

    def test_detect_duplicate_by_title_company(self, db_session: Session, sample_job: Job):
        """Test detecting duplicate by title and company."""
        duplicates = JobService.detect_duplicate_by_title_company(
            db_session, sample_job.title, sample_job.company
        )
        
        assert len(duplicates) > 0
        assert any(dup.title == sample_job.title and dup.company == sample_job.company 
                  for dup in duplicates)

    def test_get_duplicates_for_job(self, db_session: Session, sample_job: Job):
        """Test getting duplicates for a job."""
        duplicates = JobService.get_duplicates_for_job(db_session, sample_job)
        
        assert isinstance(duplicates, dict)
        assert 'by_url' in duplicates
        assert 'by_title_company' in duplicates

    def test_get_duplicate_statistics(self, db_session: Session, multiple_jobs: list[Job]):
        """Test getting duplicate statistics."""
        stats = JobService.get_duplicate_statistics(db_session)
        
        assert 'total_jobs' in stats
        assert 'unique_urls' in stats
        assert 'duplicate_urls' in stats
        assert stats['total_jobs'] >= len(multiple_jobs)

    def test_find_all_duplicates(self, db_session: Session, sample_job: Job):
        """Test finding all duplicates."""
        # Create a duplicate
        duplicate_job = Job(
            title=sample_job.title,
            company=sample_job.company,
            platform=sample_job.platform,
            url=sample_job.url,  # Same URL
        )
        JobService.create_job(db_session, duplicate_job)
        
        duplicate_groups = JobService.find_all_duplicates(db_session)
        
        assert len(duplicate_groups) > 0
        assert any(group['url'] == sample_job.url for group in duplicate_groups)


class TestJobServiceFiltering:
    """Test filtered job queries."""

    def test_get_filtered_jobs_by_keywords(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering jobs by keywords."""
        jobs = JobService.get_filtered_jobs(
            db_session,
            keywords="Python",
        )
        
        assert all(isinstance(job, Job) for job in jobs)

    def test_get_filtered_jobs_by_location(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering jobs by location."""
        jobs = JobService.get_filtered_jobs(
            db_session,
            location="New York",
        )
        
        assert all(isinstance(job, Job) for job in jobs)

    def test_get_filtered_jobs_by_platform(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering jobs by platform."""
        jobs = JobService.get_filtered_jobs(
            db_session,
            platforms=[Platform.LINKEDIN],
        )
        
        assert all(job.platform == Platform.LINKEDIN for job in jobs)

    def test_search_jobs(self, db_session: Session, multiple_jobs: list[Job]):
        """Test searching jobs."""
        jobs = JobService.search_jobs(db_session, "Python")
        
        assert all(isinstance(job, Job) for job in jobs)

    def test_get_jobs_by_filters(self, db_session: Session, multiple_jobs: list[Job]):
        """Test getting jobs by filters dictionary."""
        filters = {
            'keywords': 'Python',
            'location': 'New York',
            'platforms': [Platform.LINKEDIN],
        }
        
        jobs = JobService.get_jobs_by_filters(db_session, filters)
        
        assert all(isinstance(job, Job) for job in jobs)

    def test_count_filtered_jobs(self, db_session: Session, multiple_jobs: list[Job]):
        """Test counting filtered jobs."""
        count = JobService.count_filtered_jobs(
            db_session,
            keywords="Python",
        )
        
        assert count >= 0

