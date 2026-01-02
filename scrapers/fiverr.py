"""Fiverr job scraper implementation."""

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


class FiverrScraper(BaseScraper):
    """Scraper for Fiverr gig listings (jobs/opportunities)."""

    BASE_URL = "https://www.fiverr.com"
    SEARCH_URL = "https://www.fiverr.com/search/gigs"

    def __init__(self, platform: Platform = Platform.FIVERR):
        """Initialize the Fiverr scraper."""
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
        return "Fiverr Scraper"

    def _build_search_url(
        self,
        query: str,
        location: Optional[str] = None,
        max_results: Optional[int] = None,
    ) -> str:
        """
        Build Fiverr search URL.

        Args:
            query: Search query
            location: Location filter (not commonly used on Fiverr as it's remote-focused)
            max_results: Maximum number of results

        Returns:
            Fiverr search URL
        """
        params = {
            "query": query,
        }

        # Fiverr uses pagination
        if max_results:
            params["page"] = 1  # Start with first page

        return f"{self.SEARCH_URL}?{urlencode(params)}"

    def _extract_job_data(self, job_element: Any) -> Optional[Job]:
        """
        Extract job data from a gig listing element.

        Args:
            job_element: BeautifulSoup element containing gig data

        Returns:
            Job object or None if extraction fails
        """
        try:
            # Extract gig title
            title_elem = job_element.find("a", class_="gig-card-layout__title")
            if not title_elem:
                title_elem = job_element.find("h3", class_="gig-card-layout__title")
            if not title_elem:
                title_elem = job_element.find("a", {"data-testid": "gig-title"})

            if not title_elem:
                return None

            title = title_elem.get_text(strip=True)
            if not title:
                return None

            # Extract gig URL
            link_elem = job_element.find("a", class_="gig-card-layout__link")
            if not link_elem:
                link_elem = title_elem if title_elem.name == "a" else title_elem.find("a")

            if link_elem and link_elem.get("href"):
                url = link_elem["href"]
                if url.startswith("/"):
                    url = urljoin(self.BASE_URL, url)
            else:
                return None

            # Extract seller/company name
            company_elem = job_element.find("a", class_="seller-name")
            if not company_elem:
                company_elem = job_element.find("span", class_="seller-name")
            if not company_elem:
                company_elem = job_element.find("div", {"data-testid": "seller-name"})

            company = company_elem.get_text(strip=True) if company_elem else "Unknown Seller"

            # Fiverr is remote, so location is usually seller's country or "Remote"
            location_elem = job_element.find("span", class_="seller-location")
            if not location_elem:
                location_elem = job_element.find("div", {"data-testid": "seller-location"})

            location = location_elem.get_text(strip=True) if location_elem else "Remote"

            # Extract price
            price_elem = job_element.find("span", class_="price")
            if not price_elem:
                price_elem = job_element.find("div", class_="price")
            if not price_elem:
                price_elem = job_element.find("span", {"data-testid": "price"})

            salary = price_elem.get_text(strip=True) if price_elem else None

            # Fiverr gigs are typically contract/freelance work
            job_type = JobType.CONTRACT

            # Fiverr is remote
            remote_status = RemoteStatus.REMOTE

            # Extract description/snippet
            description_elem = job_element.find("p", class_="gig-card-layout__description")
            if not description_elem:
                description_elem = job_element.find("div", class_="gig-card-layout__description")
            if not description_elem:
                description_elem = job_element.find("p", {"data-testid": "gig-description"})

            description = description_elem.get_text(strip=True) if description_elem else None

            # Extract rating and reviews if available
            rating_elem = job_element.find("div", class_="gig-rating")
            if rating_elem:
                rating_text = rating_elem.get_text(strip=True)
                if description:
                    description = f"{description}\n\nRating: {rating_text}"
                elif not description:
                    description = f"Rating: {rating_text}"

            # Extract delivery time if available
            delivery_elem = job_element.find("span", class_="delivery-time")
            if delivery_elem:
                delivery_text = delivery_elem.get_text(strip=True)
                if description:
                    description = f"{description}\nDelivery: {delivery_text}"
                elif not description:
                    description = f"Delivery: {delivery_text}"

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
        Parse gig listings from HTML content.

        Args:
            html: HTML content of the search results page

        Returns:
            List of Job objects
        """
        soup = BeautifulSoup(html, "lxml")
        jobs = []

        # Find gig listing containers
        job_elements = soup.find_all("div", class_="gig-card-layout")
        if not job_elements:
            job_elements = soup.find_all("article", class_="gig-card")
        if not job_elements:
            job_elements = soup.find_all("div", {"data-testid": "gig-card"})
        if not job_elements:
            # Try more generic selectors
            job_elements = soup.find_all("div", class_=re.compile(r"gig|card", re.I))
        
        self.logger.debug(f"Found {len(job_elements)} job elements on Fiverr page")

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
        Search for gigs/jobs on Fiverr.

        Args:
            query: Search query (keywords, service type, etc.)
            location: Optional location filter (not commonly used on Fiverr)
            max_results: Maximum number of results to return
            **kwargs: Additional parameters (e.g., category, price_range)

        Returns:
            List of Job objects

        Raises:
            ScrapingError: If scraping fails
            RateLimitError: If rate limit is exceeded
        """
        # Handle empty query
        if not query or not query.strip():
            query = ""  # Fiverr can handle empty query
        
        self.logger.info(f"Searching Fiverr for: '{query}'")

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
                    raise RateLimitError("Fiverr rate limit exceeded")

                if response.status_code == 403:
                    self.logger.warning("Fiverr returned 403 - bot detection is blocking requests. Fiverr has strict anti-bot measures.")
                    return []  # Return empty list instead of raising error
                
                if response.status_code != 200:
                    raise ScrapingError(
                        f"Fiverr returned status code {response.status_code}"
                    )

                # Check for blocking/challenges
                if "captcha" in response.text.lower() or "access denied" in response.text.lower():
                    self.logger.warning("Fiverr is showing a captcha or blocking request")
                    return []  # Return empty list instead of raising error

                # Parse jobs from HTML
                jobs = self._parse_page(response.text)
                
                # Log if no jobs found
                if not jobs:
                    self.logger.warning(f"No jobs found on Fiverr. Page length: {len(response.text)} chars. This may indicate bot detection or changed page structure.")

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

                self.logger.info(f"Successfully scraped {len(jobs)} jobs from Fiverr")
                return jobs

            except requests.exceptions.Timeout as e:
                raise ScrapingError(f"Timeout while scraping Fiverr: {e}") from e
            except requests.exceptions.RequestException as e:
                raise ScrapingError(f"Request error while scraping Fiverr: {e}") from e
            except RateLimitError:
                raise
            except Exception as e:
                raise ScrapingError(f"Error scraping Fiverr: {e}") from e

        # Use retry logic from base class
        return self._retry_with_backoff(_perform_search)

