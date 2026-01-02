"""Command-line interface for the AI Job Finder Agent."""

import json
from pathlib import Path
from typing import Optional, List

import click
from sqlmodel import Session

from db.database import get_session, init_db
from db.models import Platform, JobType, RemoteStatus
from services.job_service import JobService
from services.filter_service import FilterService
from services.cover_letter_service import CoverLetterService
from scrapers.factory import ScraperRegistry, auto_register_scrapers
from scheduler.scheduler import get_scheduler, start_scheduler, shutdown_scheduler
from scheduler.config import SchedulerConfig
from utils.logger import get_logger
from utils.config import get_settings

logger = get_logger(__name__)
settings = get_settings()


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """AI Job Finder Agent - Automate your job search and cover letter generation."""
    pass


@cli.command()
def init():
    """Initialize the database."""
    click.echo("Initializing database...")
    init_db()
    click.echo("[OK] Database initialized successfully!")


@cli.command()
@click.option("--platform", "-p", type=click.Choice([p.value for p in Platform]), multiple=True, help="Platform(s) to search")
@click.option("--keywords", "-k", help="Search keywords")
@click.option("--location", "-l", help="Job location")
@click.option("--max-results", "-n", type=int, default=10, help="Maximum number of results")
@click.option("--save/--no-save", default=True, help="Save results to database")
def search(platform, keywords, location, max_results, save):
    """Search for jobs on specified platforms."""
    if not platform:
        platform = [p.value for p in Platform]
    
    click.echo(f"Searching for jobs on: {', '.join(platform)}")
    if keywords:
        click.echo(f"Keywords: {keywords}")
    if location:
        click.echo(f"Location: {location}")
    
    # Auto-register scrapers
    auto_register_scrapers()
    
    all_jobs = []
    session = next(get_session())
    
    try:
        for platform_name in platform:
            try:
                platform_enum = Platform(platform_name)
                scraper = ScraperRegistry.get(platform_enum)
                
                if not scraper:
                    click.echo(f"[WARN] Scraper for {platform_name} not found, skipping...", err=True)
                    continue
                
                click.echo(f"\nSearching {platform_name}...")
                # Convert keywords to query parameter
                query = keywords or ""
                jobs = scraper.search(query=query, location=location, max_results=max_results)
                
                if jobs:
                    click.echo(f"  Found {len(jobs)} jobs")
                    all_jobs.extend(jobs)
                else:
                    click.echo(f"  No jobs found")
                    
            except Exception as e:
                click.echo(f"  [ERROR] Error searching {platform_name}: {e}", err=True)
                logger.error(f"Error searching {platform_name}: {e}")
        
        if save and all_jobs:
            click.echo(f"\nSaving {len(all_jobs)} jobs to database...")
            stats = JobService.save_scraped_jobs(session, all_jobs)
            click.echo(f"  [OK] Saved: {stats['saved']}")
            click.echo(f"  [SKIP] Skipped: {stats['skipped']}")
            click.echo(f"  [UPDATE] Updated: {stats['updated']}")
            if stats['errors'] > 0:
                click.echo(f"  [ERROR] Errors: {stats['errors']}", err=True)
        
        click.echo(f"\n[OK] Total jobs found: {len(all_jobs)}")
        
    finally:
        session.close()


@cli.command()
@click.option("--keywords", "-k", help="Filter by keywords")
@click.option("--title", "-t", help="Filter by job title")
@click.option("--location", "-l", help="Filter by location")
@click.option("--company", "-c", help="Filter by company")
@click.option("--platform", "-p", type=click.Choice([p.value for p in Platform]), multiple=True, help="Filter by platform(s)")
@click.option("--job-type", type=click.Choice([jt.value for jt in JobType]), help="Filter by job type")
@click.option("--remote", type=click.Choice([rs.value for rs in RemoteStatus]), help="Filter by remote status")
@click.option("--salary-min", type=float, help="Minimum salary")
@click.option("--salary-max", type=float, help="Maximum salary")
@click.option("--limit", type=int, default=20, help="Maximum number of results")
@click.option("--offset", type=int, default=0, help="Number of results to skip")
@click.option("--format", type=click.Choice(["table", "json"]), default="table", help="Output format")
def list_jobs(keywords, title, location, company, platform, job_type, remote, salary_min, salary_max, limit, offset, format):
    """List jobs from the database with optional filters."""
    session = next(get_session())
    
    try:
        # Convert platform strings to enums
        platforms = [Platform(p) for p in platform] if platform else None
        job_type_enum = JobType(job_type) if job_type else None
        remote_enum = RemoteStatus(remote) if remote else None
        
        jobs = JobService.get_filtered_jobs(
            session=session,
            keywords=keywords,
            job_title=title,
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
        
        if format == "json":
            jobs_data = [
                {
                    "id": job.id,
                    "title": job.title,
                    "company": job.company,
                    "platform": job.platform.value,
                    "location": job.location,
                    "salary": job.salary,
                    "job_type": job.job_type.value if job.job_type else None,
                    "remote_status": job.remote_status.value if job.remote_status else None,
                    "url": job.url,
                    "date_scraped": job.date_scraped.isoformat() if job.date_scraped else None,
                }
                for job in jobs
            ]
            click.echo(json.dumps(jobs_data, indent=2))
        else:
            if not jobs:
                click.echo("No jobs found.")
                return
            
            # Table format
            click.echo(f"\nFound {len(jobs)} jobs:\n")
            click.echo(f"{'ID':<5} {'Title':<40} {'Company':<25} {'Platform':<12} {'Location':<20}")
            click.echo("-" * 102)
            
            for job in jobs:
                title = (job.title[:37] + "...") if len(job.title) > 40 else job.title
                company = (job.company[:22] + "...") if len(job.company) > 25 else job.company
                location = job.location[:17] + "..." if job.location and len(job.location) > 20 else (job.location or "N/A")
                click.echo(f"{job.id:<5} {title:<40} {company:<25} {job.platform.value:<12} {location:<20}")
            
            click.echo(f"\nTotal: {len(jobs)} jobs")
        
    finally:
        session.close()


@cli.command()
@click.argument("job_id", type=int)
@click.option("--output", "-o", type=click.Path(), help="Output file path")
@click.option("--format", type=click.Choice(["txt", "json"]), default="txt", help="Output format")
@click.option("--save/--no-save", default=True, help="Save cover letter to file")
def generate_cover_letter(job_id, output, format, save):
    """Generate a cover letter for a specific job."""
    session = next(get_session())
    
    try:
        job = JobService.get_job_by_id(session, job_id)
        if not job:
            click.echo(f"[ERROR] Job with ID {job_id} not found", err=True)
            return
        
        click.echo(f"Generating cover letter for: {job.title} at {job.company}...")
        
        service = CoverLetterService()
        
        if save:
            if output:
                output_path = Path(output)
            else:
                output_path = None
            
            result = service.generate_and_save_cover_letter(
                job=job,
                output_path=output_path,
                format=format,
            )
        else:
            result = service.generate_cover_letter(job=job)
        
        if result['success']:
            click.echo("[OK] Cover letter generated successfully!")
            if save and result.get('file_path'):
                click.echo(f"  Saved to: {result['file_path']}")
            if not save:
                click.echo("\n" + "=" * 80)
                click.echo(result['cover_letter'])
                click.echo("=" * 80)
        else:
            click.echo(f"[ERROR] Failed to generate cover letter: {result['error']}", err=True)
            
    finally:
        session.close()


@cli.command()
@click.option("--format", type=click.Choice(["csv", "json"]), default="json", help="Export format")
@click.option("--output", "-o", type=click.Path(), help="Output file path")
@click.option("--keywords", "-k", help="Filter by keywords")
@click.option("--location", "-l", help="Filter by location")
@click.option("--platform", "-p", type=click.Choice([p.value for p in Platform]), multiple=True, help="Filter by platform(s)")
def export(format, output, keywords, location, platform):
    """Export jobs to CSV or JSON file."""
    session = next(get_session())
    
    try:
        platforms = [Platform(p) for p in platform] if platform else None
        
        jobs = JobService.get_filtered_jobs(
            session=session,
            keywords=keywords,
            location=location,
            platforms=platforms,
        )
        
        if not jobs:
            click.echo("No jobs to export.")
            return
        
        # Generate output path if not provided
        if not output:
            from datetime import datetime
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output = Path("exports") / f"jobs_{timestamp}.{format}"
        else:
            output = Path(output)
        
        output.parent.mkdir(parents=True, exist_ok=True)
        
        if format == "json":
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
            with open(output, "w", encoding="utf-8") as f:
                json.dump(jobs_data, f, indent=2, ensure_ascii=False)
        else:  # CSV
            import csv
            with open(output, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=[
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
        
        click.echo(f"[OK] Exported {len(jobs)} jobs to {output}")
        
    finally:
        session.close()


@cli.command()
def stats():
    """Show database statistics."""
    session = next(get_session())
    
    try:
        total_jobs = JobService.count_jobs(session)
        duplicate_stats = JobService.get_duplicate_statistics(session)
        
        click.echo("\nDatabase Statistics:")
        click.echo(f"  Total jobs: {total_jobs}")
        click.echo(f"  Unique URLs: {duplicate_stats['unique_urls']}")
        click.echo(f"  Duplicate URLs: {duplicate_stats['duplicate_urls']}")
        click.echo(f"  Jobs with duplicates: {duplicate_stats['jobs_with_duplicates']}")
        
        click.echo("\nJobs by Platform:")
        for platform in Platform:
            count = JobService.count_jobs_by_platform(session, platform)
            if count > 0:
                click.echo(f"  {platform.value}: {count}")
        
    finally:
        session.close()


@cli.group()
def schedule():
    """Manage scheduled job searches."""
    pass


@schedule.command()
@click.option("--job-id", "-j", required=True, help="Unique identifier for the scheduled job")
@click.option("--keywords", "-k", help="Search keywords")
@click.option("--location", "-l", help="Job location")
@click.option("--platform", "-p", type=click.Choice([p.value for p in Platform]), multiple=True, help="Platform(s) to search")
@click.option("--cron", help="Cron expression (e.g., '0 9 * * 1-5' for 9 AM weekdays)")
@click.option("--interval", help="Interval string (e.g., 'every 2 hours', 'daily at 09:00')")
@click.option("--max-results", "-n", type=int, default=10, help="Maximum number of results per search")
def add(job_id, keywords, location, platform, cron, interval, max_results):
    """Add a scheduled job search."""
    if not cron and not interval:
        click.echo("[ERROR] Must specify either --cron or --interval", err=True)
        return
    
    if cron and interval:
        click.echo("[ERROR] Cannot specify both --cron and --interval", err=True)
        return
    
    scheduler = get_scheduler()
    
    # Parse schedule
    if cron:
        try:
            SchedulerConfig.parse_cron_expression(cron)
            cron_expression = cron
            interval_minutes = None
            interval_hours = None
            interval_days = None
        except ValueError as e:
            click.echo(f"[ERROR] Invalid cron expression: {e}", err=True)
            return
    else:
        try:
            interval_config = SchedulerConfig.parse_interval(interval)
            cron_expression = interval_config.get("cron_expression")
            interval_minutes = interval_config.get("minutes")
            interval_hours = interval_config.get("hours")
            interval_days = interval_config.get("days")
        except ValueError as e:
            click.echo(f"[ERROR] Invalid interval: {e}", err=True)
            return
    
    # Create search function
    def run_scheduled_search():
        """Function to run for scheduled searches."""
        auto_register_scrapers()
        session = next(get_session())
        
        try:
            platforms_to_search = [Platform(p) for p in platform] if platform else [p for p in Platform]
            all_jobs = []
            
            for platform_enum in platforms_to_search:
                try:
                    scraper = ScraperRegistry.get(platform_enum)
                    if scraper:
                        query = keywords or ""
                        jobs = scraper.search(query=query, location=location, max_results=max_results)
                        if jobs:
                            all_jobs.extend(jobs)
                except Exception as e:
                    logger.error(f"Error in scheduled search for {platform_enum}: {e}")
            
            if all_jobs:
                JobService.save_scraped_jobs(session, all_jobs)
                logger.info(f"Scheduled search completed: found {len(all_jobs)} jobs")
        finally:
            session.close()
    
    # Add job to scheduler
    success = scheduler.add_job_search(
        job_id=job_id,
        search_func=run_scheduled_search,
        cron_expression=cron_expression,
        interval_minutes=interval_minutes,
        interval_hours=interval_hours,
        interval_days=interval_days,
    )
    
    if success:
        click.echo(f"[OK] Scheduled job search added: {job_id}")
        if not scheduler.is_running():
            click.echo("[WARN] Scheduler is not running. Start it with 'schedule start'")
    else:
        click.echo(f"[ERROR] Failed to add scheduled job search: {job_id}", err=True)


@schedule.command()
@click.argument("job_id")
def remove(job_id):
    """Remove a scheduled job search."""
    scheduler = get_scheduler()
    success = scheduler.remove_job_search(job_id)
    
    if success:
        click.echo(f"[OK] Removed scheduled job search: {job_id}")
    else:
        click.echo(f"[ERROR] Failed to remove scheduled job search: {job_id}", err=True)


@schedule.command()
def list():
    """List all scheduled job searches."""
    scheduler = get_scheduler()
    jobs = scheduler.list_jobs()
    
    if not jobs:
        click.echo("No scheduled job searches found.")
        return
    
    click.echo("\nScheduled Job Searches:")
    for job in jobs:
        click.echo(f"  ID: {job['id']}")
        click.echo(f"  Name: {job['name']}")
        click.echo(f"  Next Run: {job['next_run_time'] or 'N/A'}")
        click.echo(f"  Trigger: {job['trigger']}")
        click.echo()


@schedule.command()
def start():
    """Start the scheduler."""
    scheduler = get_scheduler()
    if scheduler.is_running():
        click.echo("Scheduler is already running.")
    else:
        scheduler.start()
        click.echo("[OK] Scheduler started")


@schedule.command()
def stop():
    """Stop the scheduler."""
    scheduler = get_scheduler()
    if not scheduler.is_running():
        click.echo("Scheduler is not running.")
    else:
        scheduler.shutdown()
        click.echo("[OK] Scheduler stopped")


@schedule.command()
@click.argument("job_id")
def show(job_id):
    """Show details of a scheduled job search."""
    scheduler = get_scheduler()
    job = scheduler.get_job(job_id)
    
    if job:
        click.echo(f"\nJob: {job['id']}")
        click.echo(f"  Name: {job['name']}")
        click.echo(f"  Next Run: {job['next_run_time'] or 'N/A'}")
        click.echo(f"  Trigger: {job['trigger']}")
    else:
        click.echo(f"[ERROR] Scheduled job search not found: {job_id}", err=True)


if __name__ == "__main__":
    cli()

