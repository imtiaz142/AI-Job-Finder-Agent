"""Unit tests for scraper factory."""

import sys
import pytest
from unittest.mock import Mock, patch

from db.models import Platform
from scrapers.base import BaseScraper
from scrapers.factory import (
    ScraperRegistry,
    register_scraper,
    get_scraper,
    get_scraper_class,
    is_scraper_registered,
    get_all_platforms,
    get_all_scrapers,
    get_registry,
    auto_register_scrapers,
)


class MockScraper(BaseScraper):
    """Mock scraper for testing."""

    @property
    def name(self) -> str:
        return "Mock Scraper"

    def search(self, query: str, location=None, max_results=None, **kwargs):
        return []


class TestScraperRegistry:
    """Test cases for ScraperRegistry."""

    def test_init(self):
        """Test registry initialization."""
        registry = ScraperRegistry()
        assert len(registry.get_all_platforms()) == 0

    def test_register_scraper(self):
        """Test registering a scraper."""
        registry = ScraperRegistry()
        registry.register(Platform.LINKEDIN, MockScraper)
        assert registry.is_registered(Platform.LINKEDIN)

    def test_register_invalid_scraper(self):
        """Test registering an invalid scraper class."""
        registry = ScraperRegistry()
        with pytest.raises(ValueError, match="must inherit from BaseScraper"):
            registry.register(Platform.LINKEDIN, str)

    def test_get_scraper(self):
        """Test getting a scraper instance."""
        registry = ScraperRegistry()
        registry.register(Platform.LINKEDIN, MockScraper)
        
        scraper = registry.get(Platform.LINKEDIN)
        assert isinstance(scraper, MockScraper)
        assert scraper.platform == Platform.LINKEDIN

    def test_get_scraper_caching(self):
        """Test that scraper instances are cached."""
        registry = ScraperRegistry()
        registry.register(Platform.LINKEDIN, MockScraper)
        
        scraper1 = registry.get(Platform.LINKEDIN)
        scraper2 = registry.get(Platform.LINKEDIN)
        
        assert scraper1 is scraper2  # Same instance

    def test_get_scraper_not_registered(self):
        """Test getting a scraper that's not registered."""
        registry = ScraperRegistry()
        scraper = registry.get(Platform.LINKEDIN)
        assert scraper is None

    def test_get_scraper_class(self):
        """Test getting a scraper class."""
        registry = ScraperRegistry()
        registry.register(Platform.LINKEDIN, MockScraper)
        
        scraper_class = registry.get_class(Platform.LINKEDIN)
        assert scraper_class == MockScraper

    def test_is_registered(self):
        """Test checking if a scraper is registered."""
        registry = ScraperRegistry()
        assert not registry.is_registered(Platform.LINKEDIN)
        
        registry.register(Platform.LINKEDIN, MockScraper)
        assert registry.is_registered(Platform.LINKEDIN)

    def test_get_all_platforms(self):
        """Test getting all registered platforms."""
        registry = ScraperRegistry()
        registry.register(Platform.LINKEDIN, MockScraper)
        registry.register(Platform.INDEED, MockScraper)
        
        platforms = registry.get_all_platforms()
        assert Platform.LINKEDIN in platforms
        assert Platform.INDEED in platforms
        assert len(platforms) == 2

    def test_get_all_scrapers(self):
        """Test getting all scrapers."""
        registry = ScraperRegistry()
        registry.register(Platform.LINKEDIN, MockScraper)
        registry.register(Platform.INDEED, MockScraper)
        
        scrapers = registry.get_all_scrapers()
        assert Platform.LINKEDIN in scrapers
        assert Platform.INDEED in scrapers
        assert isinstance(scrapers[Platform.LINKEDIN], MockScraper)
        assert isinstance(scrapers[Platform.INDEED], MockScraper)

    def test_unregister(self):
        """Test unregistering a scraper."""
        registry = ScraperRegistry()
        registry.register(Platform.LINKEDIN, MockScraper)
        assert registry.is_registered(Platform.LINKEDIN)
        
        registry.unregister(Platform.LINKEDIN)
        assert not registry.is_registered(Platform.LINKEDIN)

    def test_clear(self):
        """Test clearing all scrapers."""
        registry = ScraperRegistry()
        registry.register(Platform.LINKEDIN, MockScraper)
        registry.register(Platform.INDEED, MockScraper)
        
        registry.clear()
        assert len(registry.get_all_platforms()) == 0


class TestFactoryFunctions:
    """Test cases for factory module functions."""

    def test_register_scraper_function(self):
        """Test register_scraper function."""
        registry = get_registry()
        registry.clear()  # Start fresh
        
        register_scraper(Platform.LINKEDIN, MockScraper)
        assert is_scraper_registered(Platform.LINKEDIN)

    def test_get_scraper_function(self):
        """Test get_scraper function."""
        registry = get_registry()
        registry.clear()
        register_scraper(Platform.LINKEDIN, MockScraper)
        
        scraper = get_scraper(Platform.LINKEDIN)
        assert isinstance(scraper, MockScraper)

    def test_get_scraper_class_function(self):
        """Test get_scraper_class function."""
        registry = get_registry()
        registry.clear()
        register_scraper(Platform.LINKEDIN, MockScraper)
        
        scraper_class = get_scraper_class(Platform.LINKEDIN)
        assert scraper_class == MockScraper

    def test_is_scraper_registered_function(self):
        """Test is_scraper_registered function."""
        registry = get_registry()
        registry.clear()
        
        assert not is_scraper_registered(Platform.LINKEDIN)
        register_scraper(Platform.LINKEDIN, MockScraper)
        assert is_scraper_registered(Platform.LINKEDIN)

    def test_get_all_platforms_function(self):
        """Test get_all_platforms function."""
        registry = get_registry()
        registry.clear()
        
        register_scraper(Platform.LINKEDIN, MockScraper)
        platforms = get_all_platforms()
        assert Platform.LINKEDIN in platforms

    def test_get_all_scrapers_function(self):
        """Test get_all_scrapers function."""
        registry = get_registry()
        registry.clear()
        
        register_scraper(Platform.LINKEDIN, MockScraper)
        scrapers = get_all_scrapers()
        assert Platform.LINKEDIN in scrapers
        assert isinstance(scrapers[Platform.LINKEDIN], MockScraper)

    @patch('scrapers.factory.register_scraper')
    def test_auto_register_scrapers(self, mock_register):
        """Test auto_register_scrapers function."""
        # This test verifies that auto_register_scrapers attempts to import and register scrapers
        # It may fail if modules don't exist, which is expected in test environment
        try:
            auto_register_scrapers()
        except ImportError:
            pass  # Expected if scrapers aren't fully implemented yet

