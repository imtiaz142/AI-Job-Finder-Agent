"""Export service for job listings."""

import csv
import json
from pathlib import Path
from typing import List, Optional, Dict, Any
from io import StringIO

from sqlmodel import Session

from db.models import Job, Platform
from services.job_service import JobService
from utils.logger import get_logger

logger = get_logger(__name__)


class ExportService:
    """Service for exporting job listings to various formats."""

    @staticmethod
    def export_to_csv(
        jobs: List[Job],
        output_path: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """
        Export jobs to CSV format.

        Args:
            jobs: List of Job objects to export
            output_path: Path to save the CSV file (optional, returns string if not provided)

        Returns:
            Dictionary with:
                - 'success': bool
                - 'data': str (CSV content) or 'file_path': Path
                - 'error': str (if failed)
        """
        try:
            output = StringIO()
            writer = csv.DictWriter(output, fieldnames=[
                "id", "title", "company", "platform", "url", "location", "salary",
                "job_type", "remote_status", "description", "date_scraped", "date_posted"
            ])
            writer.writeheader()
            
            for job in jobs:
                writer.writerow({
                    "id": job.id,
                    "title": job.title,
                    "company": job.company,
                    "platform": job.platform.value,
                    "url": job.url,
                    "location": job.location or "",
                    "salary": job.salary or "",
                    "job_type": job.job_type.value if job.job_type else "",
                    "remote_status": job.remote_status.value if job.remote_status else "",
                    "description": job.description or "",
                    "date_scraped": job.date_scraped.isoformat() if job.date_scraped else "",
                    "date_posted": job.date_posted.isoformat() if job.date_posted else "",
                })
            
            csv_content = output.getvalue()
            
            if output_path:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                with open(output_path, "w", newline="", encoding="utf-8") as f:
                    f.write(csv_content)
                logger.info(f"Exported {len(jobs)} jobs to CSV: {output_path}")
                return {
                    'success': True,
                    'file_path': output_path,
                    'error': None,
                }
            else:
                return {
                    'success': True,
                    'data': csv_content,
                    'error': None,
                }
                
        except Exception as e:
            error_msg = f"Error exporting to CSV: {str(e)}"
            logger.error(error_msg)
            return {
                'success': False,
                'data': None,
                'file_path': None,
                'error': error_msg,
            }

    @staticmethod
    def export_to_json(
        jobs: List[Job],
        output_path: Optional[Path] = None,
        indent: int = 2,
    ) -> Dict[str, Any]:
        """
        Export jobs to JSON format.

        Args:
            jobs: List of Job objects to export
            output_path: Path to save the JSON file (optional, returns dict if not provided)
            indent: JSON indentation level

        Returns:
            Dictionary with:
                - 'success': bool
                - 'data': dict or str (JSON content) or 'file_path': Path
                - 'error': str (if failed)
        """
        try:
            jobs_data = [
                {
                    "id": job.id,
                    "title": job.title,
                    "company": job.company,
                    "platform": job.platform.value,
                    "url": job.url,
                    "location": job.location,
                    "salary": job.salary,
                    "job_type": job.job_type.value if job.job_type else None,
                    "remote_status": job.remote_status.value if job.remote_status else None,
                    "description": job.description,
                    "date_scraped": job.date_scraped.isoformat() if job.date_scraped else None,
                    "date_posted": job.date_posted.isoformat() if job.date_posted else None,
                }
                for job in jobs
            ]
            
            if output_path:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                with open(output_path, "w", encoding="utf-8") as f:
                    json.dump(jobs_data, f, indent=indent, ensure_ascii=False)
                logger.info(f"Exported {len(jobs)} jobs to JSON: {output_path}")
                return {
                    'success': True,
                    'file_path': output_path,
                    'error': None,
                }
            else:
                json_str = json.dumps(jobs_data, indent=indent, ensure_ascii=False)
                return {
                    'success': True,
                    'data': json_str,
                    'error': None,
                }
                
        except Exception as e:
            error_msg = f"Error exporting to JSON: {str(e)}"
            logger.error(error_msg)
            return {
                'success': False,
                'data': None,
                'file_path': None,
                'error': error_msg,
            }

    @staticmethod
    def export_filtered_jobs(
        session: Session,
        format: str = "json",
        output_path: Optional[Path] = None,
        keywords: Optional[str] = None,
        job_title: Optional[str] = None,
        location: Optional[str] = None,
        company: Optional[str] = None,
        platforms: Optional[List[Platform]] = None,
        job_type: Optional[str] = None,
        remote_status: Optional[str] = None,
        salary_min: Optional[float] = None,
        salary_max: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Export filtered jobs to specified format.

        Args:
            session: Database session
            format: Export format ('csv' or 'json')
            output_path: Path to save the file (optional)
            keywords: Filter by keywords
            job_title: Filter by job title
            location: Filter by location
            company: Filter by company
            platforms: Filter by platforms
            job_type: Filter by job type
            remote_status: Filter by remote status
            salary_min: Minimum salary
            salary_max: Maximum salary

        Returns:
            Dictionary with export result
        """
        try:
            # Get filtered jobs
            from db.models import JobType, RemoteStatus
            
            job_type_enum = JobType(job_type) if job_type else None
            remote_enum = RemoteStatus(remote_status) if remote_status else None
            
            jobs = JobService.get_filtered_jobs(
                session=session,
                keywords=keywords,
                job_title=job_title,
                location=location,
                company=company,
                platforms=platforms,
                job_type=job_type_enum,
                remote_status=remote_enum,
                salary_min=salary_min,
                salary_max=salary_max,
            )
            
            # Export based on format
            if format.lower() == "csv":
                return ExportService.export_to_csv(jobs, output_path)
            elif format.lower() == "json":
                return ExportService.export_to_json(jobs, output_path)
            else:
                return {
                    'success': False,
                    'error': f"Unsupported format: {format}",
                }
                
        except Exception as e:
            error_msg = f"Error exporting filtered jobs: {str(e)}"
            logger.error(error_msg)
            return {
                'success': False,
                'error': error_msg,
            }

