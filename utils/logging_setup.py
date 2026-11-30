"""
Logging configuration for the Option Trading application.
"""
import logging
from ..config import LOG_FILE

def setup_logging():
    """Set up logging configuration."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(LOG_FILE),
            logging.StreamHandler()
        ]
    )
    logger = logging.getLogger("OptionsAI")
    return logger

# Create logger instance
logger = setup_logging()
