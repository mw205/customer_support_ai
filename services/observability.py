import logging
import uuid
from typing import Any


LOGGER_NAME = "customer_support_ai"


def get_logger() -> logging.Logger:
    logger = logging.getLogger(LOGGER_NAME)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s %(levelname)s [%(name)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


def new_trace_id() -> str:
    return uuid.uuid4().hex


def log_chat_event(event: str, payload: dict[str, Any]) -> None:
    get_logger().info("%s | %s", event, payload)
