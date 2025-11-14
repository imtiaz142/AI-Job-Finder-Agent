"""Unit tests for Upwork scraper."""

import pytest
from unittest.mock import Mock, patch

from db.models import Platform, Job
from scrapers.upwork import UpworkScraper
from scrapers.base import ScrapingError


class TestUpworkScraper:
    """Test cases for UpworkScraper."""

    def test_init(self):
        """Test scraper initialization."""
        scraper = UpworkScraper()
        assert scraper.platform == Platform.UPWORK
        assert scraper.name == "Upwork Scraper"

    def test_build_search_url(self):
        """Test URL building."""
        scraper = UpworkScraper()
        url = scraper._build_search_url("python developer")
        assert "python" in url
        assert scraper.SEARCH_URL in url

    @patch('scrapers.upwork.requests.Session.get')
    def test_search_rate_limit(self, mock_get):
        """Test rate limit handling."""
        scraper = UpworkScraper()
        
        mock_response = Mock()
        mock_response.status_code = 429
        mock_get.return_value = mock_response
        
        # After retries, RateLimitError becomes ScrapingError
        with pytest.raises(ScrapingError):
            scraper.search("python developer")

