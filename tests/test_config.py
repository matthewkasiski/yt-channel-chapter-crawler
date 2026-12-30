from unittest.mock import patch

import pytest

from yt_ccc.config import (
    API_KEY_ENV,
    DEFAULT_SHORTS_MAX_SECONDS,
    DEFAULT_YT_DLP_WORKERS,
    LEGACY_API_KEY_ENV,
    LEGACY_SHORTS_MAX_SECONDS_ENV,
    LEGACY_YT_DLP_WORKERS_ENV,
    MAX_YT_DLP_WORKERS,
    SHORTS_MAX_SECONDS_ENV,
    YT_DLP_WORKERS_ENV,
    get_api_key,
    get_shorts_max_seconds,
    get_ytdlp_workers,
)


def test_ytdlp_workers_defaults_to_two():
    with patch("yt_ccc.config.os.getenv", return_value=None):
        assert get_ytdlp_workers() == DEFAULT_YT_DLP_WORKERS == 2


def test_ytdlp_workers_can_be_overridden_by_environment():
    with patch("yt_ccc.config.os.getenv", return_value="5") as mock_getenv:
        assert get_ytdlp_workers() == 5

    mock_getenv.assert_called_once_with(YT_DLP_WORKERS_ENV)


@pytest.mark.parametrize(
    "value",
    ["", "  ", "0", "-1", "abc", "1.5", str(MAX_YT_DLP_WORKERS + 1), "9" * 5000],
)
def test_ytdlp_workers_falls_back_when_value_is_invalid(value):
    with (
        patch("yt_ccc.config.os.getenv", return_value=value),
        patch("yt_ccc.config.logger.warning") as mock_warning,
    ):
        assert get_ytdlp_workers() == DEFAULT_YT_DLP_WORKERS

    if value.strip():
        mock_warning.assert_called_once()
    else:
        mock_warning.assert_not_called()


def test_shorts_max_seconds_defaults_to_180():
    with patch("yt_ccc.config.os.getenv", return_value=None):
        assert get_shorts_max_seconds() == DEFAULT_SHORTS_MAX_SECONDS == 180


def test_shorts_max_seconds_can_be_overridden_by_environment():
    with patch("yt_ccc.config.os.getenv", return_value="240") as mock_getenv:
        assert get_shorts_max_seconds() == 240

    mock_getenv.assert_called_once_with(SHORTS_MAX_SECONDS_ENV)


@pytest.mark.parametrize("value", ["", "  ", "0", "-5", "abc", "9" * 5000])
def test_shorts_max_seconds_falls_back_when_value_is_invalid(value):
    with (
        patch("yt_ccc.config.os.getenv", return_value=value),
        patch("yt_ccc.config.logger.warning") as mock_warning,
    ):
        assert get_shorts_max_seconds() == DEFAULT_SHORTS_MAX_SECONDS

    if value.strip():
        mock_warning.assert_called_once()
    else:
        mock_warning.assert_not_called()


def test_ytdlp_workers_uses_legacy_env_with_deprecation_warning():
    def getenv(name):
        return "5" if name == LEGACY_YT_DLP_WORKERS_ENV else None

    with (
        patch("yt_ccc.config.os.getenv", side_effect=getenv),
        patch("yt_ccc.config.logger.warning") as mock_warning,
    ):
        assert get_ytdlp_workers() == 5

    mock_warning.assert_called_once_with(
        "%s is deprecated; use %s instead. Removal in 2027-H2.",
        LEGACY_YT_DLP_WORKERS_ENV,
        YT_DLP_WORKERS_ENV,
    )


def test_shorts_max_seconds_uses_legacy_env_with_deprecation_warning():
    def getenv(name):
        return "240" if name == LEGACY_SHORTS_MAX_SECONDS_ENV else None

    with (
        patch("yt_ccc.config.os.getenv", side_effect=getenv),
        patch("yt_ccc.config.logger.warning") as mock_warning,
    ):
        assert get_shorts_max_seconds() == 240

    mock_warning.assert_called_once_with(
        "%s is deprecated; use %s instead. Removal in 2027-H2.",
        LEGACY_SHORTS_MAX_SECONDS_ENV,
        SHORTS_MAX_SECONDS_ENV,
    )


def test_new_env_takes_precedence_over_legacy_env():
    def getenv(name):
        return "3" if name == YT_DLP_WORKERS_ENV else "5"

    with (
        patch("yt_ccc.config.os.getenv", side_effect=getenv),
        patch("yt_ccc.config.logger.warning") as mock_warning,
    ):
        assert get_ytdlp_workers() == 3

    mock_warning.assert_not_called()


def test_api_key_uses_new_env():
    def getenv(name):
        return "new-key" if name == API_KEY_ENV else "old-key"

    with (
        patch("yt_ccc.config.os.getenv", side_effect=getenv),
        patch("yt_ccc.config.logger.warning") as mock_warning,
    ):
        assert get_api_key() == "new-key"

    mock_warning.assert_not_called()


def test_api_key_uses_legacy_env_with_deprecation_warning():
    def getenv(name):
        return "old-key" if name == LEGACY_API_KEY_ENV else None

    with (
        patch("yt_ccc.config.os.getenv", side_effect=getenv),
        patch("yt_ccc.config.logger.warning") as mock_warning,
    ):
        assert get_api_key() == "old-key"

    mock_warning.assert_called_once_with(
        "%s is deprecated; use %s instead. Removal in 2027-H2.",
        LEGACY_API_KEY_ENV,
        API_KEY_ENV,
    )
