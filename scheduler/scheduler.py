"""APScheduler setup and job scheduling logic."""

from typing import Optional, Dict, Any, Callable
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.executors.pool import ThreadPoolExecutor

from utils.logger import get_logger
from utils.config import get_settings
from scheduler.config import SchedulerConfig

logger = get_logger(__name__)
settings = get_settings()


class JobScheduler:
    """Scheduler for automated job searches."""

    def __init__(self, timezone: Optional[str] = None):
        """
        Initialize the job scheduler.

        Args:
            timezone: Timezone for scheduling (defaults to settings.scheduler_timezone)
        """
        self.timezone = timezone or settings.scheduler_timezone
        self.scheduler = None
        self._initialize_scheduler()

    def _initialize_scheduler(self):
        """Initialize the APScheduler instance."""
        jobstores = {
            'default': MemoryJobStore()
        }
        executors = {
            'default': ThreadPoolExecutor(20)
        }
        job_defaults = {
            'coalesce': True,
            'max_instances': 1,
            'misfire_grace_time': 300
        }

        self.scheduler = BackgroundScheduler(
            jobstores=jobstores,
            executors=executors,
            job_defaults=job_defaults,
            timezone=self.timezone
        )

    def start(self):
        """Start the scheduler."""
        if self.scheduler and not self.scheduler.running:
            self.scheduler.start()
            logger.info("Job scheduler started")

    def shutdown(self, wait: bool = True):
        """Shutdown the scheduler."""
        if self.scheduler and self.scheduler.running:
            self.scheduler.shutdown(wait=wait)
            logger.info("Job scheduler shut down")

    def add_job_search(
        self,
        job_id: str,
        search_func: Callable,
        cron_expression: Optional[str] = None,
        interval_minutes: Optional[int] = None,
        interval_hours: Optional[int] = None,
        interval_days: Optional[int] = None,
        **kwargs
    ) -> bool:
        """
        Add a scheduled job search.

        Args:
            job_id: Unique identifier for the scheduled job
            search_func: Function to call for job search
            cron_expression: Cron expression (e.g., "0 9 * * 1-5")
            interval_minutes: Run every N minutes
            interval_hours: Run every N hours
            interval_days: Run every N days
            **kwargs: Additional arguments to pass to search_func

        Returns:
            True if job was added successfully, False otherwise
        """
        try:
            if cron_expression:
                # Parse and validate cron expression
                cron_config = SchedulerConfig.parse_cron_expression(cron_expression)
                trigger = CronTrigger.from_crontab(cron_expression, timezone=self.timezone)
            elif interval_minutes:
                trigger = IntervalTrigger(minutes=interval_minutes, timezone=self.timezone)
            elif interval_hours:
                trigger = IntervalTrigger(hours=interval_hours, timezone=self.timezone)
            elif interval_days:
                trigger = IntervalTrigger(days=interval_days, timezone=self.timezone)
            else:
                logger.error("No valid schedule specified for job search")
                return False

            self.scheduler.add_job(
                func=search_func,
                trigger=trigger,
                id=job_id,
                name=f"Job Search: {job_id}",
                replace_existing=True,
                kwargs=kwargs
            )

            logger.info(f"Added scheduled job search: {job_id}")
            return True

        except Exception as e:
            logger.error(f"Error adding scheduled job search: {e}")
            return False

    def remove_job_search(self, job_id: str) -> bool:
        """
        Remove a scheduled job search.

        Args:
            job_id: Unique identifier for the scheduled job

        Returns:
            True if job was removed, False otherwise
        """
        try:
            self.scheduler.remove_job(job_id)
            logger.info(f"Removed scheduled job search: {job_id}")
            return True
        except Exception as e:
            logger.error(f"Error removing scheduled job search: {e}")
            return False

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Get information about a scheduled job.

        Args:
            job_id: Unique identifier for the scheduled job

        Returns:
            Dictionary with job information, or None if not found
        """
        try:
            job = self.scheduler.get_job(job_id)
            if job:
                return {
                    "id": job.id,
                    "name": job.name,
                    "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                    "trigger": str(job.trigger),
                }
            return None
        except Exception as e:
            logger.error(f"Error getting job: {e}")
            return None

    def list_jobs(self) -> list[Dict[str, Any]]:
        """
        List all scheduled jobs.

        Returns:
            List of dictionaries with job information
        """
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                "trigger": str(job.trigger),
            })
        return jobs

    def is_running(self) -> bool:
        """
        Check if the scheduler is running.

        Returns:
            True if running, False otherwise
        """
        return self.scheduler is not None and self.scheduler.running


# Global scheduler instance
_scheduler_instance: Optional[JobScheduler] = None


def get_scheduler() -> JobScheduler:
    """
    Get the global scheduler instance.

    Returns:
        JobScheduler instance
    """
    global _scheduler_instance
    if _scheduler_instance is None:
        _scheduler_instance = JobScheduler()
    return _scheduler_instance


def start_scheduler():
    """Start the global scheduler."""
    scheduler = get_scheduler()
    if settings.scheduler_enabled:
        scheduler.start()
    else:
        logger.info("Scheduler is disabled in settings")


def shutdown_scheduler():
    """Shutdown the global scheduler."""
    global _scheduler_instance
    if _scheduler_instance:
        _scheduler_instance.shutdown()
        _scheduler_instance = None

