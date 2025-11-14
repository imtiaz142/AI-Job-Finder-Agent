"""Unit tests for RemoteOK scraper."""

import pytest
from unittest.mock import Mock, patch

from db.models import Platform
from scrapers.remoteok import RemoteOKScraper
from scrapers.base import ScrapingError


class TestRemoteOKScraper:
    """Test cases for RemoteOKScraper."""

    def test_init(self):
        """Test scraper initialization."""
        scraper = RemoteOKScraper()
        assert scraper.platform == Platform.REMOTEOK
        assert scraper.name == "RemoteOK Scraper"

    def test_build_search_url(self):
        """Test URL building."""
        scraper = RemoteOKScraper()
        url = scraper._build_search_url("python developer")
        assert scraper.BASE_URL in url

    @patch('scrapers.remoteok.requests.Session.get')
    def test_search_rate_limit(self, mock_get):
        """Test rate limit handling."""
        scraper = RemoteOKScraper()
        
        mock_response = Mock()
        mock_response.status_code = 429
        mock_get.return_value = mock_response
        
        # After retries, RateLimitError becomes ScrapingError
        with pytest.raises(ScrapingError):
            scraper.search("python developer")

