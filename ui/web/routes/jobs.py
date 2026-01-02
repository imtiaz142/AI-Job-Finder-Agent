"""Job-related API endpoints."""

from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlmodel import Session

from db.database import get_session
from db.models import Platform, JobType, RemoteStatus
from services.job_service import JobService
from services.filter_service import FilterService
from scrapers.factory import get_registry, auto_register_scrapers
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()


class JobSearchRequest(BaseModel):
    """Request model for job search."""
    keywords: Optional[str] = Field(None, description="Search keywords")
    location: Optional[str] = Field(None, description="Job location")
    platforms: Optional[List[str]] = Field(None, description="Platforms to search")
    max_results: Optional[int] = Field(10, ge=1, le=100, description="Maximum number of results")
    
    class Config:
        json_schema_extra = {
            "example": {
                "keywords": "Python Developer",
                "location": "New York",
                "platforms": ["indeed", "linkedin"],
                "max_results": 10
            }
        }


@router.get("/")
async def list_jobs(
    keywords: Optional[str] = Query(None, description="Search keywords"),
    job_title: Optional[str] = Query(None, description="Job title filter"),
    location: Optional[str] = Query(None, description="Location filter"),
    company: Optional[str] = Query(None, description="Company filter"),
    platform: Optional[List[str]] = Query(None, description="Platform filter(s)"),
    job_type: Optional[str] = Query(None, description="Job type filter"),
    remote_status: Optional[str] = Query(None, description="Remote status filter"),
    salary_min: Optional[float] = Query(None, description="Minimum salary"),
    salary_max: Optional[float] = Query(None, description="Maximum salary"),
    limit: Optional[int] = Query(20, ge=1, le=100, description="Maximum results"),
    offset: Optional[int] = Query(0, ge=0, description="Results offset"),
    session: Session = Depends(get_session),
):
    """List jobs with optional filters."""
    try:
        # Convert platform strings to enums
        platforms = None
        if platform:
            try:
                platforms = [Platform(p) for p in platform]
            except ValueError as e:
                raise HTTPException(status_code=400, detail=f"Invalid platform: {e}")
        
        job_type_enum = None
        if job_type:
            try:
                job_type_enum = JobType(job_type)
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid job type: {job_type}")
        
        remote_enum = None
        if remote_status:
            try:
                remote_enum = RemoteStatus(remote_status)
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid remote status: {remote_status}")
        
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
            limit=limit,
            offset=offset,
        )
        
        total_count = JobService.count_filtered_jobs(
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
        
        return {
            "jobs": [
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
            ],
            "total": total_count,
            "limit": limit,
            "offset": offset,
        }
    except Exception as e:
        logger.error(f"Error listing jobs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{job_id}")
async def get_job(job_id: int, session: Session = Depends(get_session)):
    """Get a specific job by ID."""
    job = JobService.get_job_by_id(session, job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job with ID {job_id} not found")
    
    return {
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


@router.post("/search")
async def search_jobs(
    request: JobSearchRequest,
    session: Session = Depends(get_session),
):
    """Trigger job search on specified platforms."""
    try:
        # Extract parameters from request model
        keywords = request.keywords
        location = request.location
        platforms = request.platforms
        max_results = request.max_results or 10
        
        # Default to all platforms if none specified
        if not platforms or len(platforms) == 0:
            platforms = [p.value for p in Platform]
        
        # Auto-register scrapers
        auto_register_scrapers()
        
        all_jobs = []
        errors = []
        
        for platform_name in platforms:
            try:
                platform_enum = Platform(platform_name)
                scraper = get_registry().get(platform_enum)
                
                if not scraper:
                    errors.append(f"Scraper for {platform_name} not found")
                    continue
                
                logger.info(f"Searching {platform_name}...")
                query = keywords or ""
                jobs = scraper.search(query=query, location=location, max_results=max_results)
                
                if jobs:
                    all_jobs.extend(jobs)
                    logger.info(f"Found {len(jobs)} jobs on {platform_name}")
                else:
                    # Log when no jobs found (might be bot detection or no results)
                    logger.warning(f"No jobs found on {platform_name}. This may be due to bot detection, changed page structure, or no matching results.")
                    errors.append(f"{platform_name}: No jobs found (may be blocked by bot detection)")
                    
            except Exception as e:
                error_msg = f"Error searching {platform_name}: {str(e)}"
                logger.error(error_msg)
                errors.append(error_msg)
        
        if all_jobs:
            stats = JobService.save_scraped_jobs(session, all_jobs)
            return {
                "success": True,
                "jobs_found": len(all_jobs),
                "saved": stats['saved'],
                "skipped": stats['skipped'],
                "updated": stats['updated'],
                "errors": stats['errors'],
                "platform_errors": errors,
            }
        else:
            return {
                "success": False,
                "jobs_found": 0,
                "message": "No jobs found",
                "platform_errors": errors,
            }
            
    except Exception as e:
        logger.error(f"Error searching jobs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/filters/options")
async def get_filter_options(session: Session = Depends(get_session)):
    """Get available filter options."""
    try:
        options = FilterService.get_filter_options(session)
        return {
            "platforms": [p.value for p in options['platforms']],
            "job_types": [jt.value for jt in options['job_types']],
            "remote_statuses": [rs.value for rs in options['remote_statuses']],
            "companies": options['companies'],
            "locations": options['locations'],
        }
    except Exception as e:
        logger.error(f"Error getting filter options: {e}")
        raise HTTPException(status_code=500, detail=str(e))

