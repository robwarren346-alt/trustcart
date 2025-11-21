"""
Logging configuration
"""
import logging
import sys
from typing import Optional


def setup_logger(name: str = "trustcart", level: Optional[int] = None) -> logging.Logger:
    """
    Set up a production-ready logger
    
    Args:
        name: Logger name
        level: Log level (defaults to INFO)
    
    Returns:
        Configured logger instance
    """
    if level is None:
        level = logging.INFO
    
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Avoid duplicate handlers
    if logger.handlers:
        return logger
    
    # Console handler with formatting
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    
    # Format: [TIMESTAMP] [LEVEL] [MODULE] MESSAGE
    formatter = logging.Formatter(
        fmt="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    console_handler.setFormatter(formatter)
    
    logger.addHandler(console_handler)
    
    return logger


# Module-level logger
logger = setup_logger()

