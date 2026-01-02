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
    API_URL = "https://remoteok.com/api"

    def __init__(self, platform: Platform = Platform.REMOTEOK):
        """Initialize the RemoteOK scraper."""
        super().__init__(platform)
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "DNT": "1",
            "Connection": "keep-alive",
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
        Build RemoteOK API URL.

        Args:
            query: Search query (used as tags parameter)
            location: Location filter (not used on RemoteOK as all jobs are remote)
            max_results: Maximum number of results

        Returns:
            RemoteOK API URL
        """
        # RemoteOK API uses 'tags' parameter for search
        params = {}
        if query:
            # Use query as tags - RemoteOK API searches tags
            params["tags"] = query.lower()
        
        if params:
            return f"{self.API_URL}?{urlencode(params)}"
        else:
            return self.API_URL

    def _extract_job_from_api(self, job_data: dict) -> Optional[Job]:
        """
        Extract job data from API JSON response.

        Args:
            job_data: Dictionary containing job data from API

        Returns:
            Job object or None if extraction fails
        """
        try:
            # Skip metadata objects
            if "legal" in job_data or "last_updated" in job_data:
                return None
            
            # Extract required fields
            title = job_data.get("position", "").strip()
            if not title:
                return None
            
            company = job_data.get("company", "Unknown Company").strip()
            
            # Get URL - prefer 'url' field, fallback to 'apply_url' or construct from slug
            url = job_data.get("url") or job_data.get("apply_url")
            if not url:
                slug = job_data.get("slug", "")
                if slug:
                    url = f"{self.BASE_URL}/remote-jobs/{slug}"
                else:
                    job_id = job_data.get("id", "")
                    if job_id:
                        url = f"{self.BASE_URL}/remote-jobs/{job_id}"
            
            if not url:
                return None
            
            # Make URL absolute
            if url.startswith("/"):
                url = urljoin(self.BASE_URL, url)
            
            # Extract location
            location = job_data.get("location", "Remote").strip()
            if not location:
                location = "Remote"
            
            # Extract salary
            salary = None
            salary_min = job_data.get("salary_min")
            salary_max = job_data.get("salary_max")
            if salary_min or salary_max:
                if salary_min and salary_max:
                    salary = f"${salary_min:,} - ${salary_max:,}"
                elif salary_min:
                    salary = f"${salary_min:,}+"
                elif salary_max:
                    salary = f"Up to ${salary_max:,}"
            
            # Extract job type from tags
            tags = job_data.get("tags", [])
            job_type = None
            if tags:
                for tag in tags:
                    tag_lower = tag.lower()
                    parsed_type = self._parse_job_type(tag_lower)
                    if parsed_type:
                        job_type = parsed_type
                        break
            
            # RemoteOK is all remote
            remote_status = RemoteStatus.REMOTE
            
            # Extract description
            description = job_data.get("description", "")
            if description:
                # Clean HTML from description
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(description, "lxml")
                description = soup.get_text(separator="\n", strip=True)
            
            # Add tags to description if available
            if tags and description:
                description = f"{description}\n\nTags: {', '.join(tags)}"
            elif tags:
                description = f"Tags: {', '.join(tags)}"
            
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
            self.logger.error(f"Error extracting job data from API: {e}")
            return None

    def _extract_job_data(self, job_element: Any) -> Optional[Job]:
        """
        Extract job data from a job listing element.

        Args:
            job_element: BeautifulSoup element containing job data (now an <a class="job"> element)

        Returns:
            Job object or None if extraction fails
        """
        try:
            # Extract job title using h2[itemprop=title]
            title_elem = job_element.find("h2", {"itemprop": "title"})
            if not title_elem:
                # Fallback: try any h2
                title_elem = job_element.find("h2")
            
            if not title_elem:
                self.logger.debug("Could not find title element")
                return None

            title = title_elem.get_text(strip=True)
            if not title:
                self.logger.debug("Title element is empty")
                return None

            # Extract job URL from the <a> element's href attribute
            url = job_element.get("href")
            if not url:
                self.logger.debug(f"Could not find href for job: {title}")
                return None
            
            # Make URL absolute
            if url.startswith("/"):
                url = urljoin(self.BASE_URL, url)
            elif not url.startswith("http"):
                url = urljoin(self.BASE_URL, f"/{url}")

            # Extract company name using h3[itemprop=name]
            company_elem = job_element.find("h3", {"itemprop": "name"})
            if not company_elem:
                # Fallback: try any h3
                company_elem = job_element.find("h3")
            
            company = company_elem.get_text(strip=True) if company_elem else "Unknown Company"

            # Extract location using div.location or .location
            location_elem = job_element.find("div", class_="location")
            if not location_elem:
                location_elem = job_element.find(class_=re.compile(r"location", re.I))
            if not location_elem:
                location_elem = job_element.find("div", {"class": re.compile(r"location", re.I)})

            location = location_elem.get_text(strip=True) if location_elem else "Remote"

            # Extract tags using div.tags span
            tags_elem = job_element.find("div", class_="tags")
            if not tags_elem:
                tags_elem = job_element.find("div", class_=re.compile(r"tags", re.I))
            
            salary = None
            job_type = None
            tag_texts = []
            
            if tags_elem:
                # Get all span elements within tags
                tag_elements = tags_elem.find_all("span")
                if not tag_elements:
                    # Fallback: try any child elements
                    tag_elements = tags_elem.find_all(["span", "a", "div"])
                
                for tag in tag_elements:
                    tag_text = tag.get_text(strip=True)
                    if not tag_text:
                        continue
                    
                    tag_texts.append(tag_text)
                    tag_lower = tag_text.lower()
                    
                    # Look for salary indicators
                    if not salary and ("$" in tag_text or "k" in tag_lower or "salary" in tag_lower):
                        salary = tag_text
                    
                    # Extract job type from tags
                    if not job_type:
                        parsed_type = self._parse_job_type(tag_lower)
                        if parsed_type:
                            job_type = parsed_type

            # RemoteOK is all remote
            remote_status = RemoteStatus.REMOTE

            # Extract description - collect text from p and div elements under the job block
            description_parts = []
            try:
                # Find all paragraph and div elements within the job element
                desc_elements = job_element.find_all(["p", "div"], recursive=True)
                for elem in desc_elements:
                    # Skip elements that are part of title, company, location, or tags
                    if elem.find_parent("h2") or elem.find_parent("h3") or \
                       "location" in elem.get("class", []) or \
                       "tags" in elem.get("class", []):
                        continue
                    
                    text = elem.get_text(strip=True)
                    if text and text not in [title, company, location] and len(text) > 10:
                        description_parts.append(text)
                
                # If no description found, try getting all text and filtering
                if not description_parts:
                    all_text = job_element.get_text(separator="\n", strip=True)
                    lines = [line.strip() for line in all_text.split("\n") if line.strip()]
                    # Filter out title, company, location, and very short lines
                    for line in lines:
                        if line not in [title, company, location] and len(line) > 10:
                            if not any(tag in line for tag in tag_texts[:3]):  # Skip first few tags
                                description_parts.append(line)
                                if len(description_parts) >= 3:  # Limit to first few meaningful lines
                                    break
            except Exception as e:
                self.logger.debug(f"Error extracting description: {e}")

            description = "\n".join(description_parts) if description_parts else None

            # Add tags to description if available
            if tag_texts and description:
                description = f"{description}\n\nTags: {', '.join(tag_texts)}"
            elif tag_texts:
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

        # RemoteOK now uses <a class="job"> elements
        job_elements = soup.select("a.job")
        
        # Log number of job elements found
        self.logger.info(f"Found {len(job_elements)} job elements on RemoteOK page")

        if not job_elements:
            self.logger.warning("No job elements found with selector 'a.job'. Page structure may have changed.")
            return jobs

        extracted_titles = []
        for job_elem in job_elements:
            try:
                job = self._extract_job_data(job_elem)
                if job:
                    jobs.append(job)
                    extracted_titles.append(job.title)
            except Exception as e:
                self.logger.warning(f"Error processing job element: {e}")
                continue

        # Log extracted job titles
        if extracted_titles:
            self.logger.info(f"Successfully extracted {len(extracted_titles)} jobs. Titles: {', '.join(extracted_titles[:5])}")
            if len(extracted_titles) > 5:
                self.logger.info(f"... and {len(extracted_titles) - 5} more")
        else:
            self.logger.warning("No jobs were successfully extracted from the page")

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
        # Handle empty query
        if not query or not query.strip():
            query = ""  # RemoteOK can handle empty query for all jobs
        
        self.logger.info(f"Searching RemoteOK for: '{query}'")

        def _perform_search() -> List[Job]:
            self._apply_rate_limit()

            try:
                # Build search URL
                search_url = self._build_search_url(query, location, max_results)
                self.logger.debug(f"Fetching: {search_url}")

                # Make request to API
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
                        f"RemoteOK API returned status code {response.status_code}"
                    )

                # Parse JSON response
                try:
                    # Check content type
                    content_type = response.headers.get("Content-Type", "").lower()
                    self.logger.debug(f"Response Content-Type: {content_type}")
                    self.logger.debug(f"Response length: {len(response.content)} bytes")
                    
                    # Check if response is actually JSON
                    if "json" not in content_type and response.text.strip().startswith("<!DOCTYPE"):
                        # Response is HTML, not JSON
                        self.logger.warning(f"RemoteOK API returned HTML instead of JSON. Content-Type: {content_type}")
                        raise ScrapingError("RemoteOK API returned HTML instead of JSON. The API endpoint may have changed.")
                    
                    # Try to parse JSON
                    api_data = response.json()
                except ValueError as e:
                    # Log response details for debugging
                    self.logger.error(f"Failed to parse JSON. Status: {response.status_code}, Content-Type: {content_type}")
                    self.logger.debug(f"Response text preview (first 200 chars): {response.text[:200]}")
                    raise ScrapingError(f"RemoteOK API returned invalid JSON: {e}")

                # Filter out metadata and extract jobs
                jobs = []
                if isinstance(api_data, list):
                    for job_data in api_data:
                        if isinstance(job_data, dict):
                            job = self._extract_job_from_api(job_data)
                            if job:
                                jobs.append(job)
                
                self.logger.info(f"Found {len(jobs)} jobs from RemoteOK API")

                # Limit results if specified
                if max_results and len(jobs) > max_results:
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

