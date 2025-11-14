"""Unit tests for cover letter service."""

import pytest
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path
from datetime import datetime

from openai import OpenAI, APIError, RateLimitError, APIConnectionError

from db.models import Job, Platform, JobType, RemoteStatus
from services.cover_letter_service import CoverLetterService


class TestCoverLetterServiceInitialization:
    """Test cover letter service initialization."""

    def test_init_with_api_key(self):
        """Test initialization with API key."""
        service = CoverLetterService(api_key="test-key", model="gpt-3.5-turbo")
        assert service.api_key == "test-key"
        assert service.model == "gpt-3.5-turbo"
        assert service.client is not None

    def test_init_without_api_key(self, monkeypatch):
        """Test initialization without API key."""
        # Temporarily remove API key from settings
        monkeypatch.setattr("services.cover_letter_service.settings.openai_api_key", None)
        service = CoverLetterService(api_key=None)
        assert service.api_key is None
        assert service.client is None

    def test_validate_api_key_valid(self):
        """Test API key validation with valid key."""
        with patch('services.cover_letter_service.OpenAI') as mock_openai:
            mock_client = MagicMock()
            mock_client.models.list.return_value = []
            mock_openai.return_value = mock_client
            
            service = CoverLetterService(api_key="test-key")
            result = service.validate_api_key()
            
            assert result is True

    def test_validate_api_key_invalid(self):
        """Test API key validation with invalid key."""
        with patch('services.cover_letter_service.OpenAI') as mock_openai:
            mock_client = MagicMock()
            # Create a mock APIError with required parameters
            mock_request = MagicMock()
            error = APIError("Invalid key", request=mock_request, body=None)
            mock_client.models.list.side_effect = error
            mock_openai.return_value = mock_client
            
            service = CoverLetterService(api_key="invalid-key")
            result = service.validate_api_key()
            
            assert result is False

    def test_validate_api_key_none(self):
        """Test API key validation with no key."""
        service = CoverLetterService(api_key=None)
        result = service.validate_api_key()
        assert result is False


class TestCoverLetterServicePromptBuilding:
    """Test prompt building functionality."""

    def test_build_prompt(self, sample_job: Job):
        """Test building a prompt for cover letter generation."""
        service = CoverLetterService(api_key="test-key")
        
        prompt = service._build_prompt(
            job=sample_job,
            user_name="John Doe",
            user_skills="Python, JavaScript",
            user_resume="Experienced developer",
        )
        
        assert "John Doe" in prompt
        assert "Python, JavaScript" in prompt
        assert sample_job.title in prompt
        assert sample_job.company in prompt

    def test_build_prompt_with_additional_instructions(self, sample_job: Job):
        """Test building prompt with additional instructions."""
        service = CoverLetterService(api_key="test-key")
        
        prompt = service._build_prompt(
            job=sample_job,
            additional_instructions="Be very enthusiastic",
        )
        
        assert "Be very enthusiastic" in prompt


class TestCoverLetterServiceGeneration:
    """Test cover letter generation."""

    @patch('services.cover_letter_service.OpenAI')
    def test_generate_cover_letter_success(self, mock_openai, sample_job: Job):
        """Test successful cover letter generation."""
        # Mock OpenAI client
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Generated cover letter text"
        mock_response.usage = MagicMock()
        mock_response.usage.total_tokens = 150
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client
        
        service = CoverLetterService(api_key="test-key")
        result = service.generate_cover_letter(sample_job)
        
        assert result['success'] is True
        assert result['cover_letter'] == "Generated cover letter text"
        assert result['tokens_used'] == 150
        assert result['error'] is None

    def test_generate_cover_letter_no_api_key(self, sample_job: Job):
        """Test cover letter generation without API key."""
        service = CoverLetterService(api_key=None)
        result = service.generate_cover_letter(sample_job)
        
        assert result['success'] is False
        assert "API key" in result['error']
        assert result['cover_letter'] is None

    def test_generate_cover_letter_invalid_job(self):
        """Test cover letter generation with invalid job."""
        service = CoverLetterService(api_key="test-key")
        invalid_job = Job(
            title="",  # Empty title
            company="",
            platform=Platform.LINKEDIN,
            url="https://example.com",
        )
        
        result = service.generate_cover_letter(invalid_job)
        
        assert result['success'] is False
        assert "title and company" in result['error']

    @patch('services.cover_letter_service.OpenAI')
    def test_generate_cover_letter_rate_limit(self, mock_openai, sample_job: Job):
        """Test cover letter generation with rate limit error."""
        # Mock OpenAI client with rate limit error
        mock_client = MagicMock()
        # Create a mock response object
        mock_response = MagicMock()
        mock_response.request = MagicMock()
        mock_client.chat.completions.create.side_effect = RateLimitError(
            message="Rate limit exceeded",
            response=mock_response,
            body=None,
        )
        mock_openai.return_value = mock_client
        
        service = CoverLetterService(api_key="test-key")
        result = service.generate_cover_letter(sample_job, retry_attempts=1)
        
        assert result['success'] is False
        assert "Rate limit" in result['error']

    @patch('services.cover_letter_service.OpenAI')
    def test_generate_cover_letter_connection_error(self, mock_openai, sample_job: Job):
        """Test cover letter generation with connection error."""
        # Mock OpenAI client with connection error
        mock_client = MagicMock()
        mock_request = MagicMock()
        mock_client.chat.completions.create.side_effect = APIConnectionError(
            message="Connection failed",
            request=mock_request,
        )
        mock_openai.return_value = mock_client
        
        service = CoverLetterService(api_key="test-key")
        result = service.generate_cover_letter(sample_job, retry_attempts=1)
        
        assert result['success'] is False
        assert "connection" in result['error'].lower()

    @patch('services.cover_letter_service.OpenAI')
    def test_generate_cover_letter_api_error(self, mock_openai, sample_job: Job):
        """Test cover letter generation with API error."""
        # Mock OpenAI client with API error
        mock_client = MagicMock()
        # Create a mock APIError with required parameters
        mock_request = MagicMock()
        error = APIError("API error", request=mock_request, body=None)
        mock_client.chat.completions.create.side_effect = error
        mock_openai.return_value = mock_client
        
        service = CoverLetterService(api_key="test-key")
        result = service.generate_cover_letter(sample_job)
        
        assert result['success'] is False
        assert "API error" in result['error']


class TestCoverLetterServiceSaving:
    """Test cover letter saving functionality."""

    def test_save_cover_letter_txt(self, sample_job: Job, tmp_path: Path):
        """Test saving cover letter as text file."""
        service = CoverLetterService(api_key="test-key")
        cover_letter = "This is a test cover letter."
        
        output_path = tmp_path / "test_cover_letter.txt"
        result = service.save_cover_letter(cover_letter, sample_job, output_path, format="txt")
        
        assert result['success'] is True
        assert result['file_path'] == output_path
        assert output_path.exists()
        
        # Verify content
        with open(output_path, "r", encoding="utf-8") as f:
            content = f.read()
            assert cover_letter in content

    def test_save_cover_letter_json(self, sample_job: Job, tmp_path: Path):
        """Test saving cover letter as JSON file."""
        service = CoverLetterService(api_key="test-key")
        cover_letter = "This is a test cover letter."
        
        output_path = tmp_path / "test_cover_letter.json"
        result = service.save_cover_letter(cover_letter, sample_job, output_path, format="json")
        
        assert result['success'] is True
        assert result['file_path'] == output_path
        assert output_path.exists()
        
        # Verify JSON content
        import json
        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            assert data['cover_letter'] == cover_letter
            assert data['job']['title'] == sample_job.title
            assert data['job']['company'] == sample_job.company

    def test_save_cover_letter_default_path(self, sample_job: Job, tmp_path: Path):
        """Test saving cover letter with default path."""
        service = CoverLetterService(api_key="test-key")
        cover_letter = "This is a test cover letter."
        
        # Change to temp directory
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            result = service.save_cover_letter(cover_letter, sample_job)
            
            assert result['success'] is True
            assert result['file_path'] is not None
            assert result['file_path'].exists()
        finally:
            os.chdir(original_cwd)

    @patch('services.cover_letter_service.OpenAI')
    def test_generate_and_save_cover_letter(self, mock_openai, sample_job: Job, tmp_path: Path):
        """Test generating and saving cover letter in one call."""
        # Mock OpenAI client
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Generated cover letter"
        mock_response.usage = MagicMock()
        mock_response.usage.total_tokens = 100
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client
        
        service = CoverLetterService(api_key="test-key")
        output_path = tmp_path / "cover_letter.txt"
        
        result = service.generate_and_save_cover_letter(
            sample_job,
            output_path=output_path,
        )
        
        assert result['success'] is True
        assert result['saved'] is True
        assert result['file_path'] == output_path
        assert output_path.exists()


class TestCoverLetterServiceJobID:
    """Test cover letter generation by job ID."""

    @patch('services.cover_letter_service.OpenAI')
    def test_generate_cover_letter_for_job_id(self, mock_openai, db_session, sample_job: Job):
        """Test generating cover letter by job ID."""
        # Mock OpenAI client
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Generated cover letter"
        mock_response.usage = MagicMock()
        mock_response.usage.total_tokens = 100
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client
        
        service = CoverLetterService(api_key="test-key")
        result = service.generate_cover_letter_for_job_id(
            sample_job.id,
            db_session,
        )
        
        assert result['success'] is True
        assert result['cover_letter'] == "Generated cover letter"

    def test_generate_cover_letter_for_job_id_not_found(self, db_session):
        """Test generating cover letter for non-existent job ID."""
        service = CoverLetterService(api_key="test-key")
        result = service.generate_cover_letter_for_job_id(99999, db_session)
        
        assert result['success'] is False
        assert "not found" in result['error']

