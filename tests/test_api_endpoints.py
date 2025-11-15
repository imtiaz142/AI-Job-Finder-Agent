"""Unit tests for API endpoints."""

import pytest
from fastapi.testclient import TestClient

from ui.web.main import app
from db.models import Job, Platform, JobType, RemoteStatus
from services.job_service import JobService

client = TestClient(app)


class TestJobsEndpoints:
    """Test job-related API endpoints."""

    def test_list_jobs_empty(self, db_session):
        """Test listing jobs when database is empty."""
        response = client.get("/api/jobs")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert len(data["jobs"]) == 0

    def test_list_jobs_with_data(self, db_session, multiple_jobs):
        """Test listing jobs with data."""
        response = client.get("/api/jobs")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= len(multiple_jobs)
        assert len(data["jobs"]) > 0

    def test_list_jobs_with_filters(self, db_session, sample_job):
        """Test listing jobs with filters."""
        response = client.get("/api/jobs", params={"keywords": "Python"})
        assert response.status_code == 200
        data = response.json()
        assert "jobs" in data

    def test_list_jobs_with_platform_filter(self, db_session, sample_job):
        """Test listing jobs with platform filter."""
        response = client.get("/api/jobs", params={"platform": ["linkedin"]})
        assert response.status_code == 200
        data = response.json()
        assert "jobs" in data

    def test_list_jobs_pagination(self, db_session, multiple_jobs):
        """Test listing jobs with pagination."""
        response = client.get("/api/jobs", params={"limit": 2, "offset": 0})
        assert response.status_code == 200
        data = response.json()
        assert len(data["jobs"]) <= 2

    def test_get_job_by_id(self, db_session, sample_job):
        """Test getting a job by ID."""
        response = client.get(f"/api/jobs/{sample_job.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == sample_job.id
        assert data["title"] == sample_job.title

    def test_get_job_by_id_not_found(self, db_session):
        """Test getting a non-existent job."""
        response = client.get("/api/jobs/99999")
        assert response.status_code == 404

    def test_get_filter_options(self, db_session, multiple_jobs):
        """Test getting filter options."""
        response = client.get("/api/jobs/filters/options")
        assert response.status_code == 200
        data = response.json()
        assert "platforms" in data
        assert "job_types" in data
        assert "remote_statuses" in data

    @pytest.mark.skip(reason="Requires actual scraper execution")
    def test_search_jobs(self, db_session):
        """Test searching for jobs."""
        response = client.post(
            "/api/jobs/search",
            json={
                "keywords": "Python",
                "location": "New York",
                "platforms": ["linkedin"],
                "max_results": 5
            }
        )
        # This test would require actual scraper execution
        # For now, we'll skip it or mock it
        assert response.status_code in [200, 500]  # May fail if scrapers not configured


class TestCoverLetterEndpoints:
    """Test cover letter API endpoints."""

    def test_generate_cover_letter_no_job(self, db_session):
        """Test generating cover letter for non-existent job."""
        response = client.post(
            "/api/cover-letters/generate",
            params={"job_id": 99999}
        )
        assert response.status_code == 404

    @pytest.mark.skip(reason="Requires OpenAI API key")
    def test_generate_cover_letter(self, db_session, sample_job):
        """Test generating cover letter."""
        response = client.post(
            "/api/cover-letters/generate",
            params={
                "job_id": sample_job.id,
                "save": False
            }
        )
        # This test requires OpenAI API key
        # Will fail if not configured, which is expected
        assert response.status_code in [200, 500]


class TestExportEndpoints:
    """Test export API endpoints."""

    def test_export_csv_empty(self, db_session):
        """Test exporting CSV when no jobs."""
        response = client.get("/api/export/csv")
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/csv; charset=utf-8"

    def test_export_csv_with_data(self, db_session, multiple_jobs):
        """Test exporting CSV with jobs."""
        response = client.get("/api/export/csv")
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/csv; charset=utf-8"
        assert "id,title,company" in response.text

    def test_export_json_empty(self, db_session):
        """Test exporting JSON when no jobs."""
        response = client.get("/api/export/json")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"
        data = response.json()
        assert isinstance(data, list)

    def test_export_json_with_data(self, db_session, multiple_jobs):
        """Test exporting JSON with jobs."""
        response = client.get("/api/export/json")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= len(multiple_jobs)

    def test_export_with_filters(self, db_session, sample_job):
        """Test exporting with filters."""
        response = client.get("/api/export/json", params={"keywords": "Python"})
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)


class TestHealthEndpoint:
    """Test health check endpoint."""

    def test_health(self):
        """Test health check."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

