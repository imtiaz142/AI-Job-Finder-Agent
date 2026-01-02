"""LinkedIn job scraper implementation."""

import re
from typing import List, Optional, Any
from urllib.parse import quote, urlencode

from playwright.sync_api import sync_playwright, Browser, Page, Playwright, TimeoutError as PlaywrightTimeoutError

from db.models import Platform, Job, JobType, RemoteStatus
from scrapers.base import BaseScraper, ScrapingError, RateLimitError
from utils.config import get_settings

settings = get_settings()


class LinkedInScraper(BaseScraper):
    """Scraper for LinkedIn job listings."""

    BASE_URL = "https://www.linkedin.com/jobs/search"

    def __init__(self, platform: Platform = Platform.LINKEDIN):
        """Initialize the LinkedIn scraper."""
        super().__init__(platform)
        self._browser: Optional[Browser] = None
        self._playwright: Optional[Playwright] = None

    @property
    def name(self) -> str:
        """Get the name of the scraper."""
        return "LinkedIn Scraper"

    def _get_browser(self) -> Browser:
        """
        Get or create a browser instance.

        Returns:
            Playwright browser instance
        """
        if self._browser is None:
            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch(
                headless=settings.playwright_headless
            )
        return self._browser

    def _close_browser(self) -> None:
        """Close the browser instance."""
        if self._browser:
            self._browser.close()
            self._browser = None
        if self._playwright:
            self._playwright.stop()
            self._playwright = None

    def _build_search_url(
        self,
        query: str,
        location: Optional[str] = None,
        max_results: Optional[int] = None,
    ) -> str:
        """
        Build LinkedIn job search URL.

        Args:
            query: Search query
            location: Location filter
            max_results: Maximum number of results

        Returns:
            LinkedIn job search URL
        """
        params = {
            "keywords": query,
        }

        if location:
            params["location"] = location

        if max_results:
            params["start"] = 0  # LinkedIn uses pagination with start parameter

        return f"{self.BASE_URL}?{urlencode(params)}"

    def _extract_job_data(self, page: Page, job_element: Any) -> Optional[Job]:
        """
        Extract job data from a job listing element.

        Args:
            page: Playwright page object
            job_element: Job listing element

        Returns:
            Job object or None if extraction fails
        """
        try:
            # Try to extract job title - updated selectors
            title_elem = job_element.query_selector("h3.base-search-card__title, h3.job-search-card__title, a.job-card-list__title")
            if not title_elem:
                title_elem = job_element.query_selector("h3, h2")
            title = title_elem.inner_text().strip() if title_elem else "Unknown Title"

            # Try to extract company name - updated selectors
            company_elem = job_element.query_selector("h4.base-search-card__subtitle, h4.job-search-card__subtitle, a.job-card-container__company-name")
            if not company_elem:
                company_elem = job_element.query_selector("h4, span.job-card-container__primary-description")
            company = company_elem.inner_text().strip() if company_elem else "Unknown Company"

            # Try to extract job URL - updated selectors
            link_elem = job_element.query_selector("a.base-card__full-link, a.job-card-list__title, a.job-card-container__link")
            if not link_elem:
                link_elem = job_element.query_selector("a[href*='/jobs/view']")
            url = link_elem.get_attribute("href") if link_elem else None
            if url and not url.startswith("http"):
                url = f"https://www.linkedin.com{url}"

            # Try to extract location - updated selectors
            location_elem = job_element.query_selector("span.job-search-card__location, span.job-card-container__metadata-item")
            if not location_elem:
                location_elem = job_element.query_selector("span[aria-label*='location'], span.job-card-container__primary-description")
            location = location_elem.inner_text().strip() if location_elem else None

            # Try to extract salary (if available) - updated selectors
            salary_elem = job_element.query_selector("span.job-search-card__salary-info, span.job-card-container__metadata-item--salary")
            if not salary_elem:
                salary_elem = job_element.query_selector("span[aria-label*='salary']")
            salary = salary_elem.inner_text().strip() if salary_elem else None

            # Try to extract metadata for job type and remote status
            metadata_elem = job_element.query_selector("div.base-search-card__metadata")
            metadata_text = metadata_elem.inner_text() if metadata_elem else ""

            # Parse remote status from metadata
            remote_status = self._parse_remote_status(metadata_text)

            # Parse job type from metadata
            job_type = self._parse_job_type(metadata_text)

            # Try to get description (may require clicking into the job)
            description = None
            if link_elem:
                try:
                    # Click to view job details
                    link_elem.click()
                    page.wait_for_timeout(1000)  # Wait for details to load

                    desc_elem = page.query_selector("div.show-more-less-html__markup")
                    if desc_elem:
                        description = desc_elem.inner_text().strip()
                except Exception as e:
                    self.logger.debug(f"Could not extract description: {e}")

            if not url:
                self.logger.warning(f"Could not extract URL for job: {title}")
                return None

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

    def search(
        self,
        query: Optional[str] = None,
        location: Optional[str] = None,
        max_results: Optional[int] = None,
        **kwargs: Any,
    ) -> List[Job]:
        """
        Search for jobs on LinkedIn.

        Args:
            query: Search query (keywords, job title, etc.)
            location: Optional location filter
            max_results: Maximum number of results to return
            **kwargs: Additional parameters (e.g., experience_level, job_type)

        Returns:
            List of Job objects

        Raises:
            ScrapingError: If scraping fails
            RateLimitError: If rate limit is exceeded
        """
        # Handle empty query
        if not query or not query.strip():
            query = ""  # LinkedIn can handle empty query
        
        self.logger.info(f"Searching LinkedIn for: '{query}' (location: {location})")

        def _perform_search() -> List[Job]:
            self._apply_rate_limit()

            browser = self._get_browser()
            page = browser.new_page()

            try:
                # Set timeout
                page.set_default_timeout(settings.playwright_timeout)

                # Build and navigate to search URL
                search_url = self._build_search_url(query, location, max_results)
                self.logger.debug(f"Navigating to: {search_url}")

                # Use domcontentloaded instead of networkidle for faster loading
                try:
                    page.goto(search_url, wait_until="domcontentloaded", timeout=20000)
                except PlaywrightTimeoutError:
                    self.logger.warning("LinkedIn page load timeout - trying to continue anyway")
                    # Continue and try to extract what we can

                # Check for rate limiting or blocking
                page_content = page.content()
                if "challenge" in page_content.lower() or "captcha" in page_content.lower() or "sign in" in page_content.lower():
                    self.logger.warning("LinkedIn is showing a challenge/captcha or requires sign-in. LinkedIn has strict anti-bot measures.")
                    return []  # Return empty list instead of raising error

                # Wait for job listings to load - updated selectors
                try:
                    # Try multiple selector patterns
                    page.wait_for_selector("ul.jobs-search__results-list, ul.scaffold-layout__list-container, div.jobs-search-results-list", timeout=10000)
                except PlaywrightTimeoutError:
                    self.logger.warning("Job listings did not load in time, trying alternative selectors")
                    # Continue anyway, might still find some jobs

                # Extract job listings - updated selectors for current LinkedIn structure
                job_elements = page.query_selector_all("li.jobs-search-results__list-item")
                if not job_elements:
                    job_elements = page.query_selector_all("div.job-search-card, div.base-card")
                if not job_elements:
                    job_elements = page.query_selector_all("li[data-occludable-job-id]")
                if not job_elements:
                    job_elements = page.query_selector_all("div.scaffold-layout__list-item")

                if not job_elements:
                    self.logger.warning("No job listings found on page")
                    # Check if we need to scroll or if there are no results
                    if "no results" in page_content.lower():
                        return []

                jobs = []
                results_to_get = max_results or len(job_elements)

                for i, job_elem in enumerate(job_elements[:results_to_get]):
                    try:
                        job = self._extract_job_data(page, job_elem)
                        if job:
                            jobs.append(job)
                            self.logger.debug(f"Extracted job: {job.title} at {job.company}")
                    except Exception as e:
                        self.logger.warning(f"Error extracting job {i+1}: {e}")
                        continue

                self.logger.info(f"Successfully scraped {len(jobs)} jobs from LinkedIn")
                return jobs

            except RateLimitError:
                raise
            except PlaywrightTimeoutError as e:
                raise ScrapingError(f"Timeout while scraping LinkedIn: {e}") from e
            except Exception as e:
                raise ScrapingError(f"Error scraping LinkedIn: {e}") from e
            finally:
                page.close()

        # Use retry logic from base class
        return self._retry_with_backoff(_perform_search)

    def __del__(self):
        """Cleanup: close browser on deletion."""
        self._close_browser()

