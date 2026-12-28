import logging
import os

logger = logging.getLogger(__name__)

YT_DLP_WORKERS_ENV = "YT_CRAWL_YTDLP_WORKERS"
DEFAULT_YT_DLP_WORKERS = 2
MAX_YT_DLP_WORKERS = 8

SHORTS_MAX_SECONDS_ENV = "YT_CRAWL_SHORTS_MAX_SECONDS"
DEFAULT_SHORTS_MAX_SECONDS = 180


def _get_positive_int_env(
    name: str,
    default: int,
    maximum: int | None = None,
) -> int:
    raw_value = os.getenv(name)
    if raw_value is None or raw_value.strip() == "":
        return default

    try:
        value = int(raw_value)
    except ValueError:
        value = 0

    if value < 1 or (maximum is not None and value > maximum):
        logger.warning(
            "Ignoring invalid %s value %r; using %d",
            name,
            raw_value,
            default,
        )
        return default

    return value


def get_ytdlp_workers() -> int:
    return _get_positive_int_env(
        YT_DLP_WORKERS_ENV,
        DEFAULT_YT_DLP_WORKERS,
        maximum=MAX_YT_DLP_WORKERS,
    )


def get_shorts_max_seconds() -> int:
    return _get_positive_int_env(SHORTS_MAX_SECONDS_ENV, DEFAULT_SHORTS_MAX_SECONDS)
