"""Unit tests for Fiverr scraper."""

import pytest
from unittest.mock import Mock, patch

from db.models import Platform
from scrapers.fiverr import FiverrScraper
from scrapers.base import ScrapingError


class TestFiverrScraper:
    """Test cases for FiverrScraper."""

    def test_init(self):
        """Test scraper initialization."""
        scraper = FiverrScraper()
        assert scraper.platform == Platform.FIVERR
        assert scraper.name == "Fiverr Scraper"

    def test_build_search_url(self):
        """Test URL building."""
        scraper = FiverrScraper()
        url = scraper._build_search_url("python developer")
        assert scraper.SEARCH_URL in url

    @patch('scrapers.fiverr.requests.Session.get')
    def test_search_rate_limit(self, mock_get):
        """Test rate limit handling."""
        scraper = FiverrScraper()
        
        mock_response = Mock()
        mock_response.status_code = 429
        mock_get.return_value = mock_response
        
        # After retries, RateLimitError becomes ScrapingError
        with pytest.raises(ScrapingError):
            scraper.search("python developer")

