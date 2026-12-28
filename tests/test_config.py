from unittest.mock import patch

import pytest

from yt_ccc.config import (
    DEFAULT_SHORTS_MAX_SECONDS,
    DEFAULT_YT_DLP_WORKERS,
    MAX_YT_DLP_WORKERS,
    SHORTS_MAX_SECONDS_ENV,
    YT_DLP_WORKERS_ENV,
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
