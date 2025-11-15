"""Unit tests for export service."""

import pytest
import json
import csv
from pathlib import Path

from db.models import Job, Platform
from services.export_service import ExportService


class TestExportService:
    """Test export service functionality."""

    def test_export_to_csv(self, multiple_jobs, tmp_path):
        """Test exporting jobs to CSV."""
        output_file = tmp_path / "test_export.csv"
        
        result = ExportService.export_to_csv(multiple_jobs, output_path=output_file)
        
        assert result['success'] is True
        assert result['file_path'] == output_file
        assert output_file.exists()
        
        # Verify CSV content
        with open(output_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            assert len(rows) == len(multiple_jobs)

    def test_export_to_csv_string(self, multiple_jobs):
        """Test exporting jobs to CSV string."""
        result = ExportService.export_to_csv(multiple_jobs)
        
        assert result['success'] is True
        assert 'data' in result
        assert 'id,title,company' in result['data']

    def test_export_to_json(self, multiple_jobs, tmp_path):
        """Test exporting jobs to JSON."""
        output_file = tmp_path / "test_export.json"
        
        result = ExportService.export_to_json(multiple_jobs, output_path=output_file)
        
        assert result['success'] is True
        assert result['file_path'] == output_file
        assert output_file.exists()
        
        # Verify JSON content
        with open(output_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            assert isinstance(data, list)
            assert len(data) == len(multiple_jobs)

    def test_export_to_json_string(self, multiple_jobs):
        """Test exporting jobs to JSON string."""
        result = ExportService.export_to_json(multiple_jobs)
        
        assert result['success'] is True
        assert 'data' in result
        data = json.loads(result['data'])
        assert isinstance(data, list)

    def test_export_filtered_jobs(self, db_session, multiple_jobs):
        """Test exporting filtered jobs."""
        result = ExportService.export_filtered_jobs(
            session=db_session,
            format="json",
            keywords="Python",
        )
        
        assert result['success'] is True
        assert 'data' in result or 'file_path' in result

    def test_export_filtered_jobs_csv(self, db_session, multiple_jobs):
        """Test exporting filtered jobs to CSV."""
        result = ExportService.export_filtered_jobs(
            session=db_session,
            format="csv",
            location="New York",
        )
        
        assert result['success'] is True

    def test_export_filtered_jobs_invalid_format(self, db_session, multiple_jobs):
        """Test exporting with invalid format."""
        result = ExportService.export_filtered_jobs(
            session=db_session,
            format="invalid",
        )
        
        assert result['success'] is False
        assert 'error' in result

