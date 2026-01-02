"""Custom URL scraper implementation for various job board formats."""

import re
import time
from typing import List, Optional, Any
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from db.models import Platform, Job, JobType, RemoteStatus
from scrapers.base import BaseScraper, ScrapingError, RateLimitError
from utils.config import get_settings

settings = get_settings()


class CustomScraper(BaseScraper):
    """Generic scraper for custom job board URLs."""

    def __init__(self, platform: Platform = Platform.CUSTOM):
        """Initialize the custom scraper."""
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
        return "Custom URL Scraper"

    def _extract_text_from_element(self, element: Any, selectors: List[str]) -> Optional[str]:
        """
        Try multiple selectors to extract text from an element.

        Args:
            element: BeautifulSoup element to search in
            selectors: List of CSS selectors to try

        Returns:
            Extracted text or None
        """
        for selector in selectors:
            try:
                found = element.select_one(selector)
                if found:
                    text = found.get_text(strip=True)
                    if text:
                        return text
            except Exception:
                continue
        return None

    def _extract_job_data_generic(self, job_element: Any, base_url: str) -> Optional[Job]:
        """
        Extract job data using generic patterns.

        Args:
            job_element: BeautifulSoup element containing job data
            base_url: Base URL for resolving relative links

        Returns:
            Job object or None if extraction fails
        """
        try:
            # Common selectors for job titles
            title_selectors = [
                "h1", "h2", "h3",
                ".job-title", ".title", ".job-title-link",
                "[class*='title']", "[class*='job-title']",
                "a[href*='job']", "a[href*='position']",
            ]
            title = self._extract_text_from_element(job_element, title_selectors)

            if not title:
                # Try finding any heading or link
                heading = job_element.find(["h1", "h2", "h3", "h4"])
                if heading:
                    title = heading.get_text(strip=True)
                else:
                    link = job_element.find("a")
                    if link:
                        title = link.get_text(strip=True)

            if not title:
                return None

            # Extract URL
            url = None
            link = job_element.find("a", href=True)
            if link:
                url = link["href"]
                if url.startswith("/"):
                    url = urljoin(base_url, url)
                elif not url.startswith("http"):
                    url = urljoin(base_url, "/" + url)

            if not url:
                # Try to build URL from title or data attributes
                data_id = job_element.get("data-id") or job_element.get("id")
                if data_id and base_url:
                    url = f"{base_url}/jobs/{data_id}"

            if not url:
                return None

            # Common selectors for company names
            company_selectors = [
                ".company", ".company-name", ".employer",
                "[class*='company']", "[class*='employer']",
                ".client-name", ".organization",
            ]
            company = self._extract_text_from_element(job_element, company_selectors)
            if not company:
                # Try finding company in common patterns
                company_elem = job_element.find(["span", "div"], string=re.compile(r"company|employer", re.I))
                if company_elem:
                    company = company_elem.get_text(strip=True)
                else:
                    company = "Unknown Company"

            # Common selectors for location
            location_selectors = [
                ".location", ".job-location", ".city",
                "[class*='location']", "[class*='city']",
            ]
            location = self._extract_text_from_element(job_element, location_selectors)

            # Common selectors for salary
            salary_selectors = [
                ".salary", ".pay", ".compensation", ".wage",
                "[class*='salary']", "[class*='pay']",
            ]
            salary = self._extract_text_from_element(job_element, salary_selectors)

            # Try to extract job type and remote status from text
            all_text = job_element.get_text().lower()
            job_type = self._parse_job_type(all_text)
            remote_status = self._parse_remote_status(all_text)

            # Common selectors for description
            description_selectors = [
                ".description", ".job-description", ".summary",
                "[class*='description']", "[class*='summary']",
                "p", ".details",
            ]
            description = self._extract_text_from_element(job_element, description_selectors)

            # If no description found, try to get all paragraph text
            if not description:
                paragraphs = job_element.find_all("p")
                if paragraphs:
                    description = "\n".join([p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True)])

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

    def _find_job_containers(self, soup: BeautifulSoup) -> List[Any]:
        """
        Find job listing containers using common patterns.

        Args:
            soup: BeautifulSoup object of the page

        Returns:
            List of job container elements
        """
        job_containers = []

        # Common patterns for job listings
        patterns = [
            ("article", {"class": re.compile(r"job|listing|post", re.I)}),
            ("div", {"class": re.compile(r"job|listing|post|card", re.I)}),
            ("li", {"class": re.compile(r"job|listing|post", re.I)}),
            ("tr", {"class": re.compile(r"job|listing|post", re.I)}),
            ("section", {"class": re.compile(r"job|listing|post", re.I)}),
            ("div", {"data-job": True}),
            ("div", {"data-id": re.compile(r"job|listing", re.I)}),
            ("article", {}),
            ("div", {"class": "card"}),
        ]

        for tag, attrs in patterns:
            try:
                elements = soup.find_all(tag, attrs)
                if elements:
                    job_containers.extend(elements)
            except Exception:
                continue

        # Remove duplicates while preserving order
        seen = set()
        unique_containers = []
        for elem in job_containers:
            elem_id = id(elem)
            if elem_id not in seen:
                seen.add(elem_id)
                unique_containers.append(elem)

        return unique_containers

    def _scrape_url(self, url: str, max_results: Optional[int] = None) -> List[Job]:
        """
        Scrape jobs from a given URL.

        Args:
            url: URL to scrape
            max_results: Maximum number of results to return

        Returns:
            List of Job objects
        """
        self._apply_rate_limit()

        try:
            self.logger.debug(f"Fetching: {url}")
            response = self.session.get(url, timeout=settings.scraping_timeout, allow_redirects=True)

            if response.status_code == 429:
                raise RateLimitError(f"Rate limit exceeded for {url}")

            if response.status_code != 200:
                raise ScrapingError(f"URL returned status code {response.status_code}")

            if "captcha" in response.text.lower() or "access denied" in response.text.lower():
                raise RateLimitError(f"Captcha or access denied for {url}")

            soup = BeautifulSoup(response.text, "lxml")
            base_url = f"{urlparse(url).scheme}://{urlparse(url).netloc}"

            # Try to find job containers
            job_containers = self._find_job_containers(soup)

            if not job_containers:
                self.logger.warning(f"No job containers found on {url}, trying generic extraction")
                # Try to extract from the whole page as a single job listing
                job = self._extract_job_data_generic(soup, base_url)
                if job:
                    return [job]
                return []

            jobs = []
            for container in job_containers[:max_results] if max_results else job_containers:
                job = self._extract_job_data_generic(container, base_url)
                if job:
                    jobs.append(job)

            return jobs

        except requests.exceptions.Timeout as e:
            raise ScrapingError(f"Timeout while scraping {url}: {e}") from e
        except requests.exceptions.RequestException as e:
            raise ScrapingError(f"Request error while scraping {url}: {e}") from e
        except RateLimitError:
            raise
        except Exception as e:
            raise ScrapingError(f"Error scraping {url}: {e}") from e

    def search(
        self,
        query: Optional[str] = None,
        location: Optional[str] = None,
        max_results: Optional[int] = None,
        **kwargs: Any,
    ) -> List[Job]:
        """
        Search for jobs using custom URLs.

        Args:
            query: Can be a search query or a URL to scrape
            location: Optional location filter (may be used in URL building)
            max_results: Maximum number of results to return
            **kwargs: Additional parameters:
                - url: Specific URL to scrape (takes precedence over query)
                - urls: List of URLs to scrape

        Returns:
            List of Job objects

        Raises:
            ScrapingError: If scraping fails
            RateLimitError: If rate limit is exceeded
        """
        # Check if URL(s) are provided in kwargs
        urls = kwargs.get("urls", [])
        if not urls:
            url = kwargs.get("url")
            if url:
                urls = [url]
            elif query.startswith("http://") or query.startswith("https://"):
                # Query is actually a URL
                urls = [query]
            else:
                raise ScrapingError(
                    "Custom scraper requires a URL. Provide 'url' or 'urls' in kwargs, "
                    "or pass a URL as the query parameter."
                )

        self.logger.info(f"Scraping {len(urls)} custom URL(s)")

        def _perform_search() -> List[Job]:
            all_jobs = []
            for url in urls:
                try:
                    jobs = self._scrape_url(url, max_results)
                    all_jobs.extend(jobs)
                    # Small delay between URLs
                    if len(urls) > 1:
                        time.sleep(0.5)
                except Exception as e:
                    self.logger.warning(f"Failed to scrape {url}: {e}")
                    continue

            # Limit total results
            if max_results:
                all_jobs = all_jobs[:max_results]

            self.logger.info(f"Successfully scraped {len(all_jobs)} jobs from custom URL(s)")
            return all_jobs

        # Use retry logic from base class
        return self._retry_with_backoff(_perform_search)

