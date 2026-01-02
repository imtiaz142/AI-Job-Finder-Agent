"""Upwork job scraper implementation."""

import re
import time
from typing import List, Optional, Any
from urllib.parse import urlencode, urljoin

import requests
from bs4 import BeautifulSoup

from db.models import Platform, Job, JobType, RemoteStatus
from scrapers.base import BaseScraper, ScrapingError, RateLimitError
from utils.config import get_settings

settings = get_settings()


class UpworkScraper(BaseScraper):
    """Scraper for Upwork job listings."""

    BASE_URL = "https://www.upwork.com"
    SEARCH_URL = "https://www.upwork.com/nx/search/jobs"

    def __init__(self, platform: Platform = Platform.UPWORK):
        """Initialize the Upwork scraper."""
        super().__init__(platform)
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        })

    @property
    def name(self) -> str:
        """Get the name of the scraper."""
        return "Upwork Scraper"

    def _build_search_url(
        self,
        query: str,
        location: Optional[str] = None,
        max_results: Optional[int] = None,
    ) -> str:
        """
        Build Upwork job search URL.

        Args:
            query: Search query
            location: Location filter (not commonly used on Upwork as it's remote-focused)
            max_results: Maximum number of results

        Returns:
            Upwork job search URL
        """
        params = {
            "q": query,
        }

        # Upwork uses pagination with 'page' parameter
        if max_results:
            params["per_page"] = min(max_results, 10)  # Upwork typically shows 10 per page

        return f"{self.SEARCH_URL}?{urlencode(params)}"

    def _extract_job_data(self, job_element: Any) -> Optional[Job]:
        """
        Extract job data from a job listing element.

        Args:
            job_element: BeautifulSoup element containing job data

        Returns:
            Job object or None if extraction fails
        """
        try:
            # Extract job title
            title_elem = job_element.find("h2", class_="job-tile-title")
            if not title_elem:
                title_elem = job_element.find("a", class_="job-title-link")
            if not title_elem:
                title_elem = job_element.find("h3", class_="job-title")

            if not title_elem:
                return None

            title = title_elem.get_text(strip=True)
            if not title:
                return None

            # Extract job URL
            link_elem = job_element.find("a", class_="job-title-link")
            if not link_elem:
                link_elem = title_elem.find("a") if title_elem.name != "a" else title_elem

            if link_elem and link_elem.get("href"):
                url = link_elem["href"]
                if url.startswith("/"):
                    url = urljoin(self.BASE_URL, url)
            else:
                return None

            # Extract client/company name
            company_elem = job_element.find("span", class_="client-name")
            if not company_elem:
                company_elem = job_element.find("a", class_="client-name")
            if not company_elem:
                company_elem = job_element.find("div", class_="client-info")

            company = company_elem.get_text(strip=True) if company_elem else "Unknown Client"

            # Upwork is primarily remote, so location is usually "Remote" or country-based
            location_elem = job_element.find("span", class_="client-location")
            if not location_elem:
                location_elem = job_element.find("strong", class_="client-location")
            if not location_elem:
                location_elem = job_element.find("div", {"data-test": "client-location"})

            location = location_elem.get_text(strip=True) if location_elem else "Remote"

            # Extract budget/salary
            salary_elem = job_element.find("strong", class_="budget")
            if not salary_elem:
                salary_elem = job_element.find("span", class_="budget")
            if not salary_elem:
                salary_elem = job_element.find("div", {"data-test": "budget"})

            salary = salary_elem.get_text(strip=True) if salary_elem else None

            # Extract job type (usually contract/fixed-price/hourly on Upwork)
            job_type_elem = job_element.find("span", class_="job-type")
            if not job_type_elem:
                job_type_elem = job_element.find("strong", class_="job-type")

            job_type_text = job_type_elem.get_text(strip=True) if job_type_elem else ""
            job_type = self._parse_job_type(job_type_text)

            # Upwork jobs are typically remote
            remote_status = RemoteStatus.REMOTE

            # Extract description/snippet
            description_elem = job_element.find("span", class_="job-description")
            if not description_elem:
                description_elem = job_element.find("div", class_="job-description")
            if not description_elem:
                description_elem = job_element.find("p", class_="job-description-text")

            description = description_elem.get_text(strip=True) if description_elem else None

            # Extract skills/tags if available
            skills_elem = job_element.find("div", class_="skills")
            if skills_elem:
                skills = [skill.get_text(strip=True) for skill in skills_elem.find_all("a")]
                if skills and description:
                    description = f"{description}\n\nSkills: {', '.join(skills)}"
                elif skills:
                    description = f"Skills: {', '.join(skills)}"

            return self._create_job(
                title=title,
                company=company,
                url=url,
                salary=salary,
                location=location,
                job_type=job_type or JobType.CONTRACT,  # Default to contract for Upwork
                remote_status=remote_status,
                description=description,
            )

        except Exception as e:
            self.logger.error(f"Error extracting job data: {e}")
            return None

    def _parse_page(self, html: str) -> List[Job]:
        """
        Parse job listings from HTML content.

        Args:
            html: HTML content of the search results page

        Returns:
            List of Job objects
        """
        soup = BeautifulSoup(html, "lxml")
        jobs = []

        # Find job listing containers
        job_elements = soup.find_all("article", class_="job-tile")
        if not job_elements:
            job_elements = soup.find_all("div", class_="job-tile")
        if not job_elements:
            job_elements = soup.find_all("section", {"data-test": "JobTile"})

        for job_elem in job_elements:
            job = self._extract_job_data(job_elem)
            if job:
                jobs.append(job)

        return jobs

    def search(
        self,
        query: Optional[str] = None,
        location: Optional[str] = None,
        max_results: Optional[int] = None,
        **kwargs: Any,
    ) -> List[Job]:
        """
        Search for jobs on Upwork.

        Args:
            query: Search query (keywords, job title, etc.)
            location: Optional location filter (not commonly used on Upwork)
            max_results: Maximum number of results to return
            **kwargs: Additional parameters (e.g., job_type, budget_range)

        Returns:
            List of Job objects

        Raises:
            ScrapingError: If scraping fails
            RateLimitError: If rate limit is exceeded
        """
        # Handle empty query
        if not query or not query.strip():
            query = ""  # Upwork can handle empty query
        
        self.logger.info(f"Searching Upwork for: '{query}'")

        def _perform_search() -> List[Job]:
            self._apply_rate_limit()

            try:
                # Build search URL
                search_url = self._build_search_url(query, location, max_results)
                self.logger.debug(f"Fetching: {search_url}")

                # Make request
                response = self.session.get(
                    search_url,
                    timeout=settings.scraping_timeout,
                    allow_redirects=True,
                )

                # Check for rate limiting or blocking
                if response.status_code == 429:
                    raise RateLimitError("Upwork rate limit exceeded")

                if response.status_code == 403:
                    self.logger.warning("Upwork returned 403 - bot detection is blocking requests. Upwork requires authentication or has strict anti-bot measures.")
                    return []  # Return empty list instead of raising error
                
                if response.status_code != 200:
                    raise ScrapingError(
                        f"Upwork returned status code {response.status_code}"
                    )

                # Check for blocking/challenges
                if "captcha" in response.text.lower() or "access denied" in response.text.lower():
                    raise RateLimitError("Upwork is showing a captcha or blocking request")

                # Check if we need to log in (Upwork sometimes requires authentication)
                if "sign in" in response.text.lower() and "login" in response.text.lower():
                    self.logger.warning("Upwork may require authentication to view job listings")

                # Parse jobs from HTML
                jobs = self._parse_page(response.text)

                # Handle pagination if we need more results
                if max_results and len(jobs) < max_results:
                    page = 2
                    while len(jobs) < max_results and page <= 10:  # Limit to 10 pages
                        self._apply_rate_limit()
                        paginated_url = f"{search_url}&page={page}"
                        self.logger.debug(f"Fetching page {page}: {paginated_url}")

                        paginated_response = self.session.get(
                            paginated_url,
                            timeout=settings.scraping_timeout,
                        )

                        if paginated_response.status_code != 200:
                            break

                        page_jobs = self._parse_page(paginated_response.text)
                        if not page_jobs:
                            break

                        jobs.extend(page_jobs)
                        page += 1

                        # Small delay between pages
                        time.sleep(0.5)

                # Limit to max_results
                if max_results:
                    jobs = jobs[:max_results]

                self.logger.info(f"Successfully scraped {len(jobs)} jobs from Upwork")
                return jobs

            except requests.exceptions.Timeout as e:
                raise ScrapingError(f"Timeout while scraping Upwork: {e}") from e
            except requests.exceptions.RequestException as e:
                raise ScrapingError(f"Request error while scraping Upwork: {e}") from e
            except RateLimitError:
                raise
            except Exception as e:
                raise ScrapingError(f"Error scraping Upwork: {e}") from e

        # Use retry logic from base class
        return self._retry_with_backoff(_perform_search)

