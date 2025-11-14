"""RemoteOK job scraper implementation."""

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


class RemoteOKScraper(BaseScraper):
    """Scraper for RemoteOK job listings."""

    BASE_URL = "https://remoteok.com"
    SEARCH_URL = "https://remoteok.com/remote-dev"

    def __init__(self, platform: Platform = Platform.REMOTEOK):
        """Initialize the RemoteOK scraper."""
        super().__init__(platform)
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        })

    @property
    def name(self) -> str:
        """Get the name of the scraper."""
        return "RemoteOK Scraper"

    def _build_search_url(
        self,
        query: str,
        location: Optional[str] = None,
        max_results: Optional[int] = None,
    ) -> str:
        """
        Build RemoteOK search URL.

        Args:
            query: Search query
            location: Location filter (not used on RemoteOK as all jobs are remote)
            max_results: Maximum number of results

        Returns:
            RemoteOK search URL
        """
        # RemoteOK uses a simple search parameter
        if query:
            params = {"search": query}
            return f"{self.BASE_URL}/remote-dev-jobs?{urlencode(params)}"
        else:
            return f"{self.BASE_URL}/remote-dev-jobs"

    def _extract_job_data(self, job_element: Any) -> Optional[Job]:
        """
        Extract job data from a job listing element.

        Args:
            job_element: BeautifulSoup element containing job data

        Returns:
            Job object or None if extraction fails
        """
        try:
            # RemoteOK uses a table structure with tr elements
            # Extract job title
            title_elem = job_element.find("h2", {"data-id": True})
            if not title_elem:
                title_elem = job_element.find("h2", class_="preventLink")
            if not title_elem:
                title_elem = job_element.find("a", class_="preventLink")

            if not title_elem:
                return None

            title = title_elem.get_text(strip=True)
            if not title:
                return None

            # Extract job URL
            link_elem = job_element.find("a", class_="preventLink")
            if not link_elem:
                link_elem = title_elem if title_elem.name == "a" else title_elem.find("a")

            if link_elem and link_elem.get("href"):
                url = link_elem["href"]
                if url.startswith("/"):
                    url = urljoin(self.BASE_URL, url)
            else:
                # Try to get data-id to build URL
                data_id = job_element.get("data-id") or title_elem.get("data-id")
                if data_id:
                    url = f"{self.BASE_URL}/remote-jobs/{data_id}"
                else:
                    return None

            # Extract company name
            company_elem = job_element.find("h3", class_="companyLink")
            if not company_elem:
                company_elem = job_element.find("a", class_="companyLink")
            if not company_elem:
                company_elem = job_element.find("span", class_="companyLink")

            company = company_elem.get_text(strip=True) if company_elem else "Unknown Company"

            # RemoteOK jobs are all remote, so location is typically "Remote" or company location
            location_elem = job_element.find("div", class_="location")
            if not location_elem:
                location_elem = job_element.find("span", class_="location")

            location = location_elem.get_text(strip=True) if location_elem else "Remote"

            # Extract salary/tags
            tags_elem = job_element.find("div", class_="tags")
            salary = None
            if tags_elem:
                tag_elements = tags_elem.find_all("a", class_="tag")
                for tag in tag_elements:
                    tag_text = tag.get_text(strip=True)
                    # Look for salary indicators
                    if "$" in tag_text or "k" in tag_text.lower() or "salary" in tag_text.lower():
                        salary = tag_text
                        break

            # Extract job type from tags
            job_type = None
            if tags_elem:
                tag_elements = tags_elem.find_all("a", class_="tag")
                for tag in tag_elements:
                    tag_text = tag.get_text(strip=True).lower()
                    parsed_type = self._parse_job_type(tag_text)
                    if parsed_type:
                        job_type = parsed_type
                        break

            # RemoteOK is all remote
            remote_status = RemoteStatus.REMOTE

            # Extract description
            description_elem = job_element.find("td", class_="company_and_position")
            if description_elem:
                # Get all text, excluding title and company
                description_parts = []
                for elem in description_elem.find_all(["p", "div", "span"]):
                    text = elem.get_text(strip=True)
                    if text and text not in [title, company]:
                        description_parts.append(text)
                description = "\n".join(description_parts) if description_parts else None
            else:
                description = None

            # Extract tags as part of description
            if tags_elem and description:
                tag_texts = [tag.get_text(strip=True) for tag in tags_elem.find_all("a", class_="tag")]
                if tag_texts:
                    description = f"{description}\n\nTags: {', '.join(tag_texts)}"
            elif tags_elem:
                tag_texts = [tag.get_text(strip=True) for tag in tags_elem.find_all("a", class_="tag")]
                if tag_texts:
                    description = f"Tags: {', '.join(tag_texts)}"

            return self._create_job(
                title=title,
                company=company,
                url=url,
                salary=salary,
                location=location,
                job_type=job_type,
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

        # RemoteOK uses table rows with data-id attribute
        job_elements = soup.find_all("tr", {"data-id": True})
        if not job_elements:
            # Try alternative selector
            job_elements = soup.find_all("tr", class_="job")

        for job_elem in job_elements:
            # Skip header rows
            if job_elem.find("th"):
                continue

            job = self._extract_job_data(job_elem)
            if job:
                jobs.append(job)

        return jobs

    def search(
        self,
        query: str,
        location: Optional[str] = None,
        max_results: Optional[int] = None,
        **kwargs: Any,
    ) -> List[Job]:
        """
        Search for jobs on RemoteOK.

        Args:
            query: Search query (keywords, job title, etc.)
            location: Optional location filter (ignored as all jobs are remote)
            max_results: Maximum number of results to return
            **kwargs: Additional parameters (e.g., tags, salary_range)

        Returns:
            List of Job objects

        Raises:
            ScrapingError: If scraping fails
            RateLimitError: If rate limit is exceeded
        """
        self.logger.info(f"Searching RemoteOK for: '{query}'")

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
                    raise RateLimitError("RemoteOK rate limit exceeded")

                if response.status_code != 200:
                    raise ScrapingError(
                        f"RemoteOK returned status code {response.status_code}"
                    )

                # Check for blocking/challenges
                if "captcha" in response.text.lower() or "access denied" in response.text.lower():
                    raise RateLimitError("RemoteOK is showing a captcha or blocking request")

                # Parse jobs from HTML
                jobs = self._parse_page(response.text)

                # RemoteOK typically shows all results on one page, but we can limit
                if max_results:
                    jobs = jobs[:max_results]

                self.logger.info(f"Successfully scraped {len(jobs)} jobs from RemoteOK")
                return jobs

            except requests.exceptions.Timeout as e:
                raise ScrapingError(f"Timeout while scraping RemoteOK: {e}") from e
            except requests.exceptions.RequestException as e:
                raise ScrapingError(f"Request error while scraping RemoteOK: {e}") from e
            except RateLimitError:
                raise
            except Exception as e:
                raise ScrapingError(f"Error scraping RemoteOK: {e}") from e

        # Use retry logic from base class
        return self._retry_with_backoff(_perform_search)

