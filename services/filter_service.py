"""Filter service for job listings."""

import re
from typing import List, Optional, Dict, Any
from datetime import datetime

from sqlmodel import Session, select, or_, and_, func
from utils.logger import get_logger

from db.models import Job, Platform, JobType, RemoteStatus

logger = get_logger(__name__)


class FilterService:
    """Service for filtering job listings."""

    @staticmethod
    def _parse_salary(salary_str: Optional[str]) -> Optional[float]:
        """
        Parse salary string to extract numeric value.

        Args:
            salary_str: Salary string (e.g., "$100,000 - $150,000", "$50k", "€40,000")

        Returns:
            Average salary as float, or None if cannot parse
        """
        if not salary_str:
            return None

        # Remove currency symbols and common words
        cleaned = re.sub(r'[€$£¥]', '', salary_str.lower())
        cleaned = re.sub(r'[,\s]', '', cleaned)
        cleaned = re.sub(r'(salary|per|year|annum|annual|month|hour)', '', cleaned)

        # Extract numbers
        numbers = re.findall(r'\d+', cleaned)
        if not numbers:
            return None

        # Handle ranges (e.g., "100000-150000" or "100k-150k")
        if len(numbers) >= 2:
            try:
                val1 = float(numbers[0])
                val2 = float(numbers[1])
                # Check for 'k' suffix
                if 'k' in cleaned[:cleaned.find(numbers[0]) + len(numbers[0]) + 5]:
                    val1 *= 1000
                if 'k' in cleaned[cleaned.find(numbers[1]):cleaned.find(numbers[1]) + len(numbers[1]) + 5]:
                    val2 *= 1000
                return (val1 + val2) / 2  # Return average
            except ValueError:
                pass

        # Single number
        try:
            val = float(numbers[0])
            # Check for 'k' suffix
            if 'k' in cleaned[:cleaned.find(numbers[0]) + len(numbers[0]) + 5]:
                val *= 1000
            return val
        except ValueError:
            return None

    @staticmethod
    def build_filter_query(
        session: Session,
        keywords: Optional[str] = None,
        job_title: Optional[str] = None,
        salary_min: Optional[float] = None,
        salary_max: Optional[float] = None,
        location: Optional[str] = None,
        company: Optional[str] = None,
        job_type: Optional[JobType] = None,
        remote_status: Optional[RemoteStatus] = None,
        platforms: Optional[List[Platform]] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> select:
        """
        Build a SQLModel select query with filters applied.

        Args:
            session: Database session
            keywords: Keywords to search in title, description, and company
            job_title: Exact or partial job title match
            salary_min: Minimum salary (numeric)
            salary_max: Maximum salary (numeric)
            location: Location filter (partial match)
            company: Company name filter (partial match)
            job_type: Job type filter
            remote_status: Remote status filter
            platforms: List of platforms to filter by
            date_from: Filter jobs scraped after this date
            date_to: Filter jobs scraped before this date

        Returns:
            SQLModel select statement with filters applied
        """
        statement = select(Job)
        conditions = []

        # Keywords search (searches in title, description, and company)
        if keywords:
            keyword_conditions = []
            keyword_lower = keywords.lower()
            keyword_conditions.append(func.lower(Job.title).contains(keyword_lower))
            keyword_conditions.append(func.lower(Job.description).contains(keyword_lower))
            keyword_conditions.append(func.lower(Job.company).contains(keyword_lower))
            conditions.append(or_(*keyword_conditions))
            logger.debug(f"Applied keywords filter: {keywords}")

        # Job title filter
        if job_title:
            conditions.append(func.lower(Job.title).contains(job_title.lower()))
            logger.debug(f"Applied job title filter: {job_title}")

        # Salary range filter
        if salary_min is not None or salary_max is not None:
            # We need to parse salary strings, so we'll filter in Python
            # For now, we'll add a condition that salary is not None
            # Actual salary filtering will be done in Python after fetching
            conditions.append(Job.salary.isnot(None))
            logger.debug(f"Applied salary range filter: {salary_min} - {salary_max}")

        # Location filter
        if location:
            conditions.append(func.lower(Job.location).contains(location.lower()))
            logger.debug(f"Applied location filter: {location}")

        # Company filter
        if company:
            conditions.append(func.lower(Job.company).contains(company.lower()))
            logger.debug(f"Applied company filter: {company}")

        # Job type filter
        if job_type:
            conditions.append(Job.job_type == job_type)
            logger.debug(f"Applied job type filter: {job_type}")

        # Remote status filter
        if remote_status:
            conditions.append(Job.remote_status == remote_status)
            logger.debug(f"Applied remote status filter: {remote_status}")

        # Platform filter
        if platforms:
            conditions.append(Job.platform.in_(platforms))
            logger.debug(f"Applied platform filter: {platforms}")

        # Date range filters
        if date_from:
            conditions.append(Job.date_scraped >= date_from)
            logger.debug(f"Applied date_from filter: {date_from}")

        if date_to:
            conditions.append(Job.date_scraped <= date_to)
            logger.debug(f"Applied date_to filter: {date_to}")

        # Apply all conditions
        if conditions:
            statement = statement.where(and_(*conditions))

        # Default ordering by date_scraped descending
        statement = statement.order_by(Job.date_scraped.desc())

        return statement

    @staticmethod
    def filter_jobs(
        session: Session,
        keywords: Optional[str] = None,
        job_title: Optional[str] = None,
        salary_min: Optional[float] = None,
        salary_max: Optional[float] = None,
        salary_min_str: Optional[str] = None,
        salary_max_str: Optional[str] = None,
        location: Optional[str] = None,
        company: Optional[str] = None,
        job_type: Optional[JobType] = None,
        remote_status: Optional[RemoteStatus] = None,
        platforms: Optional[List[Platform]] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[Job]:
        """
        Filter jobs based on various criteria.

        Args:
            session: Database session
            keywords: Keywords to search in title, description, and company
            job_title: Exact or partial job title match
            salary_min: Minimum salary (numeric)
            salary_max: Maximum salary (numeric)
            salary_min_str: Minimum salary (string, will be parsed)
            salary_max_str: Maximum salary (string, will be parsed)
            location: Location filter (partial match)
            company: Company name filter (partial match)
            job_type: Job type filter
            remote_status: Remote status filter
            platforms: List of platforms to filter by
            date_from: Filter jobs scraped after this date
            date_to: Filter jobs scraped before this date
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of filtered Job objects
        """
        # Parse salary strings if provided
        if salary_min_str and salary_min is None:
            salary_min = FilterService._parse_salary(salary_min_str)
        if salary_max_str and salary_max is None:
            salary_max = FilterService._parse_salary(salary_max_str)

        # Build base query
        statement = FilterService.build_filter_query(
            session=session,
            keywords=keywords,
            job_title=job_title,
            salary_min=salary_min,
            salary_max=salary_max,
            location=location,
            company=company,
            job_type=job_type,
            remote_status=remote_status,
            platforms=platforms,
            date_from=date_from,
            date_to=date_to,
        )

        # Apply pagination
        if offset:
            statement = statement.offset(offset)
        if limit:
            statement = statement.limit(limit)

        # Execute query
        jobs = list(session.exec(statement).all())

        # Apply salary filtering in Python (since salary is stored as string)
        if salary_min is not None or salary_max is not None:
            filtered_jobs = []
            for job in jobs:
                if not job.salary:
                    continue
                parsed_salary = FilterService._parse_salary(job.salary)
                if parsed_salary is None:
                    continue
                if salary_min is not None and parsed_salary < salary_min:
                    continue
                if salary_max is not None and parsed_salary > salary_max:
                    continue
                filtered_jobs.append(job)
            jobs = filtered_jobs

        logger.info(f"Filtered jobs: {len(jobs)} results")
        return jobs

    @staticmethod
    def count_filtered_jobs(
        session: Session,
        keywords: Optional[str] = None,
        job_title: Optional[str] = None,
        salary_min: Optional[float] = None,
        salary_max: Optional[float] = None,
        salary_min_str: Optional[str] = None,
        salary_max_str: Optional[str] = None,
        location: Optional[str] = None,
        company: Optional[str] = None,
        job_type: Optional[JobType] = None,
        remote_status: Optional[RemoteStatus] = None,
        platforms: Optional[List[Platform]] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> int:
        """
        Count jobs matching the filter criteria.

        Args:
            session: Database session
            keywords: Keywords to search in title, description, and company
            job_title: Exact or partial job title match
            salary_min: Minimum salary (numeric)
            salary_max: Maximum salary (numeric)
            salary_min_str: Minimum salary (string, will be parsed)
            salary_max_str: Maximum salary (string, will be parsed)
            location: Location filter (partial match)
            company: Company name filter (partial match)
            job_type: Job type filter
            remote_status: Remote status filter
            platforms: List of platforms to filter by
            date_from: Filter jobs scraped after this date
            date_to: Filter jobs scraped before this date

        Returns:
            Number of jobs matching the criteria
        """
        jobs = FilterService.filter_jobs(
            session=session,
            keywords=keywords,
            job_title=job_title,
            salary_min=salary_min,
            salary_max=salary_max,
            salary_min_str=salary_min_str,
            salary_max_str=salary_max_str,
            location=location,
            company=company,
            job_type=job_type,
            remote_status=remote_status,
            platforms=platforms,
            date_from=date_from,
            date_to=date_to,
        )
        return len(jobs)

    @staticmethod
    def get_filter_options(session: Session) -> Dict[str, List[Any]]:
        """
        Get available filter options from the database.

        This can be used to populate filter dropdowns in the UI.

        Args:
            session: Database session

        Returns:
            Dictionary with available filter options
        """
        options = {
            'platforms': [],
            'job_types': [],
            'remote_statuses': [],
            'companies': [],
            'locations': [],
        }

        # Get unique platforms
        statement = select(Job.platform).distinct()
        options['platforms'] = [p for p in session.exec(statement).all() if p]

        # Get unique job types
        statement = select(Job.job_type).distinct()
        options['job_types'] = [jt for jt in session.exec(statement).all() if jt]

        # Get unique remote statuses
        statement = select(Job.remote_status).distinct()
        options['remote_statuses'] = [rs for rs in session.exec(statement).all() if rs]

        # Get unique companies (limit to top 100)
        statement = select(Job.company).distinct().limit(100)
        options['companies'] = sorted([c for c in session.exec(statement).all() if c])

        # Get unique locations (limit to top 100)
        statement = select(Job.location).distinct().limit(100)
        options['locations'] = sorted([l for l in session.exec(statement).all() if l])

        return options

