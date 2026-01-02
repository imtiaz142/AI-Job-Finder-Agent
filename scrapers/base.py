"""Base scraper abstract class defining common interface for all scrapers."""

import time
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from datetime import datetime

from utils.config import get_settings
from utils.logger import get_logger
from db.models import Job, Platform, JobType, RemoteStatus

# Get settings and logger
settings = get_settings()
logger = get_logger(__name__)


class ScraperError(Exception):
    """Base exception for scraper-related errors."""

    pass


class RateLimitError(ScraperError):
    """Exception raised when rate limit is exceeded."""

    pass


class ScrapingError(ScraperError):
    """Exception raised when scraping fails."""

    pass


class BaseScraper(ABC):
    """
    Abstract base class for all job scrapers.

    This class defines the common interface and provides shared functionality
    like error handling, rate limiting, and retry logic.
    """

    def __init__(self, platform: Platform):
        """
        Initialize the scraper.

        Args:
            platform: The platform this scraper handles
        """
        self.platform = platform
        self.settings = get_settings()
        self.logger = get_logger(f"{__name__}.{platform.value}")
        self.last_request_time: Optional[float] = None

    @property
    @abstractmethod
    def name(self) -> str:
        """
        Get the name of the scraper.

        Returns:
            Scraper name
        """
        pass

    @abstractmethod
    def search(
        self,
        query: Optional[str] = None,
        location: Optional[str] = None,
        max_results: Optional[int] = None,
        **kwargs: Any,
    ) -> List[Job]:
        """
        Search for jobs on the platform.

        Args:
            query: Search query (keywords, job title, etc.)
            location: Optional location filter
            max_results: Maximum number of results to return
            **kwargs: Additional platform-specific parameters

        Returns:
            List of Job objects

        Raises:
            ScrapingError: If scraping fails
            RateLimitError: If rate limit is exceeded
        """
        pass

    def _apply_rate_limit(self) -> None:
        """
        Apply rate limiting between requests.

        Ensures a minimum delay between requests to avoid being blocked.
        """
        if self.last_request_time is not None:
            elapsed = time.time() - self.last_request_time
            min_delay = self.settings.scraping_rate_limit_delay
            if elapsed < min_delay:
                sleep_time = min_delay - elapsed
                self.logger.debug(f"Rate limiting: sleeping for {sleep_time:.2f} seconds")
                time.sleep(sleep_time)

        self.last_request_time = time.time()

    def _retry_with_backoff(
        self,
        func,
        *args,
        max_attempts: Optional[int] = None,
        initial_delay: Optional[int] = None,
        **kwargs,
    ) -> Any:
        """
        Execute a function with exponential backoff retry logic.

        Args:
            func: Function to execute
            *args: Positional arguments for the function
            max_attempts: Maximum number of retry attempts (default: from settings)
            initial_delay: Initial delay in seconds (default: from settings)
            **kwargs: Keyword arguments for the function

        Returns:
            Function result

        Raises:
            ScrapingError: If all retry attempts fail
        """
        max_attempts = max_attempts or self.settings.scraping_retry_attempts
        initial_delay = initial_delay or self.settings.scraping_retry_delay

        last_exception = None
        for attempt in range(1, max_attempts + 1):
            try:
                return func(*args, **kwargs)
            except RateLimitError as e:
                # For rate limits, wait longer before retrying
                wait_time = initial_delay * (2 ** (attempt - 1))
                self.logger.warning(
                    f"Rate limit hit (attempt {attempt}/{max_attempts}). "
                    f"Waiting {wait_time} seconds before retry..."
                )
                time.sleep(wait_time)
                last_exception = e
            except (ScrapingError, Exception) as e:
                if attempt < max_attempts:
                    wait_time = initial_delay * (2 ** (attempt - 1))
                    self.logger.warning(
                        f"Scraping failed (attempt {attempt}/{max_attempts}): {e}. "
                        f"Retrying in {wait_time} seconds..."
                    )
                    time.sleep(wait_time)
                    last_exception = e
                else:
                    self.logger.error(f"Scraping failed after {max_attempts} attempts: {e}")
                    raise ScrapingError(f"Failed to scrape {self.name} after {max_attempts} attempts: {e}") from e

        # If we exhausted all attempts
        if last_exception:
            raise ScrapingError(
                f"Failed to scrape {self.name} after {max_attempts} attempts"
            ) from last_exception

    def _create_job(
        self,
        title: str,
        company: str,
        url: str,
        platform: Optional[Platform] = None,
        salary: Optional[str] = None,
        location: Optional[str] = None,
        job_type: Optional[JobType] = None,
        remote_status: Optional[RemoteStatus] = None,
        description: Optional[str] = None,
        date_posted: Optional[datetime] = None,
    ) -> Job:
        """
        Create a Job object from scraped data.

        Args:
            title: Job title
            company: Company name
            url: Job posting URL
            platform: Platform (default: self.platform)
            salary: Salary information
            location: Job location
            job_type: Type of job
            remote_status: Remote work status
            description: Job description
            date_posted: Date the job was posted

        Returns:
            Job object
        """
        return Job(
            title=title,
            company=company,
            platform=platform or self.platform,
            url=url,
            salary=salary,
            location=location,
            job_type=job_type,
            remote_status=remote_status,
            description=description,
            date_posted=date_posted,
        )

    def _parse_remote_status(self, text: Optional[str]) -> Optional[RemoteStatus]:
        """
        Parse remote status from text.

        Args:
            text: Text containing remote status information

        Returns:
            RemoteStatus enum value or None
        """
        if not text:
            return None

        text_lower = text.lower()
        if "remote" in text_lower and "hybrid" not in text_lower:
            return RemoteStatus.REMOTE
        elif "hybrid" in text_lower:
            return RemoteStatus.HYBRID
        elif "onsite" in text_lower or "on-site" in text_lower or "on site" in text_lower:
            return RemoteStatus.ONSITE
        else:
            return RemoteStatus.UNKNOWN

    def _parse_job_type(self, text: Optional[str]) -> Optional[JobType]:
        """
        Parse job type from text.

        Args:
            text: Text containing job type information

        Returns:
            JobType enum value or None
        """
        if not text:
            return None

        text_lower = text.lower()
        if "full-time" in text_lower or "full time" in text_lower:
            return JobType.FULL_TIME
        elif "part-time" in text_lower or "part time" in text_lower:
            return JobType.PART_TIME
        elif "internship" in text_lower or "intern" in text_lower:
            return JobType.INTERNSHIP
        elif "contract" in text_lower:
            return JobType.CONTRACT
        elif "temporary" in text_lower or "temp" in text_lower:
            return JobType.TEMPORARY
        else:
            return JobType.OTHER

    def __repr__(self) -> str:
        """String representation of the scraper."""
        return f"<{self.__class__.__name__}(platform={self.platform.value})>"

