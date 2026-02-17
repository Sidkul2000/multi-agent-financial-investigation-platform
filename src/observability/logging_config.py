"""
Structured Logging Configuration.

Sets up JSON logging with correlation IDs for request tracing.
"""

import logging
import logging.config
import sys
from typing import Any, Dict, Optional

from pythonjsonlogger import jsonlogger

from src.config import settings


class CorrelationIdFilter(logging.Filter):
    """
    Logging filter that adds correlation ID to log records.
    """

    def __init__(self, correlation_id: Optional[str] = None):
        """
        Initialize filter.

        Args:
            correlation_id: Optional correlation ID
        """
        super().__init__()
        self.correlation_id = correlation_id

    def filter(self, record):
        """Add correlation ID to record."""
        record.correlation_id = self.correlation_id or "unknown"
        return True


class CustomJsonFormatter(jsonlogger.JsonFormatter):
    """
    Custom JSON formatter with additional fields.
    """

    def add_fields(
        self,
        log_record: Dict[str, Any],
        record: logging.LogRecord,
        message_dict: Dict[str, Any],
    ):
        """Add custom fields to log record."""
        super().add_fields(log_record, record, message_dict)

        # Add standard fields
        log_record["timestamp"] = self.formatTime(record, self.datefmt)
        log_record["level"] = record.levelname
        log_record["logger"] = record.name
        log_record["module"] = record.module
        log_record["function"] = record.funcName
        log_record["line"] = record.lineno

        # Add correlation ID if present
        if hasattr(record, "correlation_id"):
            log_record["correlation_id"] = record.correlation_id

        # Add investigation ID if present
        if hasattr(record, "investigation_id"):
            log_record["investigation_id"] = record.investigation_id

        # Add agent name if present
        if hasattr(record, "agent_name"):
            log_record["agent_name"] = record.agent_name


def configure_logging(
    level: str = "INFO",
    format_type: str = "json",
    correlation_id: Optional[str] = None,
):
    """
    Configure application logging.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        format_type: Format type ("json" or "text")
        correlation_id: Optional correlation ID for request tracing
    """
    log_level = getattr(settings, "log_level", level)
    log_format = getattr(settings, "log_format", format_type)

    if log_format == "json":
        # JSON logging configuration
        config = {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "json": {
                    "()": CustomJsonFormatter,
                    "format": "%(timestamp)s %(level)s %(name)s %(message)s",
                },
            },
            "filters": {
                "correlation_id": {
                    "()": CorrelationIdFilter,
                    "correlation_id": correlation_id,
                },
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "level": log_level,
                    "formatter": "json",
                    "filters": ["correlation_id"],
                    "stream": sys.stdout,
                },
            },
            "root": {
                "level": log_level,
                "handlers": ["console"],
            },
        }
    else:
        # Text logging configuration
        config = {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "standard": {
                    "format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                    "datefmt": "%Y-%m-%d %H:%M:%S",
                },
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "level": log_level,
                    "formatter": "standard",
                    "stream": sys.stdout,
                },
            },
            "root": {
                "level": log_level,
                "handlers": ["console"],
            },
        }

    logging.config.dictConfig(config)


def get_logger(
    name: str,
    investigation_id: Optional[str] = None,
    agent_name: Optional[str] = None,
) -> logging.Logger:
    """
    Get a logger with optional context.

    Args:
        name: Logger name
        investigation_id: Optional investigation ID
        agent_name: Optional agent name

    Returns:
        Configured logger
    """
    logger = logging.getLogger(name)

    # Add context adapter if needed
    if investigation_id or agent_name:
        extra = {}
        if investigation_id:
            extra["investigation_id"] = investigation_id
        if agent_name:
            extra["agent_name"] = agent_name

        logger = logging.LoggerAdapter(logger, extra)

    return logger
