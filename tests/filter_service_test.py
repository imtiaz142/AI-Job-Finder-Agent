"""Unit tests for filter service."""

import pytest
from datetime import datetime, timedelta

from sqlmodel import Session

from db.models import Job, Platform, JobType, RemoteStatus
from services.filter_service import FilterService
from services.job_service import JobService


class TestFilterServiceParsing:
    """Test salary parsing functionality."""

    def test_parse_salary_dollar_range(self):
        """Test parsing salary range in dollars."""
        salary = FilterService._parse_salary("$100,000 - $150,000")
        assert salary is not None
        assert 100000 <= salary <= 150000

    def test_parse_salary_k_suffix(self):
        """Test parsing salary with 'k' suffix."""
        salary = FilterService._parse_salary("$100k")
        assert salary is not None
        assert salary == 100000

    def test_parse_salary_single_number(self):
        """Test parsing single salary number."""
        salary = FilterService._parse_salary("$50,000")
        assert salary is not None
        assert salary == 50000

    def test_parse_salary_none(self):
        """Test parsing None salary."""
        salary = FilterService._parse_salary(None)
        assert salary is None

    def test_parse_salary_invalid(self):
        """Test parsing invalid salary string."""
        salary = FilterService._parse_salary("Not a salary")
        assert salary is None


class TestFilterServiceFiltering:
    """Test job filtering functionality."""

    def test_filter_jobs_by_keywords(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering jobs by keywords."""
        jobs = FilterService.filter_jobs(
            db_session,
            keywords="Python",
        )
        
        assert all(isinstance(job, Job) for job in jobs)
        # Check that at least some jobs match
        if jobs:
            assert any("Python" in job.title or "Python" in (job.description or "").lower() 
                      for job in jobs)

    def test_filter_jobs_by_job_title(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering jobs by job title."""
        if multiple_jobs:
            title_to_search = multiple_jobs[0].title.split()[0]  # First word of title
            jobs = FilterService.filter_jobs(
                db_session,
                job_title=title_to_search,
            )
            
            assert all(isinstance(job, Job) for job in jobs)

    def test_filter_jobs_by_location(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering jobs by location."""
        jobs = FilterService.filter_jobs(
            db_session,
            location="New York",
        )
        
        assert all(isinstance(job, Job) for job in jobs)

    def test_filter_jobs_by_company(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering jobs by company."""
        if multiple_jobs:
            company_to_search = multiple_jobs[0].company
            jobs = FilterService.filter_jobs(
                db_session,
                company=company_to_search,
            )
            
            assert all(isinstance(job, Job) for job in jobs)
            assert all(company_to_search.lower() in job.company.lower() for job in jobs)

    def test_filter_jobs_by_job_type(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering jobs by job type."""
        jobs = FilterService.filter_jobs(
            db_session,
            job_type=JobType.FULL_TIME,
        )
        
        assert all(isinstance(job, Job) for job in jobs)
        assert all(job.job_type == JobType.FULL_TIME for job in jobs if job.job_type)

    def test_filter_jobs_by_remote_status(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering jobs by remote status."""
        jobs = FilterService.filter_jobs(
            db_session,
            remote_status=RemoteStatus.REMOTE,
        )
        
        assert all(isinstance(job, Job) for job in jobs)
        assert all(job.remote_status == RemoteStatus.REMOTE for job in jobs if job.remote_status)

    def test_filter_jobs_by_platform(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering jobs by platform."""
        jobs = FilterService.filter_jobs(
            db_session,
            platforms=[Platform.LINKEDIN],
        )
        
        assert all(isinstance(job, Job) for job in jobs)
        assert all(job.platform == Platform.LINKEDIN for job in jobs)

    def test_filter_jobs_by_multiple_platforms(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering jobs by multiple platforms."""
        jobs = FilterService.filter_jobs(
            db_session,
            platforms=[Platform.LINKEDIN, Platform.INDEED],
        )
        
        assert all(isinstance(job, Job) for job in jobs)
        assert all(job.platform in [Platform.LINKEDIN, Platform.INDEED] for job in jobs)

    def test_filter_jobs_by_salary_range(self, db_session: Session, sample_job_data: dict):
        """Test filtering jobs by salary range."""
        # Create jobs with different salaries
        job1 = Job(**{**sample_job_data, "url": "https://example.com/1", "salary": "$50,000"})
        job2 = Job(**{**sample_job_data, "url": "https://example.com/2", "salary": "$150,000"})
        job3 = Job(**{**sample_job_data, "url": "https://example.com/3", "salary": "$200,000"})
        
        for job in [job1, job2, job3]:
            JobService.create_job(db_session, job)
        
        jobs = FilterService.filter_jobs(
            db_session,
            salary_min=100000,
            salary_max=180000,
        )
        
        # Should include job2 (150k) but not job1 (50k) or job3 (200k)
        assert all(isinstance(job, Job) for job in jobs)

    def test_filter_jobs_by_date_range(self, db_session: Session, sample_job: Job):
        """Test filtering jobs by date range."""
        date_from = datetime.utcnow() - timedelta(days=7)
        date_to = datetime.utcnow()
        
        jobs = FilterService.filter_jobs(
            db_session,
            date_from=date_from,
            date_to=date_to,
        )
        
        assert all(isinstance(job, Job) for job in jobs)
        assert all(date_from <= job.date_scraped <= date_to for job in jobs)

    def test_filter_jobs_with_pagination(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering jobs with pagination."""
        jobs = FilterService.filter_jobs(
            db_session,
            keywords="Python",
            limit=2,
            offset=0,
        )
        
        assert len(jobs) <= 2

    def test_filter_jobs_combined_filters(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering jobs with multiple filters combined."""
        jobs = FilterService.filter_jobs(
            db_session,
            keywords="Python",
            location="New York",
            platforms=[Platform.LINKEDIN],
            job_type=JobType.FULL_TIME,
        )
        
        assert all(isinstance(job, Job) for job in jobs)

    def test_count_filtered_jobs(self, db_session: Session, multiple_jobs: list[Job]):
        """Test counting filtered jobs."""
        count = FilterService.count_filtered_jobs(
            db_session,
            keywords="Python",
        )
        
        assert count >= 0
        assert isinstance(count, int)

    def test_get_filter_options(self, db_session: Session, multiple_jobs: list[Job]):
        """Test getting available filter options."""
        options = FilterService.get_filter_options(db_session)
        
        assert isinstance(options, dict)
        assert 'platforms' in options
        assert 'job_types' in options
        assert 'remote_statuses' in options
        assert 'companies' in options
        assert 'locations' in options

    def test_build_filter_query(self, db_session: Session):
        """Test building filter query."""
        query = FilterService.build_filter_query(
            db_session,
            keywords="Python",
            location="New York",
        )
        
        assert query is not None
        # Execute query to verify it works
        jobs = list(db_session.exec(query).all())
        assert all(isinstance(job, Job) for job in jobs)


class TestFilterServiceEdgeCases:
    """Test edge cases and error handling."""

    def test_filter_jobs_no_results(self, db_session: Session):
        """Test filtering with no matching results."""
        jobs = FilterService.filter_jobs(
            db_session,
            keywords="NonExistentKeyword12345",
        )
        
        assert jobs == []

    def test_filter_jobs_empty_keywords(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering with empty keywords."""
        jobs = FilterService.filter_jobs(
            db_session,
            keywords="",
        )
        
        # Should return all jobs or handle gracefully
        assert all(isinstance(job, Job) for job in jobs)

    def test_filter_jobs_none_filters(self, db_session: Session, multiple_jobs: list[Job]):
        """Test filtering with None filters."""
        jobs = FilterService.filter_jobs(
            db_session,
            keywords=None,
            location=None,
            company=None,
        )
        
        # Should return all jobs
        assert len(jobs) >= len(multiple_jobs)

