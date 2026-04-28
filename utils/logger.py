"""
MediSync — Logging Setup
Colored console output + file logging.
"""
import sys
from loguru import logger
from config.settings import settings


def setup_logger():
    """Call once at startup."""
    logger.remove()   # remove default handler

    # Console — colored, readable
    logger.add(
        sys.stdout,
        level=settings.LOG_LEVEL,
        format=(
            "<green>{time:HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan> | "
            "<level>{message}</level>"
        ),
        colorize=True,
    )

    # File — full details
    logger.add(
        "logs/medisync.log",
        level="DEBUG",
        rotation="10 MB",
        retention="7 days",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}",
    )

    logger.info("MediSync logger initialized")
    return logger
