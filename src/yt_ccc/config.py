import logging
import os

logger = logging.getLogger(__name__)

API_KEY_ENV = "YT_CCC_YT_API_KEY"
LEGACY_API_KEY_ENV = "YT_CRAWL_YT_API_KEY"

YT_DLP_WORKERS_ENV = "YT_CCC_YTDLP_WORKERS"
LEGACY_YT_DLP_WORKERS_ENV = "YT_CRAWL_YTDLP_WORKERS"
DEFAULT_YT_DLP_WORKERS = 2
MAX_YT_DLP_WORKERS = 8

SHORTS_MAX_SECONDS_ENV = "YT_CCC_SHORTS_MAX_SECONDS"
LEGACY_SHORTS_MAX_SECONDS_ENV = "YT_CRAWL_SHORTS_MAX_SECONDS"
DEFAULT_SHORTS_MAX_SECONDS = 180


def _get_env(name: str, legacy_name: str) -> str | None:
    raw_value = os.getenv(name)
    if raw_value is not None and raw_value.strip() != "":
        return raw_value
    legacy_value = os.getenv(legacy_name)
    if legacy_value is not None and legacy_value.strip() != "":
        logger.warning(
            "%s is deprecated; use %s instead. Removal in 2027-H2.",
            legacy_name,
            name,
        )
        return legacy_value
    return raw_value


def _get_positive_int_env(
    name: str,
    legacy_name: str,
    default: int,
    maximum: int | None = None,
) -> int:
    raw_value = _get_env(name, legacy_name)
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


def get_api_key() -> str | None:
    return _get_env(API_KEY_ENV, LEGACY_API_KEY_ENV)


def get_ytdlp_workers() -> int:
    return _get_positive_int_env(
        YT_DLP_WORKERS_ENV,
        LEGACY_YT_DLP_WORKERS_ENV,
        DEFAULT_YT_DLP_WORKERS,
        maximum=MAX_YT_DLP_WORKERS,
    )


def get_shorts_max_seconds() -> int:
    return _get_positive_int_env(
        SHORTS_MAX_SECONDS_ENV,
        LEGACY_SHORTS_MAX_SECONDS_ENV,
        DEFAULT_SHORTS_MAX_SECONDS,
    )
