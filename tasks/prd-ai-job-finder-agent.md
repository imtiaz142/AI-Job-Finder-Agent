# 1. Introduction / Overview

The AI Job Finder Agent is an intelligent automation tool designed to help users efficiently discover and manage job opportunities across multiple platforms.
It searches job listings, filters them based on user-selected criteria, stores them, and generates AI-powered cover letters customized to each job.

This project aims to simplify and automate the entire job-search workflow for any user, from beginners to professionals.

# 2. Goals

Search multiple job platforms and aggregate results.

Provide flexible filtering: keywords, job titles, location, salary, company, job type, and remote/on-site.

Store all job listings in a local SQLite database.

Generate custom AI-powered cover letters.

Support a web + CLI interface for maximum accessibility.

Offer scheduled auto-run capabilities using a custom cron-like configuration.

# 3. User Stories
3.1 Primary User (Anyone looking for jobs)

As a user, I want the agent to search all major job platforms so I don’t have to manually check each one.

As a user, I want to filter jobs by keywords, title, salary, remote/on-site status, location, company, and job type to find relevant opportunities faster.

As a user, I want the agent to store job results in a local database so I can revisit them anytime.

As a user, I want the AI to write a personalized cover letter for each job so I can apply quickly.

As a user, I want to choose between CLI and Web UI so I can use the tool in the way that is most convenient for me.

As a user, I want the agent to run automatically on a schedule so I never miss new job opportunities.

# 4. Functional Requirements
4.1 Job Search Platforms

The system must search and gather jobs from:

LinkedIn

Indeed

Upwork

Fiverr

RemoteOK

Custom URLs

The system must support adding new job platforms in the future.

4.2 Job Filtering

The system must allow filtering by:

Keywords

Job title

Salary

Remote/on-site status

Location

Company

Job type (full-time, part-time, internship, contract)

4.3 Data Storage

The system must store job listings in a SQLite database.

Each job must include fields:

ID

Title

Company

Platform

URL

Salary

Location

Job type

Description

Date scraped

4.4 Duplicate Handling

The system must allow duplicates (User selected “No” for avoiding duplicates).

However, duplicates may still be identifiable for internal tracking.

4.5 Cover Letter Generation

The system must generate an AI-powered custom cover letter using:

Job description

Company details

User skills/resume

4.6 Interfaces

The system must support both:

CLI (terminal interface)

Web app UI (FastAPI backend + simple frontend)

4.7 Scheduling

The system must support custom scheduling (user-defined intervals).

4.8 Export Options

The system must allow exporting job results to CSV or JSON.

# 5. Non-Goals (Out of Scope)

Automated form-filling or automatic job application.

Integrating with LinkedIn’s private APIs (we will use scraping or public data only).

Resume builder or full portfolio maker.

Processing or parsing full PDF resumes.

Running as a browser extension.

Mobile app version.

# 6. Design Considerations

Simple, clean CLI interface for fast usage.

Web interface with:

Dashboard

Job table

Filters

Cover letter generation modal

Consistent component structure for future expansion.

SQLite chosen for simplicity and local storage.

Agent’s code organized in directories:
/scrapers, /services, /db, /ui, /utils

# 7. Technical Considerations

Use Python + UV project structure.

Use sqlite3 or SQLModel for DB layer.

Use FastAPI for web backend.

Use Playwright or Requests + BeautifulSoup for scraping.

Use OpenAI API (or compatible API) for cover letter generation.

Scheduling via APScheduler or custom cron script.

Clear error handling for blocked scraping or rate limits.

# 8. Success Metrics

Ability to successfully scrape jobs from all selected platforms.

Accurate filtering based on user preferences.

Database stores 100+ jobs without issues.

Cover letters generated with >80% user satisfaction.

Web UI loads job lists in <1 second.

Daily scheduled run successfully updates job list.

# 9. Open Questions

Should the agent support applying to multiple countries automatically?

Do we need resume upload capabilities?

Should cover letters be saved to the database as well?

Should the system offer email notifications?

Should the web UI include user authentication for multiple users?