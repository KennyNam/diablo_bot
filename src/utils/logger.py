import sys
from pathlib import Path

from loguru import logger


def setup_logger(settings: dict):
    log_settings = settings.get("logging", {})
    level = log_settings.get("level", "INFO")
    log_file = log_settings.get("file", "logs/bot.log")
    rotation = log_settings.get("rotation", "10 MB")

    # Remove default handler
    logger.remove()

    # Console handler
    logger.add(
        sys.stderr,
        level=level,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    )

    # File handler
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger.add(
        str(log_path),
        level="DEBUG",
        rotation=rotation,
        retention="7 days",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{line} - {message}",
    )
