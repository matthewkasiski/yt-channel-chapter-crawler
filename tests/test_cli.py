import pytest
from unittest.mock import patch

from yt_ccc.cli import cli


def test_cli_accepts_multiple_channel_ids():
    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch("yt_ccc.cli.os.getenv", return_value="api123"),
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
    )


def test_cli_uses_explicit_api_key_and_output_file():
    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch(
            "sys.argv",
            [
                "prog",
                "-c",
                "channel123",
                "-a",
                "api123",
                "-o",
                "out.json",
            ],
        ),
    ):
        cli()

    mock_run.assert_called_once_with(
        ["channel123"],
        "api123",
        "out.json",
    )


def test_cli_uses_environment_api_key():
    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch("yt_ccc.cli.os.getenv", return_value="env-api-key"),
        patch("sys.argv", ["prog", "-c", "channel123"]),
    ):
        cli()

    mock_run.assert_called_once_with(
        ["channel123"],
        "env-api-key",
        "dataset.json",
    )


def test_cli_exits_when_api_key_is_missing():
    with (
        patch("yt_ccc.cli.run") as mock_run,
        patch("yt_ccc.cli.os.getenv", return_value=None),
        patch("sys.argv", ["prog", "-c", "channel123"]),
    ):
        with pytest.raises(SystemExit) as exc:
            cli()

    assert exc.value.code == 1
    mock_run.assert_not_called()
