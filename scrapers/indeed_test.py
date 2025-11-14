"""Unit tests for Indeed scraper."""

import pytest
from unittest.mock import Mock, patch, MagicMock
from bs4 import BeautifulSoup

from db.models import Platform, Job
from scrapers.indeed import IndeedScraper
from scrapers.base import ScrapingError, RateLimitError


class TestIndeedScraper:
    """Test cases for IndeedScraper."""

    def test_init(self):
        """Test scraper initialization."""
        scraper = IndeedScraper()
        assert scraper.platform == Platform.INDEED
        assert scraper.name == "Indeed Scraper"

    def test_build_search_url(self):
        """Test URL building."""
        scraper = IndeedScraper()
        url = scraper._build_search_url("python developer", "New York", 10)
        assert "python+developer" in url or "python%20developer" in url
        assert "New+York" in url or "New%20York" in url

    def test_build_search_url_no_location(self):
        """Test URL building without location."""
        scraper = IndeedScraper()
        url = scraper._build_search_url("python developer")
        assert "python" in url
        assert scraper.SEARCH_URL in url

    @patch('scrapers.indeed.requests.Session.get')
    def test_search_success(self, mock_get):
        """Test successful job search."""
        scraper = IndeedScraper()
        
        # Mock HTML response
        html = """
        <html>
            <body>
                <div data-jk="123">
                    <h2 class="jobTitle"><a data-jk="123">Python Developer</a></h2>
                    <span class="companyName">Test Company</span>
                    <div class="companyLocation">New York, NY</div>
                </div>
            </body>
        </html>
        """
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = html
        mock_get.return_value = mock_response
        
        jobs = scraper.search("python developer", max_results=1)
        
        assert len(jobs) > 0
        assert isinstance(jobs[0], Job)
        mock_get.assert_called_once()

    @patch('scrapers.indeed.requests.Session.get')
    def test_search_rate_limit(self, mock_get):
        """Test rate limit handling."""
        scraper = IndeedScraper()
        
        mock_response = Mock()
        mock_response.status_code = 429
        mock_get.return_value = mock_response
        
        # After retries, RateLimitError becomes ScrapingError
        with pytest.raises(ScrapingError):
            scraper.search("python developer")

    @patch('scrapers.indeed.requests.Session.get')
    def test_search_captcha(self, mock_get):
        """Test captcha detection."""
        scraper = IndeedScraper()
        
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = "<html><body>captcha page</body></html>"
        mock_get.return_value = mock_response
        
        # After retries, RateLimitError becomes ScrapingError
        with pytest.raises(ScrapingError):
            scraper.search("python developer")

    @patch('scrapers.indeed.requests.Session.get')
    def test_search_timeout(self, mock_get):
        """Test timeout handling."""
        scraper = IndeedScraper()
        
        import requests
        mock_get.side_effect = requests.exceptions.Timeout("Timeout")
        
        with pytest.raises(ScrapingError):
            scraper.search("python developer")

    def test_extract_job_data(self):
        """Test job data extraction."""
        scraper = IndeedScraper()
        
        html = """
        <div data-jk="123">
            <h2 class="jobTitle"><a data-jk="123" href="/viewjob?jk=123">Python Developer</a></h2>
            <span class="companyName">Test Company</span>
            <div class="companyLocation">New York, NY</div>
            <span class="salaryText">$100,000 - $150,000</span>
        </div>
        """
        soup = BeautifulSoup(html, "lxml")
        job_elem = soup.find("div", {"data-jk": "123"})
        
        job = scraper._extract_job_data(job_elem)
        
        assert job is not None
        assert job.title == "Python Developer"
        assert job.company == "Test Company"
        assert job.location == "New York, NY"
        assert job.salary == "$100,000 - $150,000"

    def test_parse_page(self):
        """Test page parsing."""
        scraper = IndeedScraper()
        
        html = """
        <html>
            <body>
                <div data-jk="123">
                    <h2 class="jobTitle"><a data-jk="123" href="/viewjob?jk=123">Job 1</a></h2>
                    <span class="companyName">Company 1</span>
                </div>
                <div data-jk="456">
                    <h2 class="jobTitle"><a data-jk="456" href="/viewjob?jk=456">Job 2</a></h2>
                    <span class="companyName">Company 2</span>
                </div>
            </body>
        </html>
        """
        
        jobs = scraper._parse_page(html)
        assert len(jobs) == 2
        assert all(isinstance(job, Job) for job in jobs)

