"""Unit tests for CLI commands."""

import pytest
from click.testing import CliRunner
from unittest.mock import patch, MagicMock

from ui.cli import cli
from db.models import Job, Platform


class TestCLIInit:
    """Test CLI init command."""

    def test_init(self):
        """Test database initialization."""
        runner = CliRunner()
        with patch('ui.cli.init_db') as mock_init:
            result = runner.invoke(cli, ['init'])
            assert result.exit_code == 0
            mock_init.assert_called_once()


class TestCLISearch:
    """Test CLI search command."""

    @patch('ui.cli.auto_register_scrapers')
    @patch('ui.cli.ScraperRegistry')
    @patch('ui.cli.JobService')
    @patch('ui.cli.get_session')
    def test_search(self, mock_session, mock_job_service, mock_registry, mock_auto_register):
        """Test job search command."""
        runner = CliRunner()
        
        # Mock scraper
        mock_scraper = MagicMock()
        mock_scraper.search.return_value = [
            Job(
                title="Test Job",
                company="Test Company",
                platform=Platform.LINKEDIN,
                url="https://example.com/job1"
            )
        ]
        mock_registry.get.return_value = mock_scraper
        
        # Mock session
        mock_session_instance = MagicMock()
        mock_session.return_value.__next__.return_value = mock_session_instance
        
        # Mock save
        mock_job_service.save_scraped_jobs.return_value = {
            'saved': 1,
            'skipped': 0,
            'updated': 0,
            'errors': 0
        }
        
        result = runner.invoke(cli, [
            'search',
            '--platform', 'linkedin',
            '--keywords', 'Python',
            '--max-results', '5'
        ])
        
        assert result.exit_code == 0
        assert "Searching for jobs" in result.output


class TestCLIListJobs:
    """Test CLI list-jobs command."""

    @patch('ui.cli.JobService')
    @patch('ui.cli.get_session')
    def test_list_jobs(self, mock_session, mock_job_service):
        """Test listing jobs."""
        runner = CliRunner()
        
        # Mock session
        mock_session_instance = MagicMock()
        mock_session.return_value.__next__.return_value = mock_session_instance
        
        # Mock jobs
        mock_job_service.get_filtered_jobs.return_value = [
            Job(
                id=1,
                title="Test Job",
                company="Test Company",
                platform=Platform.LINKEDIN,
                url="https://example.com/job1",
                location="New York"
            )
        ]
        
        result = runner.invoke(cli, ['list-jobs'])
        
        assert result.exit_code == 0
        assert "Test Job" in result.output or "No jobs found" in result.output

    @patch('ui.cli.JobService')
    @patch('ui.cli.get_session')
    def test_list_jobs_with_filters(self, mock_session, mock_job_service):
        """Test listing jobs with filters."""
        runner = CliRunner()
        
        mock_session_instance = MagicMock()
        mock_session.return_value.__next__.return_value = mock_session_instance
        mock_job_service.get_filtered_jobs.return_value = []
        
        result = runner.invoke(cli, [
            'list-jobs',
            '--keywords', 'Python',
            '--location', 'New York'
        ])
        
        assert result.exit_code == 0

    @patch('ui.cli.JobService')
    @patch('ui.cli.get_session')
    def test_list_jobs_json_format(self, mock_session, mock_job_service):
        """Test listing jobs in JSON format."""
        runner = CliRunner()
        
        mock_session_instance = MagicMock()
        mock_session.return_value.__next__.return_value = mock_session_instance
        mock_job_service.get_filtered_jobs.return_value = []
        
        result = runner.invoke(cli, ['list-jobs', '--format', 'json'])
        
        assert result.exit_code == 0


class TestCLIGenerateCoverLetter:
    """Test CLI generate-cover-letter command."""

    @patch('ui.cli.CoverLetterService')
    @patch('ui.cli.JobService')
    @patch('ui.cli.get_session')
    def test_generate_cover_letter(self, mock_session, mock_job_service, mock_cover_letter_service):
        """Test generating cover letter."""
        runner = CliRunner()
        
        # Mock session
        mock_session_instance = MagicMock()
        mock_session.return_value.__next__.return_value = mock_session_instance
        
        # Mock job
        mock_job = Job(
            id=1,
            title="Test Job",
            company="Test Company",
            platform=Platform.LINKEDIN,
            url="https://example.com/job1"
        )
        mock_job_service.get_job_by_id.return_value = mock_job
        
        # Mock cover letter service
        mock_service_instance = MagicMock()
        mock_cover_letter_service.return_value = mock_service_instance
        mock_service_instance.generate_cover_letter.return_value = {
            'success': True,
            'cover_letter': 'Test cover letter',
            'error': None,
            'model': 'gpt-3.5-turbo',
            'tokens_used': 100,
            'generated_at': None
        }
        
        result = runner.invoke(cli, ['generate-cover-letter', '1', '--no-save'])
        
        assert result.exit_code == 0

    @patch('ui.cli.JobService')
    @patch('ui.cli.get_session')
    def test_generate_cover_letter_job_not_found(self, mock_session, mock_job_service):
        """Test generating cover letter for non-existent job."""
        runner = CliRunner()
        
        mock_session_instance = MagicMock()
        mock_session.return_value.__next__.return_value = mock_session_instance
        mock_job_service.get_job_by_id.return_value = None
        
        result = runner.invoke(cli, ['generate-cover-letter', '99999'])
        
        assert result.exit_code != 0
        assert "not found" in result.output.lower()


class TestCLIExport:
    """Test CLI export command."""

    @patch('ui.cli.JobService')
    @patch('ui.cli.get_session')
    def test_export_json(self, mock_session, mock_job_service, tmp_path):
        """Test exporting to JSON."""
        runner = CliRunner()
        
        mock_session_instance = MagicMock()
        mock_session.return_value.__next__.return_value = mock_session_instance
        mock_job_service.get_filtered_jobs.return_value = []
        
        output_file = tmp_path / "test_export.json"
        
        result = runner.invoke(cli, [
            'export',
            '--format', 'json',
            '--output', str(output_file)
        ])
        
        assert result.exit_code == 0

    @patch('ui.cli.JobService')
    @patch('ui.cli.get_session')
    def test_export_csv(self, mock_session, mock_job_service, tmp_path):
        """Test exporting to CSV."""
        runner = CliRunner()
        
        mock_session_instance = MagicMock()
        mock_session.return_value.__next__.return_value = mock_session_instance
        mock_job_service.get_filtered_jobs.return_value = []
        
        output_file = tmp_path / "test_export.csv"
        
        result = runner.invoke(cli, [
            'export',
            '--format', 'csv',
            '--output', str(output_file)
        ])
        
        assert result.exit_code == 0


class TestCLIStats:
    """Test CLI stats command."""

    @patch('ui.cli.JobService')
    @patch('ui.cli.get_session')
    def test_stats(self, mock_session, mock_job_service):
        """Test statistics command."""
        runner = CliRunner()
        
        mock_session_instance = MagicMock()
        mock_session.return_value.__next__.return_value = mock_session_instance
        
        mock_job_service.count_jobs.return_value = 10
        mock_job_service.get_duplicate_statistics.return_value = {
            'total_jobs': 10,
            'unique_urls': 8,
            'duplicate_urls': 2,
            'jobs_with_duplicates': 2
        }
        mock_job_service.count_jobs_by_platform.return_value = 5
        
        result = runner.invoke(cli, ['stats'])
        
        assert result.exit_code == 0
        assert "Total jobs" in result.output

