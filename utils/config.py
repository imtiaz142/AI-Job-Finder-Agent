"""Configuration management with environment variable support."""

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load environment variables from .env file
load_dotenv()


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database configuration
    database_url: str = "sqlite:///./jobs.db"
    database_path: Optional[str] = None

    # OpenAI API configuration
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-3.5-turbo"
    openai_temperature: float = 0.7
    openai_max_tokens: int = 1000

    # User profile for cover letter generation
    user_skills: Optional[str] = None
    user_resume: Optional[str] = None
    user_name: Optional[str] = None
    user_email: Optional[str] = None

    # Scraping configuration
    scraping_timeout: int = 30
    scraping_retry_attempts: int = 3
    scraping_retry_delay: int = 2
    scraping_rate_limit_delay: float = 1.0

    # Playwright configuration
    playwright_headless: bool = True
    playwright_timeout: int = 30000

    # Logging configuration
    log_level: str = "INFO"
    log_file: Optional[str] = None

    # Web server configuration
    web_host: str = "127.0.0.1"
    web_port: int = 8000
    web_reload: bool = False

    # Export configuration
    export_default_format: str = "json"  # json or csv

    # Scheduling configuration
    scheduler_enabled: bool = False
    scheduler_timezone: str = "UTC"

    def get_database_url(self) -> str:
        """Get the database URL, using database_path if provided."""
        if self.database_path:
            db_path = Path(self.database_path)
            db_path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{db_path.absolute()}"
        return self.database_url

    def get_log_file_path(self) -> Optional[Path]:
        """Get the log file path if configured."""
        if self.log_file:
            log_path = Path(self.log_file)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            return log_path
        return None

    def validate_openai_key(self) -> bool:
        """Check if OpenAI API key is configured."""
        return self.openai_api_key is not None and len(self.openai_api_key.strip()) > 0


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get the global settings instance."""
    return settings

