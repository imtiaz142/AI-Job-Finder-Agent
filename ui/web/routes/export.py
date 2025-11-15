"""Export API endpoints."""

import json
from typing import Optional, List
from io import StringIO

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlmodel import Session

from db.database import get_session
from db.models import Platform
from services.job_service import JobService
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.get("/csv")
async def export_csv(
    keywords: Optional[str] = Query(None, description="Filter by keywords"),
    location: Optional[str] = Query(None, description="Filter by location"),
    platform: Optional[List[str]] = Query(None, description="Filter by platform(s)"),
    session: Session = Depends(get_session),
):
    """Export jobs to CSV format."""
    try:
        import csv
        
        platforms = None
        if platform:
            try:
                platforms = [Platform(p) for p in platform]
            except ValueError as e:
                raise HTTPException(status_code=400, detail=f"Invalid platform: {e}")
        
        jobs = JobService.get_filtered_jobs(
            session=session,
            keywords=keywords,
            location=location,
            platforms=platforms,
        )
        
        # Create CSV in memory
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
        
        output.seek(0)
        
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=jobs_export.csv"}
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error exporting CSV: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/json")
async def export_json(
    keywords: Optional[str] = Query(None, description="Filter by keywords"),
    location: Optional[str] = Query(None, description="Filter by location"),
    platform: Optional[List[str]] = Query(None, description="Filter by platform(s)"),
    session: Session = Depends(get_session),
):
    """Export jobs to JSON format."""
    try:
        platforms = None
        if platform:
            try:
                platforms = [Platform(p) for p in platform]
            except ValueError as e:
                raise HTTPException(status_code=400, detail=f"Invalid platform: {e}")
        
        jobs = JobService.get_filtered_jobs(
            session=session,
            keywords=keywords,
            location=location,
            platforms=platforms,
        )
        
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
        
        json_str = json.dumps(jobs_data, indent=2, ensure_ascii=False)
        
        return StreamingResponse(
            iter([json_str]),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=jobs_export.json"}
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error exporting JSON: {e}")
        raise HTTPException(status_code=500, detail=str(e))

