"""Unit tests for scheduler functionality."""

import pytest
from unittest.mock import Mock, patch, MagicMock

from scheduler.config import SchedulerConfig
from scheduler.scheduler import JobScheduler


class TestSchedulerConfig:
    """Test scheduler configuration parser."""

    def test_parse_cron_expression_valid(self):
        """Test parsing valid cron expression."""
        cron = "0 9 * * 1-5"
        result = SchedulerConfig.parse_cron_expression(cron)
        
        assert result["minute"] == "0"
        assert result["hour"] == "9"
        assert result["day"] == "*"
        assert result["month"] == "*"
        assert result["weekday"] == "1-5"

    def test_parse_cron_expression_invalid(self):
        """Test parsing invalid cron expression."""
        with pytest.raises(ValueError):
            SchedulerConfig.parse_cron_expression("invalid")

    def test_parse_interval_every_minutes(self):
        """Test parsing 'every N minutes' interval."""
        result = SchedulerConfig.parse_interval("every 30 minutes")
        
        assert result["type"] == "interval"
        assert result["minutes"] == 30

    def test_parse_interval_every_hours(self):
        """Test parsing 'every N hours' interval."""
        result = SchedulerConfig.parse_interval("every 2 hours")
        
        assert result["type"] == "interval"
        assert result["hours"] == 2

    def test_parse_interval_daily(self):
        """Test parsing 'daily at HH:MM' interval."""
        result = SchedulerConfig.parse_interval("daily at 09:00")
        
        assert result["type"] == "cron"
        assert "cron_expression" in result

    def test_parse_interval_weekly(self):
        """Test parsing 'weekly on DAY at HH:MM' interval."""
        result = SchedulerConfig.parse_interval("weekly on monday at 09:00")
        
        assert result["type"] == "cron"
        assert "cron_expression" in result

    def test_parse_interval_invalid(self):
        """Test parsing invalid interval."""
        with pytest.raises(ValueError):
            SchedulerConfig.parse_interval("invalid interval")

    def test_validate_cron_expression(self):
        """Test cron expression validation."""
        assert SchedulerConfig.validate_cron_expression("0 9 * * *") is True
        assert SchedulerConfig.validate_cron_expression("invalid") is False


class TestJobScheduler:
    """Test job scheduler."""

    def test_init(self):
        """Test scheduler initialization."""
        scheduler = JobScheduler()
        assert scheduler.scheduler is not None

    def test_add_job_search_cron(self):
        """Test adding a job search with cron expression."""
        scheduler = JobScheduler()
        scheduler.start()
        
        mock_func = Mock()
        success = scheduler.add_job_search(
            job_id="test-job",
            search_func=mock_func,
            cron_expression="0 9 * * *"
        )
        
        assert success is True
        scheduler.shutdown()

    def test_add_job_search_interval(self):
        """Test adding a job search with interval."""
        scheduler = JobScheduler()
        scheduler.start()
        
        mock_func = Mock()
        success = scheduler.add_job_search(
            job_id="test-job",
            search_func=mock_func,
            interval_minutes=30
        )
        
        assert success is True
        scheduler.shutdown()

    def test_remove_job_search(self):
        """Test removing a job search."""
        scheduler = JobScheduler()
        scheduler.start()
        
        mock_func = Mock()
        scheduler.add_job_search(
            job_id="test-job",
            search_func=mock_func,
            interval_minutes=30
        )
        
        success = scheduler.remove_job_search("test-job")
        assert success is True
        scheduler.shutdown()

    def test_list_jobs(self):
        """Test listing scheduled jobs."""
        scheduler = JobScheduler()
        scheduler.start()
        
        mock_func = Mock()
        scheduler.add_job_search(
            job_id="test-job",
            search_func=mock_func,
            interval_minutes=30
        )
        
        jobs = scheduler.list_jobs()
        assert len(jobs) > 0
        scheduler.shutdown()

    def test_get_job(self):
        """Test getting a specific job."""
        scheduler = JobScheduler()
        scheduler.start()
        
        mock_func = Mock()
        scheduler.add_job_search(
            job_id="test-job",
            search_func=mock_func,
            interval_minutes=30
        )
        
        job = scheduler.get_job("test-job")
        assert job is not None
        assert job["id"] == "test-job"
        scheduler.shutdown()

    def test_is_running(self):
        """Test checking if scheduler is running."""
        scheduler = JobScheduler()
        assert scheduler.is_running() is False
        
        scheduler.start()
        assert scheduler.is_running() is True
        
        scheduler.shutdown()
        assert scheduler.is_running() is False

