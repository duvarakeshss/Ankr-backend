"""
Backend configuration — loads all settings from environment variables.

All sensitive data (URLs, timeouts, ports) is read from .env.
Other modules import from here instead of using os.getenv directly.
"""

import logging
import os

from dotenv import load_dotenv

load_dotenv()

# ── eCampus ──────────────────────────────────────────────────────────────────
ECAMPUS_URL: str = os.getenv("ECAMPUS_URL", "https://ecampus.psgtech.ac.in")
SESSION_TIMEOUT: int = int(os.getenv("SESSION_TIMEOUT", "1200"))
SESSION_EXPIRY: int = int(os.getenv("SESSION_EXPIRY", "3600"))

# ── Server ───────────────────────────────────────────────────────────────────
API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
API_PORT: int = int(os.getenv("API_PORT", "8000"))
CORS_ORIGINS: list[str] = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "*").split(",")]

# ── Logging ──────────────────────────────────────────────────────────────────
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_FORMAT: str = "%(asctime)s  %(levelname)-8s  [%(name)s]  %(message)s"
LOG_DATE_FMT: str = "%Y-%m-%d %H:%M:%S"

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format=LOG_FORMAT,
    datefmt=LOG_DATE_FMT,
)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger. Usage: ``logger = get_logger(__name__)``"""
    return logging.getLogger(name)