"""Scraper factory and registry for managing all scrapers."""

from typing import Dict, List, Optional, Type
from utils.logger import get_logger
from db.models import Platform
from scrapers.base import BaseScraper

logger = get_logger(__name__)


class ScraperRegistry:
    """
    Registry for managing and instantiating scrapers.

    This class implements the registry pattern to allow dynamic
    registration and instantiation of scrapers by platform.
    """

    def __init__(self):
        """Initialize the scraper registry."""
        self._scrapers: Dict[Platform, Type[BaseScraper]] = {}
        self._instances: Dict[Platform, BaseScraper] = {}

    def register(self, platform: Platform, scraper_class: Type[BaseScraper]) -> None:
        """
        Register a scraper class for a platform.

        Args:
            platform: The platform this scraper handles
            scraper_class: The scraper class to register

        Raises:
            ValueError: If the scraper class doesn't inherit from BaseScraper
            ValueError: If the platform is already registered
        """
        if not issubclass(scraper_class, BaseScraper):
            raise ValueError(
                f"Scraper class {scraper_class.__name__} must inherit from BaseScraper"
            )

        if platform in self._scrapers:
            logger.warning(
                f"Platform {platform.value} is already registered. "
                f"Overwriting with {scraper_class.__name__}"
            )

        self._scrapers[platform] = scraper_class
        logger.info(f"Registered scraper {scraper_class.__name__} for platform {platform.value}")

    def get(self, platform: Platform, create_instance: bool = True) -> Optional[BaseScraper]:
        """
        Get a scraper instance for a platform.

        Args:
            platform: The platform to get a scraper for
            create_instance: If True, create a new instance if one doesn't exist

        Returns:
            Scraper instance or None if not registered
        """
        if platform not in self._scrapers:
            logger.warning(f"No scraper registered for platform {platform.value}")
            return None

        if create_instance:
            # Return cached instance if available, otherwise create new one
            if platform not in self._instances:
                scraper_class = self._scrapers[platform]
                try:
                    self._instances[platform] = scraper_class(platform)
                    logger.debug(f"Created scraper instance for platform {platform.value}")
                except Exception as e:
                    logger.error(f"Failed to create scraper instance for {platform.value}: {e}")
                    return None

            return self._instances[platform]
        else:
            # Return the class instead of an instance
            return self._scrapers[platform]

    def get_class(self, platform: Platform) -> Optional[Type[BaseScraper]]:
        """
        Get the scraper class for a platform without creating an instance.

        Args:
            platform: The platform to get a scraper class for

        Returns:
            Scraper class or None if not registered
        """
        return self._scrapers.get(platform)

    def is_registered(self, platform: Platform) -> bool:
        """
        Check if a scraper is registered for a platform.

        Args:
            platform: The platform to check

        Returns:
            True if registered, False otherwise
        """
        return platform in self._scrapers

    def get_all_platforms(self) -> List[Platform]:
        """
        Get all registered platforms.

        Returns:
            List of registered platforms
        """
        return list(self._scrapers.keys())

    def get_all_scrapers(self, create_instances: bool = True) -> Dict[Platform, BaseScraper]:
        """
        Get all registered scrapers.

        Args:
            create_instances: If True, create instances for all scrapers

        Returns:
            Dictionary mapping platforms to scraper instances
        """
        if create_instances:
            scrapers = {}
            for platform in self._scrapers.keys():
                scraper = self.get(platform, create_instance=True)
                if scraper:
                    scrapers[platform] = scraper
            return scrapers
        else:
            return {platform: self._scrapers[platform] for platform in self._scrapers.keys()}

    def unregister(self, platform: Platform) -> None:
        """
        Unregister a scraper for a platform.

        Args:
            platform: The platform to unregister
        """
        if platform in self._scrapers:
            del self._scrapers[platform]
            logger.info(f"Unregistered scraper for platform {platform.value}")

        if platform in self._instances:
            del self._instances[platform]

    def clear(self) -> None:
        """Clear all registered scrapers and instances."""
        self._scrapers.clear()
        self._instances.clear()
        logger.info("Cleared all scrapers from registry")


# Global registry instance
_registry = ScraperRegistry()


def register_scraper(platform: Platform, scraper_class: Type[BaseScraper]) -> None:
    """
    Register a scraper class in the global registry.

    Args:
        platform: The platform this scraper handles
        scraper_class: The scraper class to register
    """
    _registry.register(platform, scraper_class)


def get_scraper(platform: Platform, create_instance: bool = True) -> Optional[BaseScraper]:
    """
    Get a scraper instance from the global registry.

    Args:
        platform: The platform to get a scraper for
        create_instance: If True, create a new instance if one doesn't exist

    Returns:
        Scraper instance or None if not registered
    """
    return _registry.get(platform, create_instance=create_instance)


def get_scraper_class(platform: Platform) -> Optional[Type[BaseScraper]]:
    """
    Get a scraper class from the global registry.

    Args:
        platform: The platform to get a scraper class for

    Returns:
        Scraper class or None if not registered
    """
    return _registry.get_class(platform)


def is_scraper_registered(platform: Platform) -> bool:
    """
    Check if a scraper is registered for a platform.

    Args:
        platform: The platform to check

    Returns:
        True if registered, False otherwise
    """
    return _registry.is_registered(platform)


def get_all_platforms() -> List[Platform]:
    """
    Get all registered platforms.

    Returns:
        List of registered platforms
    """
    return _registry.get_all_platforms()


def get_all_scrapers(create_instances: bool = True) -> Dict[Platform, BaseScraper]:
    """
    Get all registered scrapers.

    Args:
        create_instances: If True, create instances for all scrapers

    Returns:
        Dictionary mapping platforms to scraper instances
    """
    return _registry.get_all_scrapers(create_instances=create_instances)


def get_registry() -> ScraperRegistry:
    """
    Get the global scraper registry instance.

    Returns:
        The global ScraperRegistry instance
    """
    return _registry


def auto_register_scrapers() -> None:
    """
    Automatically register all available scrapers.

    This function imports and registers scrapers for all platforms.
    It should be called once at application startup.
    """
    logger.info("Auto-registering scrapers...")

    # Import scrapers (lazy import to avoid circular dependencies)
    try:
        from scrapers.linkedin import LinkedInScraper
        register_scraper(Platform.LINKEDIN, LinkedInScraper)
    except ImportError as e:
        logger.warning(f"Could not import LinkedInScraper: {e}")

    try:
        from scrapers.indeed import IndeedScraper
        register_scraper(Platform.INDEED, IndeedScraper)
    except ImportError as e:
        logger.warning(f"Could not import IndeedScraper: {e}")

    try:
        from scrapers.upwork import UpworkScraper
        register_scraper(Platform.UPWORK, UpworkScraper)
    except ImportError as e:
        logger.warning(f"Could not import UpworkScraper: {e}")

    try:
        from scrapers.fiverr import FiverrScraper
        register_scraper(Platform.FIVERR, FiverrScraper)
    except ImportError as e:
        logger.warning(f"Could not import FiverrScraper: {e}")

    try:
        from scrapers.remoteok import RemoteOKScraper
        register_scraper(Platform.REMOTEOK, RemoteOKScraper)
    except ImportError as e:
        logger.warning(f"Could not import RemoteOKScraper: {e}")

    try:
        from scrapers.custom import CustomScraper
        register_scraper(Platform.CUSTOM, CustomScraper)
    except ImportError as e:
        logger.warning(f"Could not import CustomScraper: {e}")

    logger.info(f"Registered {len(_registry.get_all_platforms())} scrapers")

