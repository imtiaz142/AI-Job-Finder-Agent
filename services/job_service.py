"""Job service with CRUD operations for job listings."""

from typing import List, Optional, Tuple, Dict, Any
from datetime import datetime, timedelta

from sqlmodel import Session, select, or_, and_, func
from utils.logger import get_logger

from db.models import Job, Platform, JobType, RemoteStatus
from db.database import get_session
from services.filter_service import FilterService

logger = get_logger(__name__)


class JobService:
    """Service for managing job listings in the database."""

    @staticmethod
    def create_job(session: Session, job: Job) -> Job:
        """
        Create a new job in the database.

        Args:
            session: Database session
            job: Job object to create

        Returns:
            Created job with ID assigned
        """
        session.add(job)
        session.commit()
        session.refresh(job)
        logger.debug(f"Created job: {job.id} - {job.title} at {job.company}")
        return job

    @staticmethod
    def get_job_by_id(session: Session, job_id: int) -> Optional[Job]:
        """
        Get a job by its ID.

        Args:
            session: Database session
            job_id: Job ID

        Returns:
            Job object or None if not found
        """
        return session.get(Job, job_id)

    @staticmethod
    def get_job_by_url(session: Session, url: str) -> Optional[Job]:
        """
        Get a job by its URL.

        Args:
            session: Database session
            url: Job URL

        Returns:
            Job object or None if not found
        """
        statement = select(Job).where(Job.url == url)
        return session.exec(statement).first()

    @staticmethod
    def get_all_jobs(
        session: Session,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        order_by: Optional[str] = None,
        order_desc: bool = True,
    ) -> List[Job]:
        """
        Get all jobs from the database.

        Args:
            session: Database session
            limit: Maximum number of jobs to return
            offset: Number of jobs to skip
            order_by: Field to order by (default: date_scraped)
            order_desc: If True, order descending; if False, order ascending

        Returns:
            List of Job objects
        """
        statement = select(Job)

        # Order by
        if order_by:
            order_field = getattr(Job, order_by, None)
            if order_field:
                if order_desc:
                    statement = statement.order_by(order_field.desc())
                else:
                    statement = statement.order_by(order_field)
        else:
            # Default: order by date_scraped descending
            if order_desc:
                statement = statement.order_by(Job.date_scraped.desc())
            else:
                statement = statement.order_by(Job.date_scraped)

        # Pagination
        if offset:
            statement = statement.offset(offset)
        if limit:
            statement = statement.limit(limit)

        return list(session.exec(statement).all())

    @staticmethod
    def update_job(session: Session, job_id: int, **kwargs) -> Optional[Job]:
        """
        Update a job in the database.

        Args:
            session: Database session
            job_id: Job ID to update
            **kwargs: Fields to update (e.g., title="New Title", salary="$100k")

        Returns:
            Updated job object or None if not found
        """
        job = session.get(Job, job_id)
        if not job:
            logger.warning(f"Job {job_id} not found for update")
            return None

        # Update fields
        for key, value in kwargs.items():
            if hasattr(job, key):
                setattr(job, key, value)
            else:
                logger.warning(f"Job model does not have field: {key}")

        session.add(job)
        session.commit()
        session.refresh(job)
        logger.debug(f"Updated job: {job.id} - {job.title}")
        return job

    @staticmethod
    def delete_job(session: Session, job_id: int) -> bool:
        """
        Delete a job from the database.

        Args:
            session: Database session
            job_id: Job ID to delete

        Returns:
            True if deleted, False if not found
        """
        job = session.get(Job, job_id)
        if not job:
            logger.warning(f"Job {job_id} not found for deletion")
            return False

        session.delete(job)
        session.commit()
        logger.debug(f"Deleted job: {job_id} - {job.title}")
        return True

    @staticmethod
    def delete_jobs_by_platform(session: Session, platform: Platform) -> int:
        """
        Delete all jobs from a specific platform.

        Args:
            session: Database session
            platform: Platform to delete jobs from

        Returns:
            Number of jobs deleted
        """
        statement = select(Job).where(Job.platform == platform)
        jobs = list(session.exec(statement).all())
        
        for job in jobs:
            session.delete(job)
        
        session.commit()
        count = len(jobs)
        logger.info(f"Deleted {count} jobs from platform {platform.value}")
        return count

    @staticmethod
    def count_jobs(session: Session) -> int:
        """
        Count total number of jobs in the database.

        Args:
            session: Database session

        Returns:
            Total number of jobs
        """
        statement = select(Job)
        return len(list(session.exec(statement).all()))

    @staticmethod
    def count_jobs_by_platform(session: Session, platform: Platform) -> int:
        """
        Count jobs from a specific platform.

        Args:
            session: Database session
            platform: Platform to count jobs from

        Returns:
            Number of jobs from the platform
        """
        statement = select(Job).where(Job.platform == platform)
        return len(list(session.exec(statement).all()))

    @staticmethod
    def get_jobs_by_platform(
        session: Session,
        platform: Platform,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[Job]:
        """
        Get all jobs from a specific platform.

        Args:
            session: Database session
            platform: Platform to filter by
            limit: Maximum number of jobs to return
            offset: Number of jobs to skip

        Returns:
            List of Job objects
        """
        statement = select(Job).where(Job.platform == platform).order_by(Job.date_scraped.desc())

        if offset:
            statement = statement.offset(offset)
        if limit:
            statement = statement.limit(limit)

        return list(session.exec(statement).all())

    @staticmethod
    def get_recent_jobs(
        session: Session,
        days: int = 7,
        limit: Optional[int] = None,
    ) -> List[Job]:
        """
        Get jobs scraped within the last N days.

        Args:
            session: Database session
            days: Number of days to look back
            limit: Maximum number of jobs to return

        Returns:
            List of Job objects
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        statement = (
            select(Job)
            .where(Job.date_scraped >= cutoff_date)
            .order_by(Job.date_scraped.desc())
        )

        if limit:
            statement = statement.limit(limit)

        return list(session.exec(statement).all())

    @staticmethod
    def bulk_create_jobs(session: Session, jobs: List[Job]) -> List[Job]:
        """
        Create multiple jobs in a single transaction.

        Args:
            session: Database session
            jobs: List of Job objects to create

        Returns:
            List of created Job objects with IDs assigned
        """
        for job in jobs:
            session.add(job)
        
        session.commit()
        
        # Refresh all jobs to get their IDs
        for job in jobs:
            session.refresh(job)
        
        logger.info(f"Bulk created {len(jobs)} jobs")
        return jobs

    @staticmethod
    def validate_job(job: Job) -> Tuple[bool, Optional[str]]:
        """
        Validate that a job has all required fields.

        Args:
            job: Job object to validate

        Returns:
            Tuple of (is_valid, error_message)
        """
        if not job.title or not job.title.strip():
            return False, "Job title is required"
        
        if not job.company or not job.company.strip():
            return False, "Company name is required"
        
        if not job.platform:
            return False, "Platform is required"
        
        if not job.url or not job.url.strip():
            return False, "Job URL is required"
        
        # Ensure date_scraped is set
        if not job.date_scraped:
            job.date_scraped = datetime.utcnow()
        
        return True, None

    @staticmethod
    def save_scraped_jobs(
        session: Session,
        jobs: List[Job],
        skip_duplicates: bool = False,
        update_existing: bool = False,
    ) -> dict[str, int]:
        """
        Save scraped jobs to the database.

        This method validates jobs, handles duplicates, and saves them efficiently.

        Args:
            session: Database session
            jobs: List of scraped Job objects to save
            skip_duplicates: If True, skip jobs that already exist (by URL)
            update_existing: If True, update existing jobs instead of skipping

        Returns:
            Dictionary with counts: {'saved': int, 'skipped': int, 'updated': int, 'errors': int}
        """
        stats = {
            'saved': 0,
            'skipped': 0,
            'updated': 0,
            'errors': 0,
        }

        jobs_to_save = []
        jobs_to_update = []

        for job in jobs:
            # Validate job
            is_valid, error_msg = JobService.validate_job(job)
            if not is_valid:
                logger.warning(f"Invalid job skipped: {error_msg} - {job}")
                stats['errors'] += 1
                continue

            # Check for duplicates by URL
            existing_job = JobService.get_job_by_url(session, job.url)
            
            if existing_job:
                if skip_duplicates:
                    stats['skipped'] += 1
                    logger.debug(f"Skipping duplicate job: {job.url}")
                    continue
                elif update_existing:
                    # Update existing job with new data
                    for field in ['title', 'company', 'salary', 'location', 'job_type', 
                                 'remote_status', 'description', 'date_posted']:
                        new_value = getattr(job, field, None)
                        if new_value is not None:
                            setattr(existing_job, field, new_value)
                    # Update date_scraped to current time
                    existing_job.date_scraped = datetime.utcnow()
                    jobs_to_update.append(existing_job)
                    stats['updated'] += 1
                    logger.debug(f"Updating existing job: {job.url}")
                    continue
                # If neither skip nor update, allow duplicate (per PRD requirement)
            
            jobs_to_save.append(job)

        # Save new jobs
        if jobs_to_save:
            try:
                JobService.bulk_create_jobs(session, jobs_to_save)
                stats['saved'] = len(jobs_to_save)
                logger.info(f"Saved {len(jobs_to_save)} new jobs to database")
            except Exception as e:
                logger.error(f"Error saving jobs: {e}")
                stats['errors'] += len(jobs_to_save)
                stats['saved'] = 0

        # Update existing jobs
        if jobs_to_update:
            try:
                for job in jobs_to_update:
                    session.add(job)
                session.commit()
                for job in jobs_to_update:
                    session.refresh(job)
                logger.info(f"Updated {len(jobs_to_update)} existing jobs in database")
            except Exception as e:
                logger.error(f"Error updating jobs: {e}")
                stats['errors'] += len(jobs_to_update)
                stats['updated'] = 0

        logger.info(
            f"Job saving complete: {stats['saved']} saved, "
            f"{stats['updated']} updated, {stats['skipped']} skipped, "
            f"{stats['errors']} errors"
        )

        return stats

    @staticmethod
    def save_scraped_job(
        session: Session,
        job: Job,
        skip_duplicate: bool = False,
        update_existing: bool = False,
    ) -> Optional[Job]:
        """
        Save a single scraped job to the database.

        Args:
            session: Database session
            job: Scraped Job object to save
            skip_duplicate: If True, skip if job already exists (by URL)
            update_existing: If True, update existing job instead of skipping

        Returns:
            Saved/updated Job object, or None if skipped or error
        """
        # Validate job
        is_valid, error_msg = JobService.validate_job(job)
        if not is_valid:
            logger.warning(f"Invalid job: {error_msg} - {job}")
            return None

        # Check for duplicate
        existing_job = JobService.get_job_by_url(session, job.url)
        
        if existing_job:
            if skip_duplicate:
                logger.debug(f"Skipping duplicate job: {job.url}")
                return None
            elif update_existing:
                # Update existing job
                for field in ['title', 'company', 'salary', 'location', 'job_type',
                             'remote_status', 'description', 'date_posted']:
                    new_value = getattr(job, field, None)
                    if new_value is not None:
                        setattr(existing_job, field, new_value)
                existing_job.date_scraped = datetime.utcnow()
                session.add(existing_job)
                session.commit()
                session.refresh(existing_job)
                logger.debug(f"Updated existing job: {job.url}")
                return existing_job
            # If neither skip nor update, allow duplicate (per PRD requirement)

        # Save new job
        try:
            return JobService.create_job(session, job)
        except Exception as e:
            logger.error(f"Error saving job: {e}")
            return None

    @staticmethod
    def detect_duplicate_by_url(session: Session, url: str) -> Optional[Job]:
        """
        Detect duplicate job by URL (exact match).

        Args:
            session: Database session
            url: Job URL to check

        Returns:
            Existing job with the same URL, or None if no duplicate found
        """
        return JobService.get_job_by_url(session, url)

    @staticmethod
    def detect_duplicate_by_title_company(
        session: Session,
        title: str,
        company: str,
        similarity_threshold: float = 0.9,
    ) -> List[Job]:
        """
        Detect potential duplicate jobs by title and company (fuzzy match).

        This is a secondary check for duplicates when URLs might differ.

        Args:
            session: Database session
            title: Job title to check
            company: Company name to check
            similarity_threshold: Minimum similarity score (0.0-1.0) to consider a duplicate

        Returns:
            List of potentially duplicate jobs
        """
        # Simple exact match first
        statement = select(Job).where(
            and_(
                func.lower(Job.title) == title.lower(),
                func.lower(Job.company) == company.lower(),
            )
        )
        exact_matches = list(session.exec(statement).all())

        if exact_matches:
            return exact_matches

        # For fuzzy matching, we'd need a library like fuzzywuzzy
        # For now, return empty list - can be enhanced later
        return []

    @staticmethod
    def get_duplicates_for_job(session: Session, job: Job) -> Dict[str, List[Job]]:
        """
        Get all duplicates for a given job.

        Args:
            session: Database session
            job: Job to check for duplicates

        Returns:
            Dictionary with 'by_url' and 'by_title_company' lists of duplicate jobs
        """
        duplicates = {
            'by_url': [],
            'by_title_company': [],
        }

        # Check by URL
        url_duplicate = JobService.detect_duplicate_by_url(session, job.url)
        if url_duplicate and url_duplicate.id != job.id:
            duplicates['by_url'].append(url_duplicate)

        # Check by title + company
        if job.title and job.company:
            title_company_duplicates = JobService.detect_duplicate_by_title_company(
                session, job.title, job.company
            )
            # Exclude the job itself and URL duplicates
            for dup in title_company_duplicates:
                if dup.id != job.id and dup.url != job.url:
                    duplicates['by_title_company'].append(dup)

        return duplicates

    @staticmethod
    def get_duplicate_statistics(session: Session) -> Dict[str, Any]:
        """
        Get statistics about duplicates in the database.

        Args:
            session: Database session

        Returns:
            Dictionary with duplicate statistics
        """
        stats = {
            'total_jobs': 0,
            'unique_urls': 0,
            'duplicate_urls': 0,
            'jobs_with_duplicates': 0,
        }

        # Get all jobs
        all_jobs = JobService.get_all_jobs(session)
        stats['total_jobs'] = len(all_jobs)

        # Count unique URLs
        unique_urls = set()
        url_counts = {}
        for job in all_jobs:
            if job.url:
                unique_urls.add(job.url)
                url_counts[job.url] = url_counts.get(job.url, 0) + 1

        stats['unique_urls'] = len(unique_urls)
        stats['duplicate_urls'] = sum(1 for count in url_counts.values() if count > 1)

        # Count jobs that have duplicates
        jobs_with_dups = 0
        for job in all_jobs:
            duplicates = JobService.get_duplicates_for_job(session, job)
            if duplicates['by_url'] or duplicates['by_title_company']:
                jobs_with_dups += 1

        stats['jobs_with_duplicates'] = jobs_with_dups

        logger.info(f"Duplicate statistics: {stats}")
        return stats

    @staticmethod
    def find_all_duplicates(session: Session) -> List[Dict[str, Any]]:
        """
        Find all duplicate job groups in the database.

        Args:
            session: Database session

        Returns:
            List of dictionaries, each containing a group of duplicate jobs
        """
        duplicate_groups = []
        processed_urls = set()

        all_jobs = JobService.get_all_jobs(session)

        for job in all_jobs:
            if job.url in processed_urls:
                continue

            # Find all jobs with the same URL
            statement = select(Job).where(Job.url == job.url)
            duplicates = list(session.exec(statement).all())

            if len(duplicates) > 1:
                duplicate_groups.append({
                    'url': job.url,
                    'count': len(duplicates),
                    'jobs': duplicates,
                })
                processed_urls.add(job.url)

        logger.info(f"Found {len(duplicate_groups)} duplicate groups")
        return duplicate_groups

    @staticmethod
    def mark_duplicate(job: Job, is_duplicate: bool = True) -> None:
        """
        Mark a job as a duplicate (for internal tracking).

        Note: This doesn't prevent the job from being saved, it's just for tracking.
        Since the Job model doesn't have a duplicate flag, we'll log it.

        Args:
            job: Job to mark
            is_duplicate: Whether the job is a duplicate
        """
        if is_duplicate:
            logger.debug(f"Marked job {job.id} as duplicate: {job.url}")
        else:
            logger.debug(f"Marked job {job.id} as not duplicate: {job.url}")

    @staticmethod
    def get_filtered_jobs(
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
        order_by: Optional[str] = None,
        order_desc: bool = True,
    ) -> List[Job]:
        """
        Get filtered job listings using the filter service.

        This method integrates the filter service with the job service for easy querying.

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
            order_by: Field to order by (default: date_scraped)
            order_desc: If True, order descending; if False, order ascending

        Returns:
            List of filtered Job objects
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
            limit=limit,
            offset=offset,
        )

        # Apply custom ordering if specified
        if order_by and jobs:
            order_field = getattr(Job, order_by, None)
            if order_field:
                try:
                    reverse = order_desc
                    jobs.sort(key=lambda j: getattr(j, order_by) or "", reverse=reverse)
                except Exception as e:
                    logger.warning(f"Could not sort by {order_by}: {e}")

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
        return FilterService.count_filtered_jobs(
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

    @staticmethod
    def search_jobs(
        session: Session,
        query: str,
        location: Optional[str] = None,
        platforms: Optional[List[Platform]] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[Job]:
        """
        Search for jobs using keywords (convenience method).

        Args:
            session: Database session
            query: Search query (keywords)
            location: Optional location filter
            platforms: Optional list of platforms to filter by
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of Job objects matching the search
        """
        return JobService.get_filtered_jobs(
            session=session,
            keywords=query,
            location=location,
            platforms=platforms,
            limit=limit,
            offset=offset,
        )

    @staticmethod
    def get_jobs_by_filters(
        session: Session,
        filters: Dict[str, Any],
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[Job]:
        """
        Get jobs using a dictionary of filters (convenience method for API usage).

        Args:
            session: Database session
            filters: Dictionary of filter criteria
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of filtered Job objects
        """
        return JobService.get_filtered_jobs(
            session=session,
            keywords=filters.get('keywords'),
            job_title=filters.get('job_title'),
            salary_min=filters.get('salary_min'),
            salary_max=filters.get('salary_max'),
            salary_min_str=filters.get('salary_min_str'),
            salary_max_str=filters.get('salary_max_str'),
            location=filters.get('location'),
            company=filters.get('company'),
            job_type=filters.get('job_type'),
            remote_status=filters.get('remote_status'),
            platforms=filters.get('platforms'),
            date_from=filters.get('date_from'),
            date_to=filters.get('date_to'),
            limit=limit,
            offset=offset,
            order_by=filters.get('order_by'),
            order_desc=filters.get('order_desc', True),
        )

