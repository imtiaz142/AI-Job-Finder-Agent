"""Indeed job scraper implementation."""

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


class IndeedScraper(BaseScraper):
    """Scraper for Indeed job listings."""

    BASE_URL = "https://www.indeed.com"
    SEARCH_URL = "https://www.indeed.com/jobs"

    def __init__(self, platform: Platform = Platform.INDEED):
        """Initialize the Indeed scraper."""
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
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Cache-Control": "max-age=0",
        })

    @property
    def name(self) -> str:
        """Get the name of the scraper."""
        return "Indeed Scraper"

    def _build_search_url(
        self,
        query: str,
        location: Optional[str] = None,
        max_results: Optional[int] = None,
    ) -> str:
        """
        Build Indeed job search URL.

        Args:
            query: Search query
            location: Location filter
            max_results: Maximum number of results

        Returns:
            Indeed job search URL
        """
        params = {
            "q": query,
        }

        if location:
            params["l"] = location

        if max_results:
            params["limit"] = min(max_results, 50)  # Indeed typically limits to 50 per page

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
            # Extract job title - updated selectors
            title_elem = job_element.find("h2", class_="jobTitle")
            if not title_elem:
                title_elem = job_element.find("h2", class_=re.compile(r"jobTitle|jobTitleNew", re.I))
            if not title_elem:
                title_elem = job_element.find("h2", {"data-jk": True})
            if not title_elem:
                title_elem = job_element.find("a", {"data-jk": True})
            if not title_elem:
                title_elem = job_element.find("span", {"title": True})
            if not title_elem:
                # Try finding any h2 or a tag with job-related class
                title_elem = job_element.find("h2") or job_element.find("a", href=re.compile(r"/viewjob|/jobs"))

            if not title_elem:
                return None

            title = title_elem.get_text(strip=True) or title_elem.get("title", "").strip()
            if not title:
                return None

            # Extract job URL - updated selectors
            link_elem = job_element.find("a", {"data-jk": True})
            if not link_elem:
                link_elem = job_element.find("a", href=re.compile(r"/viewjob|/jobs"))
            if not link_elem:
                link_elem = title_elem.find("a") if title_elem.name == "h2" else (title_elem if title_elem.name == "a" else None)

            if link_elem and link_elem.get("href"):
                url = link_elem["href"]
                if url.startswith("/"):
                    url = urljoin(self.BASE_URL, url)
            elif job_element.get("data-jk"):
                # Build URL from data-jk attribute
                jk = job_element.get("data-jk")
                url = urljoin(self.BASE_URL, f"/viewjob?jk={jk}")
            else:
                # Try to get data-jk attribute to build URL
                data_jk = job_element.get("data-jk") or link_elem.get("data-jk") if link_elem else None
                if data_jk:
                    url = f"{self.BASE_URL}/viewjob?jk={data_jk}"
                else:
                    return None

            # Extract company name - updated selectors
            company_elem = job_element.find("span", class_="companyName")
            if not company_elem:
                company_elem = job_element.find("span", class_=re.compile(r"companyName|company", re.I))
            if not company_elem:
                company_elem = job_element.find("a", {"data-testid": "company-name"})
            if not company_elem:
                company_elem = job_element.find("span", {"data-testid": "company-name"})
            if not company_elem:
                # Try finding company in various locations
                company_elem = job_element.find("div", class_=re.compile(r"company", re.I))

            company = company_elem.get_text(strip=True) if company_elem else "Unknown Company"

            # Extract location - updated selectors
            location_elem = job_element.find("div", class_="companyLocation")
            if not location_elem:
                location_elem = job_element.find("div", class_=re.compile(r"companyLocation|location", re.I))
            if not location_elem:
                location_elem = job_element.find("div", {"data-testid": "text-location"})
            if not location_elem:
                location_elem = job_element.find("span", class_=re.compile(r"location", re.I))

            location = location_elem.get_text(strip=True) if location_elem else None

            # Extract salary
            salary_elem = job_element.find("span", {"data-testid": "attribute_snippet_testid"})
            if not salary_elem:
                salary_elem = job_element.find("div", class_="salary-snippet")
            if not salary_elem:
                salary_elem = job_element.find("span", class_="salaryText")

            salary = salary_elem.get_text(strip=True) if salary_elem else None

            # Extract job type and remote status from metadata
            metadata_elem = job_element.find("div", class_="metadata")
            if not metadata_elem:
                metadata_elem = job_element.find("div", {"data-testid": "attribute_snippet_testid"})

            metadata_text = metadata_elem.get_text() if metadata_elem else ""

            # Parse remote status
            remote_status = self._parse_remote_status(metadata_text or location or "")

            # Parse job type
            job_type = self._parse_job_type(metadata_text)

            # Extract snippet/description
            snippet_elem = job_element.find("div", class_="job-snippet")
            if not snippet_elem:
                snippet_elem = job_element.find("div", {"data-testid": "job-snippet"})
            if not snippet_elem:
                snippet_elem = job_element.find("span", class_="summary")

            description = snippet_elem.get_text(strip=True) if snippet_elem else None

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

        # Find job listing containers - updated selectors for current Indeed structure
        job_elements = soup.find_all("div", {"data-jk": True})
        if not job_elements:
            # Try alternative selectors for newer Indeed structure
            job_elements = soup.find_all("div", class_="job_seen_beacon")
        if not job_elements:
            # Try job card selectors
            job_elements = soup.find_all("div", class_=re.compile(r"jobCard|job_seen_beacon|slider_item", re.I))
        if not job_elements:
            # Try table-based structure (older format)
            job_elements = soup.find_all("td", {"id": re.compile(r"^job_\d+$")})
        if not job_elements:
            # Try article tags
            job_elements = soup.find_all("article", {"data-jk": True})
        if not job_elements:
            # Last resort: find any element with data-jk attribute
            job_elements = soup.find_all(attrs={"data-jk": True})

        self.logger.debug(f"Found {len(job_elements)} job elements on page")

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
        Search for jobs on Indeed.

        Args:
            query: Search query (keywords, job title, etc.)
            location: Optional location filter
            max_results: Maximum number of results to return
            **kwargs: Additional parameters (e.g., radius, job_type)

        Returns:
            List of Job objects

        Raises:
            ScrapingError: If scraping fails
            RateLimitError: If rate limit is exceeded
        """
        # Handle empty query
        if not query or not query.strip():
            query = "*"  # Indeed accepts * as a wildcard for all jobs
        
        self.logger.info(f"Searching Indeed for: '{query}' (location: {location})")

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
                    raise RateLimitError("Indeed rate limit exceeded")

                if response.status_code == 403:
                    self.logger.warning("Indeed returned 403 - bot detection is blocking requests. Indeed requires more sophisticated anti-bot measures.")
                    return []  # Return empty list instead of raising error
                
                if response.status_code != 200:
                    raise ScrapingError(
                        f"Indeed returned status code {response.status_code}"
                    )

                # Check for blocking/challenges
                if "captcha" in response.text.lower() or "unusual traffic" in response.text.lower():
                    raise RateLimitError("Indeed is showing a captcha or blocking request")

                # Parse jobs from HTML
                jobs = self._parse_page(response.text)

                # Handle pagination if we need more results
                if max_results and len(jobs) < max_results:
                    # Indeed uses pagination with 'start' parameter
                    start = 10  # Indeed typically shows 10-15 jobs per page
                    while len(jobs) < max_results and start < 100:  # Limit to reasonable number
                        self._apply_rate_limit()
                        paginated_url = f"{search_url}&start={start}"
                        self.logger.debug(f"Fetching page {start//10 + 1}: {paginated_url}")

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
                        start += 10

                        # Small delay between pages
                        time.sleep(0.5)

                # Limit to max_results
                if max_results:
                    jobs = jobs[:max_results]

                self.logger.info(f"Successfully scraped {len(jobs)} jobs from Indeed")
                return jobs

            except requests.exceptions.Timeout as e:
                raise ScrapingError(f"Timeout while scraping Indeed: {e}") from e
            except requests.exceptions.RequestException as e:
                raise ScrapingError(f"Request error while scraping Indeed: {e}") from e
            except RateLimitError:
                raise
            except Exception as e:
                raise ScrapingError(f"Error scraping Indeed: {e}") from e

        # Use retry logic from base class
        return self._retry_with_backoff(_perform_search)

