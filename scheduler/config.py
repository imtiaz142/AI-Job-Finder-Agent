"""Cron-like configuration parser for job scheduling."""

import re
from typing import Optional, Dict, Any
from datetime import datetime

from utils.logger import get_logger

logger = get_logger(__name__)


class SchedulerConfig:
    """Parser for cron-like scheduling configuration."""

    # Cron field patterns
    MINUTE_PATTERN = r"^(\*|([0-5]?[0-9])(-([0-5]?[0-9]))?(\/([0-5]?[0-9]))?)$"
    HOUR_PATTERN = r"^(\*|([01]?[0-9]|2[0-3])(-([01]?[0-9]|2[0-3]))?(\/([01]?[0-9]|2[0-3]))?)$"
    DAY_PATTERN = r"^(\*|([1-9]|[12][0-9]|3[01])(-([1-9]|[12][0-9]|3[01]))?(\/([1-9]|[12][0-9]|3[01]))?)$"
    MONTH_PATTERN = r"^(\*|([1-9]|1[0-2])(-([1-9]|1[0-2]))?(\/([1-9]|1[0-2]))?)$"
    WEEKDAY_PATTERN = r"^(\*|([0-6])(-([0-6]))?(\/([0-6]))?)$"

    @staticmethod
    def parse_cron_expression(cron_str: str) -> Dict[str, Any]:
        """
        Parse a cron expression into its components.

        Format: "minute hour day month weekday"
        Example: "0 9 * * 1-5" (9 AM every weekday)

        Args:
            cron_str: Cron expression string

        Returns:
            Dictionary with parsed cron fields

        Raises:
            ValueError: If cron expression is invalid
        """
        parts = cron_str.strip().split()
        if len(parts) != 5:
            raise ValueError(f"Invalid cron expression: expected 5 fields, got {len(parts)}")

        minute, hour, day, month, weekday = parts

        # Validate each field
        if not re.match(SchedulerConfig.MINUTE_PATTERN, minute):
            raise ValueError(f"Invalid minute field: {minute}")
        if not re.match(SchedulerConfig.HOUR_PATTERN, hour):
            raise ValueError(f"Invalid hour field: {hour}")
        if not re.match(SchedulerConfig.DAY_PATTERN, day):
            raise ValueError(f"Invalid day field: {day}")
        if not re.match(SchedulerConfig.MONTH_PATTERN, month):
            raise ValueError(f"Invalid month field: {month}")
        if not re.match(SchedulerConfig.WEEKDAY_PATTERN, weekday):
            raise ValueError(f"Invalid weekday field: {weekday}")

        return {
            "minute": minute,
            "hour": hour,
            "day": day,
            "month": month,
            "weekday": weekday,
            "cron_expression": cron_str,
        }

    @staticmethod
    def parse_interval(interval_str: str) -> Dict[str, Any]:
        """
        Parse an interval string into scheduling configuration.

        Formats supported:
        - "every N minutes" / "every N hours" / "every N days"
        - "daily at HH:MM"
        - "weekly on DAY at HH:MM"
        - "monthly on DAY at HH:MM"

        Args:
            interval_str: Interval string

        Returns:
            Dictionary with scheduling configuration

        Raises:
            ValueError: If interval string is invalid
        """
        interval_str = interval_str.lower().strip()

        # Every N minutes/hours/days
        every_match = re.match(r"every\s+(\d+)\s+(minute|minutes|hour|hours|day|days)", interval_str)
        if every_match:
            value = int(every_match.group(1))
            unit = every_match.group(2).rstrip("s")
            
            if unit == "minute":
                return {
                    "type": "interval",
                    "minutes": value,
                    "cron_expression": f"*/{value} * * * *",
                }
            elif unit == "hour":
                return {
                    "type": "interval",
                    "hours": value,
                    "cron_expression": f"0 */{value} * * *",
                }
            elif unit == "day":
                return {
                    "type": "interval",
                    "days": value,
                    "cron_expression": f"0 0 */{value} * *",
                }

        # Daily at specific time
        daily_match = re.match(r"daily\s+at\s+(\d{1,2}):(\d{2})", interval_str)
        if daily_match:
            hour = int(daily_match.group(1))
            minute = int(daily_match.group(2))
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                raise ValueError(f"Invalid time: {hour}:{minute}")
            return {
                "type": "cron",
                "cron_expression": f"{minute} {hour} * * *",
            }

        # Weekly on specific day
        weekly_match = re.match(r"weekly\s+on\s+(\w+)\s+at\s+(\d{1,2}):(\d{2})", interval_str)
        if weekly_match:
            day_name = weekly_match.group(1)
            hour = int(weekly_match.group(2))
            minute = int(weekly_match.group(3))
            
            day_map = {
                "monday": "1", "tuesday": "2", "wednesday": "3", "thursday": "4",
                "friday": "5", "saturday": "6", "sunday": "0",
                "mon": "1", "tue": "2", "wed": "3", "thu": "4",
                "fri": "5", "sat": "6", "sun": "0",
            }
            
            weekday = day_map.get(day_name.lower())
            if not weekday:
                raise ValueError(f"Invalid day name: {day_name}")
            
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                raise ValueError(f"Invalid time: {hour}:{minute}")
            
            return {
                "type": "cron",
                "cron_expression": f"{minute} {hour} * * {weekday}",
            }

        # Monthly on specific day
        monthly_match = re.match(r"monthly\s+on\s+(\d{1,2})\s+at\s+(\d{1,2}):(\d{2})", interval_str)
        if monthly_match:
            day = int(monthly_match.group(1))
            hour = int(monthly_match.group(2))
            minute = int(monthly_match.group(3))
            
            if not (1 <= day <= 31):
                raise ValueError(f"Invalid day: {day}")
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                raise ValueError(f"Invalid time: {hour}:{minute}")
            
            return {
                "type": "cron",
                "cron_expression": f"{minute} {hour} {day} * *",
            }

        raise ValueError(f"Invalid interval string: {interval_str}")

    @staticmethod
    def validate_cron_expression(cron_str: str) -> bool:
        """
        Validate a cron expression.

        Args:
            cron_str: Cron expression string

        Returns:
            True if valid, False otherwise
        """
        try:
            SchedulerConfig.parse_cron_expression(cron_str)
            return True
        except ValueError:
            return False

    @staticmethod
    def get_next_run_time(cron_str: str, from_time: Optional[datetime] = None) -> Optional[datetime]:
        """
        Calculate the next run time from a cron expression.

        Note: This is a simplified implementation. For production use,
        consider using a library like `croniter`.

        Args:
            cron_str: Cron expression string
            from_time: Reference time (defaults to now)

        Returns:
            Next run time, or None if cannot calculate
        """
        # This is a placeholder - in production, use croniter library
        # For now, return None to indicate it needs external library
        logger.warning("get_next_run_time requires croniter library for accurate calculation")
        return None

