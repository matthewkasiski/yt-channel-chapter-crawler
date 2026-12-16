import json
from unittest.mock import mock_open, patch

import pytest

from yt_ccc.crawler import parse_timestamp, run
from yt_ccc.models import Timestamp


@pytest.mark.parametrize(
    ("line", "expected_timestamp", "expected_text", "expected_source_line"),
    [
        (
            "1:02 intro",
            Timestamp(hours=0, minutes=1, seconds=2),
            "intro",
            "1:02 intro",
        ),
        (
            "01:02 intro",
            Timestamp(hours=0, minutes=1, seconds=2),
            "intro",
            "01:02 intro",
        ),
        (
            "01:02:03 main topic",
            Timestamp(hours=1, minutes=2, seconds=3),
            "main topic",
            "01:02:03 main topic",
        ),
        (
            "  01:02:03   main topic  ",
            Timestamp(hours=1, minutes=2, seconds=3),
            "main topic",
            "  01:02:03   main topic  ",
        ),
    ],
)
def test_parse_timestamp(
    line,
    expected_timestamp,
    expected_text,
    expected_source_line,
):
    assert parse_timestamp(line) == (
        expected_timestamp,
        expected_text,
        expected_source_line,
    )


@pytest.mark.parametrize(
    "line",
    [
        "",
        "not a timestamp",
        "01:60 intro",
        "01:02:60 intro",
    ],
)
def test_parse_timestamp_returns_none_for_invalid_line(line):
    assert parse_timestamp(line) is None


def test_run_extracts_timestamped_lines_and_writes_entries():
    videos = [
        [
            "2024-01-01T00:00:00Z",
            "vid1",
            "Video One",
            "00:01 intro\n01:02:03 main topic\nnot a timestamp",
        ],
    ]

    with (
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("builtins.open", mock_open()) as mock_file,
    ):
        run(["channel123"], "api123", "out.json")

    mock_file.assert_called_once_with("out.json", "w", encoding="utf-8")

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)
    data = json.loads(written)

    assert data == [
        {
            "video_id": "vid1",
            "video_title": "Video One",
            "hours": 0,
            "minutes": 0,
            "seconds": 1,
            "text": "intro",
            "source_line": "00:01 intro",
        },
        {
            "video_id": "vid1",
            "video_title": "Video One",
            "hours": 1,
            "minutes": 2,
            "seconds": 3,
            "text": "main topic",
            "source_line": "01:02:03 main topic",
        },
    ]


def test_run_processes_multiple_channels():
    videos_channel_1 = [
        [
            "2024-01-01T00:00:00Z",
            "vid1",
            "Video One",
            "00:01 intro",
        ],
    ]
    videos_channel_2 = [
        [
            "2024-01-02T00:00:00Z",
            "vid2",
            "Video Two",
            "00:02 second intro",
        ],
    ]

    with (
        patch(
            "yt_ccc.crawler.get_videos_in_channel",
            side_effect=[videos_channel_1, videos_channel_2],
        ) as mock_get_videos,
        patch("builtins.open", mock_open()) as mock_file,
    ):
        run(["channel123", "channel456"], "api123", "out.json")

    assert mock_get_videos.call_count == 2
    mock_get_videos.assert_any_call(
        api_key="api123",
        channel_id="channel123",
    )
    mock_get_videos.assert_any_call(
        api_key="api123",
        channel_id="channel456",
    )
    mock_file.assert_called_once_with("out.json", "w", encoding="utf-8")

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)
    data = json.loads(written)

    assert data == [
        {
            "video_id": "vid1",
            "video_title": "Video One",
            "hours": 0,
            "minutes": 0,
            "seconds": 1,
            "text": "intro",
            "source_line": "00:01 intro",
        },
        {
            "video_id": "vid2",
            "video_title": "Video Two",
            "hours": 0,
            "minutes": 0,
            "seconds": 2,
            "text": "second intro",
            "source_line": "00:02 second intro",
        },
    ]


def test_run_warns_when_no_timestamped_lines_are_found():
    videos = [
        [
            "2024-01-01T00:00:00Z",
            "vid1",
            "Video One",
            "no timestamps here",
        ],
    ]

    with (
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("builtins.open", mock_open()),
        patch("yt_ccc.crawler.logger.warning") as mock_warning,
    ):
        run(["channel123"], "api123", "out.json")

    mock_warning.assert_called_once()


def test_run_writes_empty_list_when_no_videos_are_found():
    with (
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=[]),
        patch("builtins.open", mock_open()) as mock_file,
    ):
        run(["channel123"], "api123", "out.json")

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)

    assert json.loads(written) == []
