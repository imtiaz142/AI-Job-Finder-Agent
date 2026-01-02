# AI Job Finder Agent

An intelligent automation tool for discovering and managing job opportunities across multiple platforms. Automatically searches job boards, filters results, and generates personalized cover letters using AI.

## Features

- **Multi-Platform Job Scraping**: Search jobs from LinkedIn, Indeed, Upwork, Fiverr, RemoteOK, and custom URLs
- **Advanced Filtering**: Filter jobs by keywords, title, location, company, salary, job type, and remote status
- **AI-Powered Cover Letters**: Generate personalized cover letters using OpenAI
- **Scheduled Searches**: Automate job searches with cron-like scheduling
- **Export Options**: Export job listings to CSV or JSON
- **Web Dashboard**: Modern web interface for managing jobs and generating cover letters
- **CLI Interface**: Command-line interface for all operations

## Installation

### Prerequisites

- Python 3.11 or higher
- `uv` package manager (recommended) or `pip`

### Setup

1. Clone the repository:
```bash
git clone https://github.com/imtiaz142/AI-Job-Finder-Agent.git
cd AI-Job-Finder-Agent
```

2. Install dependencies using `uv`:
```bash
uv sync
```

Or using `pip`:
```bash
pip install -e .
```

3. Install Playwright browsers (required for LinkedIn scraping):
```bash
uv run playwright install
```

4. Create a `.env` file from the example:
```bash
cp .env.example .env
```

5. Configure your `.env` file with your settings:
```env
# OpenAI API Key (required for cover letter generation)
OPENAI_API_KEY=your-api-key-here

# Database configuration
DATABASE_URL=sqlite:///./jobs.db

# User profile for cover letters
USER_NAME=Your Name
USER_SKILLS=Python, JavaScript, React
USER_RESUME=Your resume summary here

# Scraping configuration
SCRAPING_TIMEOUT=30
SCRAPING_RETRY_ATTEMPTS=3

# Web server configuration
WEB_HOST=127.0.0.1
WEB_PORT=8000

# Scheduler configuration
SCHEDULER_ENABLED=false
SCHEDULER_TIMEZONE=UTC
```

6. Initialize the database:
```bash
uv run python main.py init
```

## Usage

### CLI Commands

#### Initialize Database
```bash
python main.py init
```

#### Search for Jobs
```bash
# Search all platforms
python main.py search --keywords "Python Developer" --location "New York"

# Search specific platforms
python main.py search --platform linkedin --platform indeed --keywords "Data Scientist"

# Limit results
python main.py search --keywords "Software Engineer" --max-results 20
```

#### List Jobs
```bash
# List all jobs
python main.py list-jobs

# List with filters
python main.py list-jobs --keywords "Python" --location "Remote" --job-type full-time

# Export as JSON
python main.py list-jobs --format json
```

#### Generate Cover Letter
```bash
# Generate for a specific job
python main.py generate-cover-letter 1

# Generate and save to file
python main.py generate-cover-letter 1 --output cover_letter.txt --format txt

# Generate without saving
python main.py generate-cover-letter 1 --no-save
```

#### Export Jobs
```bash
# Export to CSV
python main.py export --format csv --output jobs.csv

# Export to JSON with filters
python main.py export --format json --keywords "Python" --location "New York"
```

#### View Statistics
```bash
python main.py stats
```

#### Schedule Job Searches
```bash
# Add a scheduled search (cron expression)
python main.py schedule add --job-id "daily-python-search" \
  --keywords "Python" \
  --location "Remote" \
  --cron "0 9 * * 1-5"

# Add a scheduled search (interval)
python main.py schedule add --job-id "hourly-search" \
  --keywords "Developer" \
  --interval "every 2 hours"

# List scheduled jobs
python main.py schedule list

# Start scheduler
python main.py schedule start

# Stop scheduler
python main.py schedule stop

# Remove a scheduled job
python main.py schedule remove daily-python-search
```

### Web Interface

1. Start the web server:
```bash
uv run python -m ui.web.main
```

Or using uvicorn directly:
```bash
uvicorn ui.web.main:app --reload
```

2. Open your browser and navigate to:
```
http://localhost:8000
```

3. Access API documentation:
```
http://localhost:8000/docs
```

### API Endpoints

#### Jobs
- `GET /api/jobs` - List jobs with optional filters
- `GET /api/jobs/{id}` - Get a specific job
- `POST /api/jobs/search` - Trigger job search
- `GET /api/jobs/filters/options` - Get available filter options

#### Cover Letters
- `POST /api/cover-letters/generate` - Generate cover letter for a job

#### Export
- `GET /api/export/csv` - Export jobs to CSV
- `GET /api/export/json` - Export jobs to JSON

## Configuration

### Environment Variables

See `.env.example` for all available configuration options. Key settings:

- `OPENAI_API_KEY`: Required for cover letter generation
- `DATABASE_URL`: Database connection string (default: SQLite)
- `USER_NAME`, `USER_SKILLS`, `USER_RESUME`: User profile for cover letters
- `SCRAPING_TIMEOUT`: Request timeout in seconds
- `SCRAPING_RETRY_ATTEMPTS`: Number of retry attempts
- `WEB_HOST`, `WEB_PORT`: Web server configuration
- `SCHEDULER_ENABLED`: Enable/disable scheduler on startup

### Cron Expression Format

Cron expressions use the standard 5-field format:
```
minute hour day month weekday
```

Examples:
- `0 9 * * *` - Every day at 9:00 AM
- `0 9 * * 1-5` - Weekdays at 9:00 AM
- `*/30 * * * *` - Every 30 minutes
- `0 0 1 * *` - First day of every month at midnight

### Interval Strings

Supported formats:
- `every N minutes` / `every N hours` / `every N days`
- `daily at HH:MM` (e.g., `daily at 09:00`)
- `weekly on DAY at HH:MM` (e.g., `weekly on monday at 09:00`)
- `monthly on DAY at HH:MM` (e.g., `monthly on 1 at 09:00`)

## Project Structure

```
prd-project/
├── db/                 # Database models and connection
├── scrapers/           # Job scraping implementations
├── services/           # Business logic (jobs, filters, cover letters, export)
├── ui/                 # User interfaces
│   ├── cli.py         # Command-line interface
│   └── web/           # Web interface
│       ├── main.py    # FastAPI application
│       ├── routes/    # API routes
│       └── static/    # Frontend files
├── scheduler/          # Job scheduling
├── utils/              # Utilities (config, logging)
├── tests/              # Unit tests
└── main.py            # Entry point
```

## Development

### Running Tests

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=. --cov-report=html

# Run specific test file
uv run pytest tests/job_service_test.py
```

### Code Quality

```bash
# Format code
uv run black .

# Lint code
uv run ruff check .

# Type checking
uv run mypy .
```

## Troubleshooting

### Playwright Issues
If LinkedIn scraping fails, ensure Playwright browsers are installed:
```bash
uv run playwright install
```

### OpenAI API Errors
- Verify your API key is set in `.env`
- Check your API quota and rate limits
- Ensure you have sufficient credits

### Database Issues
- Delete `jobs.db` and run `python main.py init` to reset
- Check file permissions on the database file

## License

[Add your license here]

## Contributing

[Add contribution guidelines here]

