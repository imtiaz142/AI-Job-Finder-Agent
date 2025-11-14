"""Unit tests for LinkedIn scraper."""

import pytest
from unittest.mock import Mock, patch, MagicMock

from db.models import Platform, Job
from scrapers.linkedin import LinkedInScraper
from scrapers.base import ScrapingError, RateLimitError


class TestLinkedInScraper:
    """Test cases for LinkedInScraper."""

    def test_init(self):
        """Test scraper initialization."""
        scraper = LinkedInScraper()
        assert scraper.platform == Platform.LINKEDIN
        assert scraper.name == "LinkedIn Scraper"
        assert scraper._browser is None
        assert scraper._playwright is None

    def test_build_search_url(self):
        """Test URL building."""
        scraper = LinkedInScraper()
        url = scraper._build_search_url("python developer", "New York", 10)
        assert "python" in url
        assert scraper.BASE_URL in url

    def test_close_browser(self):
        """Test browser cleanup."""
        scraper = LinkedInScraper()
        # Should not raise even if browser not initialized
        scraper._close_browser()
        assert scraper._browser is None
        assert scraper._playwright is None

    @patch('scrapers.linkedin.sync_playwright')
    def test_get_browser(self, mock_playwright):
        """Test browser creation."""
        scraper = LinkedInScraper()
        
        mock_browser = Mock()
        mock_playwright_instance = Mock()
        mock_playwright_instance.chromium.launch.return_value = mock_browser
        mock_playwright.return_value.start.return_value = mock_playwright_instance
        
        browser = scraper._get_browser()
        
        assert browser == mock_browser
        assert scraper._browser == mock_browser

    def test_name_property(self):
        """Test name property."""
        scraper = LinkedInScraper()
        assert scraper.name == "LinkedIn Scraper"

