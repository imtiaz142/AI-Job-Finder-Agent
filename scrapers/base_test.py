"""Unit tests for base scraper."""

import time
from unittest.mock import Mock, patch, MagicMock

import pytest

from db.models import Platform, Job, JobType, RemoteStatus
from scrapers.base import BaseScraper, ScraperError, RateLimitError, ScrapingError


class ConcreteScraper(BaseScraper):
    """Concrete implementation of BaseScraper for testing."""

    @property
    def name(self) -> str:
        return "Test Scraper"

    def search(self, query: str, location=None, max_results=None, **kwargs):
        """Mock search implementation."""
        return []


class TestBaseScraper:
    """Test cases for BaseScraper."""

    def test_init(self):
        """Test scraper initialization."""
        scraper = ConcreteScraper(Platform.LINKEDIN)
        assert scraper.platform == Platform.LINKEDIN
        assert scraper.last_request_time is None

    def test_name_property(self):
        """Test name property."""
        scraper = ConcreteScraper(Platform.LINKEDIN)
        assert scraper.name == "Test Scraper"

    def test_apply_rate_limit_first_request(self):
        """Test rate limiting on first request (no delay)."""
        scraper = ConcreteScraper(Platform.LINKEDIN)
        start_time = time.time()
        scraper._apply_rate_limit()
        elapsed = time.time() - start_time
        assert elapsed < 0.1  # Should be very fast
        assert scraper.last_request_time is not None

    def test_apply_rate_limit_subsequent_request(self):
        """Test rate limiting on subsequent requests."""
        scraper = ConcreteScraper(Platform.LINKEDIN)
        scraper._apply_rate_limit()
        
        with patch.object(scraper.settings, 'scraping_rate_limit_delay', 0.1):
            start_time = time.time()
            scraper._apply_rate_limit()
            elapsed = time.time() - start_time
            assert elapsed >= 0.09  # Should wait at least close to the delay (allowing for timing precision)

    def test_create_job(self):
        """Test job creation helper method."""
        scraper = ConcreteScraper(Platform.LINKEDIN)
        job = scraper._create_job(
            title="Test Job",
            company="Test Company",
            url="https://example.com/job",
            salary="$100k",
            location="Remote",
            job_type=JobType.FULL_TIME,
            remote_status=RemoteStatus.REMOTE,
            description="Test description",
        )
        
        assert isinstance(job, Job)
        assert job.title == "Test Job"
        assert job.company == "Test Company"
        assert job.url == "https://example.com/job"
        assert job.salary == "$100k"
        assert job.location == "Remote"
        assert job.job_type == JobType.FULL_TIME
        assert job.remote_status == RemoteStatus.REMOTE
        assert job.description == "Test description"
        assert job.platform == Platform.LINKEDIN

    def test_parse_remote_status(self):
        """Test remote status parsing."""
        scraper = ConcreteScraper(Platform.LINKEDIN)
        
        assert scraper._parse_remote_status("Remote work available") == RemoteStatus.REMOTE
        assert scraper._parse_remote_status("Hybrid position") == RemoteStatus.HYBRID
        assert scraper._parse_remote_status("On-site only") == RemoteStatus.ONSITE
        assert scraper._parse_remote_status("Unknown") == RemoteStatus.UNKNOWN
        assert scraper._parse_remote_status(None) is None
        assert scraper._parse_remote_status("") is None

    def test_parse_job_type(self):
        """Test job type parsing."""
        scraper = ConcreteScraper(Platform.LINKEDIN)
        
        assert scraper._parse_job_type("Full-time position") == JobType.FULL_TIME
        assert scraper._parse_job_type("Part-time job") == JobType.PART_TIME
        assert scraper._parse_job_type("Internship opportunity") == JobType.INTERNSHIP
        assert scraper._parse_job_type("Contract work") == JobType.CONTRACT
        assert scraper._parse_job_type("Temporary position") == JobType.TEMPORARY
        assert scraper._parse_job_type("Other type") == JobType.OTHER
        assert scraper._parse_job_type(None) is None
        assert scraper._parse_job_type("") is None

    def test_retry_with_backoff_success(self):
        """Test retry logic with successful function."""
        scraper = ConcreteScraper(Platform.LINKEDIN)
        
        mock_func = Mock(return_value="success")
        result = scraper._retry_with_backoff(mock_func, max_attempts=3)
        
        assert result == "success"
        assert mock_func.call_count == 1

    def test_retry_with_backoff_failure_then_success(self):
        """Test retry logic that succeeds after initial failure."""
        scraper = ConcreteScraper(Platform.LINKEDIN)
        
        mock_func = Mock(side_effect=[ScrapingError("Error"), "success"])
        
        with patch('time.sleep'):  # Mock sleep to speed up test
            result = scraper._retry_with_backoff(mock_func, max_attempts=3, initial_delay=0.01)
        
        assert result == "success"
        assert mock_func.call_count == 2

    def test_retry_with_backoff_rate_limit(self):
        """Test retry logic with rate limit error."""
        scraper = ConcreteScraper(Platform.LINKEDIN)
        
        mock_func = Mock(side_effect=[RateLimitError("Rate limited"), "success"])
        
        with patch('time.sleep'):  # Mock sleep to speed up test
            result = scraper._retry_with_backoff(mock_func, max_attempts=3, initial_delay=0.01)
        
        assert result == "success"
        assert mock_func.call_count == 2

    def test_retry_with_backoff_all_failures(self):
        """Test retry logic when all attempts fail."""
        scraper = ConcreteScraper(Platform.LINKEDIN)
        
        mock_func = Mock(side_effect=ScrapingError("Always fails"))
        
        with patch('time.sleep'):  # Mock sleep to speed up test
            with pytest.raises(ScrapingError):
                scraper._retry_with_backoff(mock_func, max_attempts=3, initial_delay=0.01)
        
        assert mock_func.call_count == 3

    def test_repr(self):
        """Test string representation."""
        scraper = ConcreteScraper(Platform.LINKEDIN)
        repr_str = repr(scraper)
        assert "ConcreteScraper" in repr_str
        assert "linkedin" in repr_str


class TestExceptions:
    """Test custom exceptions."""

    def test_scraper_error(self):
        """Test ScraperError exception."""
        error = ScraperError("Test error")
        assert str(error) == "Test error"
        assert isinstance(error, Exception)

    def test_rate_limit_error(self):
        """Test RateLimitError exception."""
        error = RateLimitError("Rate limited")
        assert str(error) == "Rate limited"
        assert isinstance(error, ScraperError)

    def test_scraping_error(self):
        """Test ScrapingError exception."""
        error = ScrapingError("Scraping failed")
        assert str(error) == "Scraping failed"
        assert isinstance(error, ScraperError)

