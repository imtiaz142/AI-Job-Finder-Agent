"""Cover letter generation API endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from db.database import get_session
from services.job_service import JobService
from services.cover_letter_service import CoverLetterService
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.post("/generate")
async def generate_cover_letter(
    job_id: int = Query(..., description="Job ID to generate cover letter for"),
    user_name: Optional[str] = Query(None, description="User's name"),
    user_skills: Optional[str] = Query(None, description="User's skills"),
    user_resume: Optional[str] = Query(None, description="User's resume text"),
    additional_instructions: Optional[str] = Query(None, description="Additional instructions"),
    save: bool = Query(False, description="Save cover letter to file"),
    format: str = Query("txt", description="File format (txt or json)"),
    session: Session = Depends(get_session),
):
    """Generate a cover letter for a specific job."""
    try:
        job = JobService.get_job_by_id(session, job_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Job with ID {job_id} not found")
        
        service = CoverLetterService()
        
        if save:
            result = service.generate_and_save_cover_letter(
                job=job,
                format=format,
                user_name=user_name,
                user_skills=user_skills,
                user_resume=user_resume,
                additional_instructions=additional_instructions,
            )
        else:
            result = service.generate_cover_letter(
                job=job,
                user_name=user_name,
                user_skills=user_skills,
                user_resume=user_resume,
                additional_instructions=additional_instructions,
            )
        
        if result['success']:
            return {
                "success": True,
                "cover_letter": result['cover_letter'],
                "model": result['model'],
                "tokens_used": result['tokens_used'],
                "generated_at": result['generated_at'].isoformat(),
                "file_path": str(result.get('file_path')) if result.get('file_path') else None,
            }
        else:
            raise HTTPException(status_code=500, detail=result['error'])
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating cover letter: {e}")
        raise HTTPException(status_code=500, detail=str(e))

