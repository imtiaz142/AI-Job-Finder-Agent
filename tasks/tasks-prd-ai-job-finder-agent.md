# Task List: AI Job Finder Agent

Based on PRD: `prd-ai-job-finder-agent.md`

## Relevant Files

- `pyproject.toml` - Project configuration with dependencies (FastAPI, SQLModel, Playwright, OpenAI, APScheduler, etc.)
- `scrapers/__init__.py` - Scrapers package initialization
- `scrapers/base.py` - Base scraper abstract class defining common interface
- `scrapers/base.test.py` - Unit tests for base scraper
- `scrapers/linkedin.py` - LinkedIn job scraper implementation
- `scrapers/linkedin.test.py` - Unit tests for LinkedIn scraper
- `scrapers/indeed.py` - Indeed job scraper implementation
- `scrapers/indeed.test.py` - Unit tests for Indeed scraper
- `scrapers/upwork.py` - Upwork job scraper implementation
- `scrapers/upwork.test.py` - Unit tests for Upwork scraper
- `scrapers/fiverr.py` - Fiverr job scraper implementation
- `scrapers/fiverr.test.py` - Unit tests for Fiverr scraper
- `scrapers/remoteok.py` - RemoteOK job scraper implementation
- `scrapers/remoteok.test.py` - Unit tests for RemoteOK scraper
- `scrapers/custom.py` - Custom URL scraper implementation
- `scrapers/custom.test.py` - Unit tests for custom scraper
- `scrapers/factory.py` - Scraper factory/registry for managing all scrapers
- `scrapers/factory.test.py` - Unit tests for scraper factory
- `db/__init__.py` - Database package initialization
- `db/models.py` - SQLModel Job model with all required fields
- `db/models.test.py` - Unit tests for database models
- `db/database.py` - Database connection and initialization logic
- `db/database.test.py` - Unit tests for database operations
- `services/__init__.py` - Services package initialization
  - `services/job_service.py` - Job CRUD operations and database queries
  - `tests/job_service_test.py` - Unit tests for job service
  - `services/filter_service.py` - Job filtering logic (keywords, title, salary, location, etc.)
  - `tests/filter_service_test.py` - Unit tests for filter service
- `services/cover_letter_service.py` - AI cover letter generation service
- `services/cover_letter_service.test.py` - Unit tests for cover letter service
- `services/export_service.py` - Export functionality (CSV/JSON)
- `services/export_service.test.py` - Unit tests for export service
- `utils/__init__.py` - Utilities package initialization
- `utils/config.py` - Configuration management (API keys, settings)
- `utils/logger.py` - Logging setup and utilities
- `utils/helpers.py` - General helper functions
- `ui/__init__.py` - UI package initialization
- `ui/cli.py` - CLI interface using argparse or click
- `ui/cli.test.py` - Unit tests for CLI commands
- `ui/web/__init__.py` - Web UI package initialization
- `ui/web/main.py` - FastAPI application setup and routes
- `ui/web/main.test.py` - Unit tests for FastAPI endpoints
- `ui/web/routes/jobs.py` - Job-related API endpoints
- `ui/web/routes/jobs.test.py` - Unit tests for job routes
- `ui/web/routes/cover_letters.py` - Cover letter generation API endpoints
- `ui/web/routes/cover_letters.test.py` - Unit tests for cover letter routes
- `ui/web/routes/export.py` - Export API endpoints
- `ui/web/routes/export.test.py` - Unit tests for export routes
- `ui/web/static/index.html` - Main frontend HTML page
- `ui/web/static/css/style.css` - Frontend styles
- `ui/web/static/js/app.js` - Frontend JavaScript for dashboard, job table, filters, and cover letter modal
- `scheduler/__init__.py` - Scheduler package initialization
- `scheduler/scheduler.py` - APScheduler setup and job scheduling logic
- `scheduler/scheduler.test.py` - Unit tests for scheduler
- `scheduler/config.py` - Cron-like configuration parser
- `scheduler/config.test.py` - Unit tests for scheduler config
- `main.py` - Main entry point for CLI
- `.env.example` - Example environment variables file
- `.gitignore` - Git ignore file for Python project
- `README.md` - Project documentation and setup instructions
- `tests/conftest.py` - Pytest configuration and fixtures

### Notes

- Unit tests should typically be placed alongside the code files they are testing (e.g., `linkedin.py` and `linkedin.test.py` in the same directory).
- Use `pytest` to run tests. Running without a path executes all tests found by the pytest configuration.
- Environment variables should be stored in `.env` file (not committed to git) for API keys and sensitive configuration.

## Tasks

- [x] 1.0 Project Setup and Database Infrastructure
  - [x] 1.1 Update `pyproject.toml` with all required dependencies (FastAPI, SQLModel, Playwright, requests, beautifulsoup4, openai, apscheduler, python-dotenv, pytest, etc.)
  - [x] 1.2 Create project directory structure: `/scrapers`, `/services`, `/db`, `/ui`, `/utils`, `/scheduler`, `/tests`
  - [x] 1.3 Create `utils/config.py` for configuration management with environment variable support
  - [x] 1.4 Create `utils/logger.py` for centralized logging setup
  - [x] 1.5 Create `db/models.py` with SQLModel Job model including all required fields (ID, Title, Company, Platform, URL, Salary, Location, Job type, Description, Date scraped)
  - [x] 1.6 Create `db/database.py` with SQLite database connection, initialization, and table creation logic
  - [x] 1.7 Create `.env.example` file with template environment variables (API keys, database path, etc.)
  - [x] 1.8 Create `.gitignore` file to exclude `.env`, `__pycache__`, `.db` files, and other common Python artifacts
  - [x] 1.9 Create `tests/conftest.py` with pytest fixtures for database setup/teardown and test utilities

- [x] 2.0 Job Scraping System
  - [x] 2.1 Create `scrapers/base.py` with abstract base class defining common scraper interface (search method, error handling, rate limiting)
  - [x] 2.2 Create `scrapers/factory.py` with scraper registry pattern to manage and instantiate all scrapers
  - [x] 2.3 Implement `scrapers/linkedin.py` with LinkedIn job scraping logic using Playwright or Requests+BeautifulSoup
  - [x] 2.4 Implement `scrapers/indeed.py` with Indeed job scraping logic
  - [x] 2.5 Implement `scrapers/upwork.py` with Upwork job scraping logic
  - [x] 2.6 Implement `scrapers/fiverr.py` with Fiverr job scraping logic
  - [x] 2.7 Implement `scrapers/remoteok.py` with RemoteOK job scraping logic
  - [x] 2.8 Implement `scrapers/custom.py` with generic custom URL scraping logic that can handle various job board formats
  - [x] 2.9 Add error handling for rate limits, blocked requests, and network failures in all scrapers
  - [x] 2.10 Add retry logic and exponential backoff for failed scraping attempts
  - [x] 2.11 Create unit tests for base scraper, factory, and each platform scraper

- [x] 3.0 Job Management and Filtering
  - [x] 3.1 Create `services/job_service.py` with CRUD operations for jobs (create, read, update, delete, list)
  - [x] 3.2 Implement job saving logic that stores scraped jobs in the database with all required fields
  - [x] 3.3 Create `services/filter_service.py` with filtering logic for keywords, job title, salary range, location, company, job type, and remote/on-site status
  - [x] 3.4 Implement duplicate detection logic (optional, for internal tracking only - duplicates are allowed per PRD)
  - [x] 3.5 Add query methods to job service for retrieving filtered job lists
  - [x] 3.6 Implement pagination support for large job result sets
  - [x] 3.7 Create unit tests for job service and filter service with various filter combinations

- [x] 4.0 AI Cover Letter Generation
  - [x] 4.1 Create `services/cover_letter_service.py` with OpenAI API integration (or compatible API)
  - [x] 4.2 Implement cover letter generation logic that uses job description, company details, and user skills/resume
  - [x] 4.3 Create cover letter template/prompt structure for consistent formatting
  - [x] 4.4 Add configuration for user profile/skills/resume (stored in config or database)
  - [x] 4.5 Implement error handling for API failures and rate limits
  - [x] 4.6 Add option to save generated cover letters (optional, based on open questions in PRD)
  - [x] 4.7 Create unit tests for cover letter service with mock API responses

- [x] 4.0 AI Cover Letter Generation

- [x] 5.0 User Interfaces (CLI and Web)
  - [x] 5.1 Create `ui/cli.py` with CLI interface using argparse or click
  - [x] 5.2 Implement CLI commands: search (with platform selection and filters), list jobs, filter jobs, generate cover letter, export
  - [x] 5.3 Update `main.py` to use CLI interface as entry point
  - [x] 5.4 Create `ui/web/main.py` with FastAPI application setup, CORS configuration, and route registration
  - [x] 5.5 Create `ui/web/routes/jobs.py` with API endpoints: GET /jobs (list with filters), GET /jobs/{id}, POST /jobs/search (trigger scraping)
  - [x] 5.6 Create `ui/web/routes/cover_letters.py` with API endpoint: POST /cover-letters/generate (with job_id parameter)
  - [x] 5.7 Create `ui/web/routes/export.py` with API endpoints: GET /export/csv, GET /export/json (with optional filters)
  - [x] 5.8 Create `ui/web/static/index.html` with dashboard layout, job table, filter sidebar, and cover letter modal
  - [x] 5.9 Create `ui/web/static/css/style.css` with modern, clean styling for the web interface
  - [x] 5.10 Create `ui/web/static/js/app.js` with JavaScript for: fetching and displaying jobs, applying filters, triggering searches, generating cover letters, and exporting data
  - [x] 5.11 Add API documentation using FastAPI's automatic OpenAPI/Swagger docs
  - [x] 5.12 Create unit tests for CLI commands and API endpoints

- [x] 6.0 Scheduling and Export Features
  - [x] 6.1 Create `scheduler/config.py` with cron-like configuration parser for user-defined intervals
  - [x] 6.2 Create `scheduler/scheduler.py` with APScheduler setup and job scheduling logic
  - [x] 6.3 Implement scheduled job search that runs scraping based on user configuration
  - [x] 6.4 Add CLI command to configure and manage scheduled jobs
  - [x] 6.5 Create `services/export_service.py` with CSV and JSON export functionality
  - [x] 6.6 Implement export logic that respects filter criteria and formats data appropriately
  - [x] 6.7 Add export functionality to both CLI and web interface
  - [x] 6.8 Create unit tests for scheduler and export service
  - [x] 6.9 Update `README.md` with setup instructions, usage examples, configuration guide, and API documentation

