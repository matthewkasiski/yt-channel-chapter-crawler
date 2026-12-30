import importlib.metadata
from unittest.mock import patch

import pytest

from yt_ccc.cli import STARTUP_EVENT, cli
from yt_ccc.config import API_KEY_ENV, LEGACY_API_KEY_ENV
from yt_ccc.crawler import EmptyDatasetError, SmallerDatasetError
from yt_ccc.youtube_api import YouTubeAPIError


def test_cli_accepts_multiple_channel_ids():
    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch("yt_ccc.config.os.getenv", return_value="api123"),
        patch(
            "sys.argv",
            ["prog", "-c", "channel123", "-c", "channel456"],
        ),
    ):
        cli()

    mock_run.assert_called_once_with(
        ["channel123", "channel456"],
        "api123",
        "dataset.json",
        allow_empty=False,
        keep_videos_without_chapters=False,
        fallback_to_yt_dlp=False,
        skip_shorts=False,
        allow_smaller_output=False,
    )


def test_cli_uses_environment_api_key_and_kebab_flags():
    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch("yt_ccc.config.os.getenv", return_value="env-api-key"),
        patch(
            "sys.argv",
            [
                "prog",
                "--yt-channel-id",
                "channel123",
                "--output-file",
                "out.json",
            ],
        ),
    ):
        cli()

    mock_run.assert_called_once_with(
        ["channel123"],
        "env-api-key",
        "out.json",
        allow_empty=False,
        keep_videos_without_chapters=False,
        fallback_to_yt_dlp=False,
        skip_shorts=False,
        allow_smaller_output=False,
    )


def test_cli_accepts_legacy_environment_api_key_with_warning():
    def getenv(name):
        return "old-api-key" if name == LEGACY_API_KEY_ENV else None

    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch("yt_ccc.config.os.getenv", side_effect=getenv),
        patch("yt_ccc.config.logger.warning") as mock_warning,
        patch("sys.argv", ["prog", "-c", "channel123"]),
    ):
        cli()

    assert mock_run.call_args.args[1] == "old-api-key"
    mock_warning.assert_called_once_with(
        "%s is deprecated; use %s instead. Removal in 2027-H2.",
        LEGACY_API_KEY_ENV,
        API_KEY_ENV,
    )


def test_cli_still_accepts_legacy_underscore_flags():
    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch("yt_ccc.config.os.getenv", return_value="api123"),
        patch(
            "sys.argv",
            ["prog", "--yt_channel_id", "channel123", "--output_file", "out.json"],
        ),
    ):
        cli()

    mock_run.assert_called_once_with(
        ["channel123"],
        "api123",
        "out.json",
        allow_empty=False,
        keep_videos_without_chapters=False,
        fallback_to_yt_dlp=False,
        skip_shorts=False,
        allow_smaller_output=False,
    )


def test_cli_exits_when_api_key_is_missing():
    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch("yt_ccc.config.os.getenv", return_value=None),
        patch("sys.argv", ["prog", "-c", "channel123"]),
        pytest.raises(SystemExit) as exc,
    ):
        cli()

    assert exc.value.code == 1
    mock_run.assert_not_called()


def test_cli_passes_allow_empty_flag():
    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch("yt_ccc.config.os.getenv", return_value="api123"),
        patch("sys.argv", ["prog", "-c", "channel123", "--allow-empty"]),
    ):
        cli()

    mock_run.assert_called_once_with(
        ["channel123"],
        "api123",
        "dataset.json",
        allow_empty=True,
        keep_videos_without_chapters=False,
        fallback_to_yt_dlp=False,
        skip_shorts=False,
        allow_smaller_output=False,
    )


def test_cli_passes_fallback_to_yt_dlp_flag():
    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch("yt_ccc.config.os.getenv", return_value="api123"),
        patch("sys.argv", ["prog", "-c", "channel123", "--fallback-to-yt-dlp"]),
    ):
        cli()

    mock_run.assert_called_once_with(
        ["channel123"],
        "api123",
        "dataset.json",
        allow_empty=False,
        keep_videos_without_chapters=False,
        fallback_to_yt_dlp=True,
        skip_shorts=False,
        allow_smaller_output=False,
    )


def test_cli_passes_skip_shorts_flag():
    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch("yt_ccc.config.os.getenv", return_value="api123"),
        patch("sys.argv", ["prog", "-c", "channel123", "--skip-shorts"]),
    ):
        cli()

    mock_run.assert_called_once_with(
        ["channel123"],
        "api123",
        "dataset.json",
        allow_empty=False,
        keep_videos_without_chapters=False,
        fallback_to_yt_dlp=False,
        skip_shorts=True,
        allow_smaller_output=False,
    )


def test_cli_passes_allow_smaller_output_flag():
    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch("yt_ccc.config.os.getenv", return_value="api123"),
        patch("sys.argv", ["prog", "-c", "channel123", "--allow-smaller-output"]),
    ):
        cli()

    mock_run.assert_called_once_with(
        ["channel123"],
        "api123",
        "dataset.json",
        allow_empty=False,
        keep_videos_without_chapters=False,
        fallback_to_yt_dlp=False,
        skip_shorts=False,
        allow_smaller_output=True,
    )


def test_cli_exits_when_output_is_smaller():
    with (
        patch(
            "yt_ccc.cli.run",
            side_effect=SmallerDatasetError("smaller"),
        ),
        patch("yt_ccc.config.os.getenv", return_value="api123"),
        patch("sys.argv", ["prog", "-c", "channel123"]),
        pytest.raises(SystemExit) as exc,
    ):
        cli()

    assert exc.value.code == 1


def test_cli_passes_keep_videos_without_chapters_flag():
    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch("yt_ccc.config.os.getenv", return_value="api123"),
        patch(
            "sys.argv",
            ["prog", "-c", "channel123", "--keep-videos-without-chapters"],
        ),
    ):
        cli()

    mock_run.assert_called_once_with(
        ["channel123"],
        "api123",
        "dataset.json",
        allow_empty=False,
        keep_videos_without_chapters=True,
        fallback_to_yt_dlp=False,
        skip_shorts=False,
        allow_smaller_output=False,
    )


def test_cli_prints_version(capsys):
    with (
        patch("yt_ccc.cli.importlib.metadata.version", return_value="1.2.3"),
        patch("sys.argv", ["prog", "--version"]),
        pytest.raises(SystemExit) as exc,
    ):
        cli()

    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == "1.2.3"


def test_cli_prints_unknown_version_when_metadata_is_missing(capsys):
    with (
        patch(
            "yt_ccc.cli.importlib.metadata.version",
            side_effect=importlib.metadata.PackageNotFoundError("yt-ccc"),
        ),
        patch("sys.argv", ["prog", "--version"]),
        pytest.raises(SystemExit) as exc,
    ):
        cli()

    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == "unknown"


def test_cli_logs_version_at_startup():
    with (
        patch("yt_ccc.cli.run"),
        patch("yt_ccc.config.os.getenv", return_value="api123"),
        patch("yt_ccc.cli.importlib.metadata.version", return_value="1.2.3"),
        patch("yt_ccc.cli.logger.info") as mock_info,
        patch("sys.argv", ["prog", "-c", "channel123"]),
    ):
        cli()

    mock_info.assert_any_call(
        "yt-ccc version %s",
        "1.2.3",
        extra={"event": STARTUP_EVENT, "version": "1.2.3"},
    )


def test_cli_exits_when_youtube_api_fails():
    with (
        patch(
            "yt_ccc.cli.run",
            side_effect=YouTubeAPIError("YouTube API request failed"),
        ),
        patch("yt_ccc.config.os.getenv", return_value="api123"),
        patch("sys.argv", ["prog", "-c", "channel123"]),
        pytest.raises(SystemExit) as exc,
    ):
        cli()

    assert exc.value.code == 1


def test_cli_exits_when_output_write_fails():
    with (
        patch("yt_ccc.cli.run", side_effect=OSError("disk full")),
        patch("yt_ccc.config.os.getenv", return_value="api123"),
        patch("sys.argv", ["prog", "-c", "channel123"]),
        pytest.raises(SystemExit) as exc,
    ):
        cli()

    assert exc.value.code == 1


def test_cli_exits_when_no_chapter_entries_found():
    with (
        patch("yt_ccc.cli.run", side_effect=EmptyDatasetError("empty")),
        patch("yt_ccc.config.os.getenv", return_value="api123"),
        patch("sys.argv", ["prog", "-c", "channel123"]),
        pytest.raises(SystemExit) as exc,
    ):
        cli()

    assert exc.value.code == 1
