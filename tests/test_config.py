from unittest.mock import patch

import pytest

from yt_ccc.config import (
    DEFAULT_SHORTS_MAX_SECONDS,
    SHORTS_MAX_SECONDS_ENV,
    get_shorts_max_seconds,
)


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
