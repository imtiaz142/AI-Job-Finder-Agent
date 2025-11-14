"""Cover letter generation service using OpenAI API."""

import time
import json
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime

from openai import OpenAI, APIError, RateLimitError, APIConnectionError
from utils.logger import get_logger
from utils.config import get_settings
from db.models import Job

logger = get_logger(__name__)
settings = get_settings()


class CoverLetterService:
    """Service for generating cover letters using AI."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """
        Initialize the cover letter service.

        Args:
            api_key: OpenAI API key (defaults to settings.openai_api_key)
            model: OpenAI model to use (defaults to settings.openai_model)
        """
        self.api_key = api_key or settings.openai_api_key
        self.model = model or settings.openai_model
        self.temperature = settings.openai_temperature
        self.max_tokens = settings.openai_max_tokens

        if not self.api_key:
            logger.warning("OpenAI API key not provided. Cover letter generation will fail.")

        self.client = OpenAI(api_key=self.api_key) if self.api_key else None

    def _build_prompt(
        self,
        job: Job,
        user_name: Optional[str] = None,
        user_skills: Optional[str] = None,
        user_resume: Optional[str] = None,
        additional_instructions: Optional[str] = None,
    ) -> str:
        """
        Build the prompt for cover letter generation.

        Args:
            job: Job object with job details
            user_name: User's name
            user_skills: User's skills
            user_resume: User's resume text
            additional_instructions: Additional instructions for customization

        Returns:
            Formatted prompt string
        """
        # Get user info from settings if not provided
        user_name = user_name or settings.user_name or "Applicant"
        user_skills = user_skills or settings.user_skills or ""
        user_resume = user_resume or settings.user_resume or ""

        prompt = f"""Write a professional cover letter for the following job application.

Job Details:
- Position: {job.title}
- Company: {job.company}
- Location: {job.location or 'Not specified'}
- Job Type: {job.job_type.value if job.job_type else 'Not specified'}
- Remote Status: {job.remote_status.value if job.remote_status else 'Not specified'}

Job Description:
{job.description or 'No description provided'}

Applicant Information:
- Name: {user_name}
- Skills: {user_skills}
- Resume Summary: {user_resume[:500] if user_resume else 'Not provided'}

Instructions:
1. Write a professional, personalized cover letter
2. Highlight relevant skills and experience that match the job requirements
3. Show enthusiasm for the position and company
4. Keep it concise (3-4 paragraphs)
5. Use a professional but friendly tone
6. Address the hiring manager or use "Dear Hiring Manager" if name is unknown
"""

        if additional_instructions:
            prompt += f"\nAdditional Instructions:\n{additional_instructions}\n"

        prompt += "\nPlease generate the cover letter now:"

        return prompt

    def generate_cover_letter(
        self,
        job: Job,
        user_name: Optional[str] = None,
        user_skills: Optional[str] = None,
        user_resume: Optional[str] = None,
        additional_instructions: Optional[str] = None,
        retry_attempts: int = 3,
        retry_delay: int = 2,
    ) -> Dict[str, Any]:
        """
        Generate a cover letter for a job application.

        Args:
            job: Job object with job details
            user_name: User's name (optional, uses settings if not provided)
            user_skills: User's skills (optional, uses settings if not provided)
            user_resume: User's resume text (optional, uses settings if not provided)
            additional_instructions: Additional instructions for customization
            retry_attempts: Number of retry attempts for API failures
            retry_delay: Delay between retries in seconds

        Returns:
            Dictionary with:
                - 'success': bool
                - 'cover_letter': str (if successful)
                - 'error': str (if failed)
                - 'model': str
                - 'tokens_used': int (if available)
                - 'generated_at': datetime
        """
        if not self.client:
            error_msg = "OpenAI API key not configured"
            logger.error(error_msg)
            return {
                'success': False,
                'error': error_msg,
                'cover_letter': None,
                'model': self.model,
                'tokens_used': 0,
                'generated_at': datetime.utcnow(),
            }

        # Validate job
        if not job.title or not job.company:
            error_msg = "Job must have title and company"
            logger.error(error_msg)
            return {
                'success': False,
                'error': error_msg,
                'cover_letter': None,
                'model': self.model,
                'tokens_used': 0,
                'generated_at': datetime.utcnow(),
            }

        # Build prompt
        prompt = self._build_prompt(
            job=job,
            user_name=user_name,
            user_skills=user_skills,
            user_resume=user_resume,
            additional_instructions=additional_instructions,
        )

        logger.info(f"Generating cover letter for job: {job.title} at {job.company}")

        # Retry logic for API calls
        last_error = None
        for attempt in range(retry_attempts):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": "You are a professional career advisor who writes compelling, personalized cover letters that help job applicants stand out.",
                        },
                        {
                            "role": "user",
                            "content": prompt,
                        },
                    ],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                )

                cover_letter = response.choices[0].message.content.strip()
                tokens_used = response.usage.total_tokens if response.usage else 0

                logger.info(f"Successfully generated cover letter (tokens: {tokens_used})")

                return {
                    'success': True,
                    'cover_letter': cover_letter,
                    'error': None,
                    'model': self.model,
                    'tokens_used': tokens_used,
                    'generated_at': datetime.utcnow(),
                }

            except RateLimitError as e:
                last_error = f"Rate limit exceeded: {str(e)}"
                logger.warning(f"Rate limit error (attempt {attempt + 1}/{retry_attempts}): {last_error}")
                if attempt < retry_attempts - 1:
                    # Exponential backoff
                    wait_time = retry_delay * (2 ** attempt)
                    logger.info(f"Waiting {wait_time} seconds before retry...")
                    time.sleep(wait_time)

            except APIConnectionError as e:
                last_error = f"API connection error: {str(e)}"
                logger.warning(f"Connection error (attempt {attempt + 1}/{retry_attempts}): {last_error}")
                if attempt < retry_attempts - 1:
                    wait_time = retry_delay * (2 ** attempt)
                    logger.info(f"Waiting {wait_time} seconds before retry...")
                    time.sleep(wait_time)

            except APIError as e:
                last_error = f"OpenAI API error: {str(e)}"
                logger.error(f"API error (attempt {attempt + 1}/{retry_attempts}): {last_error}")
                # Don't retry for non-rate-limit API errors
                break

            except Exception as e:
                last_error = f"Unexpected error: {str(e)}"
                logger.error(f"Unexpected error: {last_error}")
                break

        # All retries failed
        error_msg = last_error or "Unknown error occurred"
        logger.error(f"Failed to generate cover letter after {retry_attempts} attempts: {error_msg}")

        return {
            'success': False,
            'error': error_msg,
            'cover_letter': None,
            'model': self.model,
            'tokens_used': 0,
            'generated_at': datetime.utcnow(),
        }

    def generate_cover_letter_for_job_id(
        self,
        job_id: int,
        session,
        user_name: Optional[str] = None,
        user_skills: Optional[str] = None,
        user_resume: Optional[str] = None,
        additional_instructions: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generate a cover letter for a job by ID.

        Args:
            job_id: Job ID
            session: Database session
            user_name: User's name (optional)
            user_skills: User's skills (optional)
            user_resume: User's resume text (optional)
            additional_instructions: Additional instructions (optional)

        Returns:
            Dictionary with cover letter generation result
        """
        from services.job_service import JobService

        job = JobService.get_job_by_id(session, job_id)
        if not job:
            error_msg = f"Job with ID {job_id} not found"
            logger.error(error_msg)
            return {
                'success': False,
                'error': error_msg,
                'cover_letter': None,
                'model': self.model,
                'tokens_used': 0,
                'generated_at': datetime.utcnow(),
            }

        return self.generate_cover_letter(
            job=job,
            user_name=user_name,
            user_skills=user_skills,
            user_resume=user_resume,
            additional_instructions=additional_instructions,
        )

    def validate_api_key(self) -> bool:
        """
        Validate that the OpenAI API key is configured and working.

        Returns:
            True if API key is valid, False otherwise
        """
        if not self.api_key:
            return False

        if not self.client:
            return False

        try:
            # Make a simple API call to validate the key
            self.client.models.list()
            return True
        except Exception as e:
            logger.warning(f"API key validation failed: {e}")
            return False

    def save_cover_letter(
        self,
        cover_letter: str,
        job: Job,
        output_path: Optional[Path] = None,
        format: str = "txt",
    ) -> Dict[str, Any]:
        """
        Save a generated cover letter to a file.

        Args:
            cover_letter: The cover letter text to save
            job: Job object for metadata
            output_path: Path to save the file (defaults to ./cover_letters/)
            format: File format ('txt' or 'json')

        Returns:
            Dictionary with:
                - 'success': bool
                - 'file_path': Path (if successful)
                - 'error': str (if failed)
        """
        try:
            # Default output directory
            if output_path is None:
                output_dir = Path("./cover_letters")
                output_dir.mkdir(parents=True, exist_ok=True)
                
                # Generate filename from job details
                safe_company = "".join(c for c in job.company if c.isalnum() or c in (' ', '-', '_')).strip()
                safe_title = "".join(c for c in job.title if c.isalnum() or c in (' ', '-', '_')).strip()
                timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
                filename = f"{safe_company}_{safe_title}_{timestamp}.{format}"
                output_path = output_dir / filename
            else:
                # Ensure parent directory exists
                output_path.parent.mkdir(parents=True, exist_ok=True)

            if format == "json":
                # Save as JSON with metadata
                data = {
                    "cover_letter": cover_letter,
                    "job": {
                        "id": job.id,
                        "title": job.title,
                        "company": job.company,
                        "location": job.location,
                        "url": job.url,
                    },
                    "generated_at": datetime.utcnow().isoformat(),
                    "model": self.model,
                }
                with open(output_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
            else:
                # Save as plain text
                with open(output_path, "w", encoding="utf-8") as f:
                    f.write(cover_letter)

            logger.info(f"Cover letter saved to: {output_path}")
            return {
                'success': True,
                'file_path': output_path,
                'error': None,
            }

        except Exception as e:
            error_msg = f"Failed to save cover letter: {str(e)}"
            logger.error(error_msg)
            return {
                'success': False,
                'file_path': None,
                'error': error_msg,
            }

    def generate_and_save_cover_letter(
        self,
        job: Job,
        output_path: Optional[Path] = None,
        format: str = "txt",
        user_name: Optional[str] = None,
        user_skills: Optional[str] = None,
        user_resume: Optional[str] = None,
        additional_instructions: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generate a cover letter and save it to a file.

        Args:
            job: Job object with job details
            output_path: Path to save the file (optional)
            format: File format ('txt' or 'json')
            user_name: User's name (optional)
            user_skills: User's skills (optional)
            user_resume: User's resume text (optional)
            additional_instructions: Additional instructions (optional)

        Returns:
            Dictionary with generation and save results
        """
        # Generate cover letter
        result = self.generate_cover_letter(
            job=job,
            user_name=user_name,
            user_skills=user_skills,
            user_resume=user_resume,
            additional_instructions=additional_instructions,
        )

        if not result['success']:
            return result

        # Save cover letter
        save_result = self.save_cover_letter(
            cover_letter=result['cover_letter'],
            job=job,
            output_path=output_path,
            format=format,
        )

        # Combine results
        result['saved'] = save_result['success']
        result['file_path'] = save_result.get('file_path')
        if not save_result['success']:
            result['save_error'] = save_result.get('error')

        return result

