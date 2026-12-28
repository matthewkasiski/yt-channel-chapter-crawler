import json
import os
from unittest.mock import mock_open, patch

import pytest

from yt_ccc.crawler import (
    DEFAULT_SHORTS_MAX_SECONDS,
    SHORTS_MAX_SECONDS_ENV,
    EmptyDatasetError,
    _get_shorts_max_seconds,
    parse_timestamp,
    run,
)
from yt_ccc.models import Channel, Timestamp, Video

TEMP_FILE = "out.json.unique.tmp"


@pytest.mark.parametrize(
    ("line", "expected_timestamp", "expected_text"),
    [
        ("1:02 intro", Timestamp(hours=0, minutes=1, seconds=2), "intro"),
        ("01:02 intro", Timestamp(hours=0, minutes=1, seconds=2), "intro"),
        (
            "01:02:03 main topic",
            Timestamp(hours=1, minutes=2, seconds=3),
            "main topic",
        ),
        (
            "  01:02:03   main topic  ",
            Timestamp(hours=1, minutes=2, seconds=3),
            "main topic",
        ),
        (
            "100:00:00 start",
            Timestamp(hours=100, minutes=0, seconds=0),
            "start",
        ),
        (
            "00:01:02.500 title",
            Timestamp(hours=0, minutes=1, seconds=2),
            "title",
        ),
        (
            "00:01 - intro",
            Timestamp(hours=0, minutes=0, seconds=1),
            "intro",
        ),
        (
            "90:00 second half",
            Timestamp(hours=1, minutes=30, seconds=0),
            "second half",
        ),
    ],
)
def test_parse_timestamp(line, expected_timestamp, expected_text):
    assert parse_timestamp(line) == (expected_timestamp, expected_text)


@pytest.mark.parametrize(
    "line",
    [
        "",
        "not a timestamp",
        "01:60 intro",
        "01:02:60 intro",
        "01:02:03.",
        "01:02:03.5intro",
    ],
)
def test_parse_timestamp_returns_none_for_invalid_line(line):
    assert parse_timestamp(line) is None


def test_parse_timestamp_returns_none_for_very_long_digits():
    assert parse_timestamp("9" * 5000 + ":00 intro") is None


def test_run_extracts_timestamped_lines_and_writes_entries():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")
    videos = [
        Video(
            video_id="vid1",
            title="Video One",
            description="00:01 intro\n01:02:03 main topic\nnot a timestamp",
        ),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=channel),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.crawler.os.replace"),
    ):
        run(["channel123"], "api123", "out.json")

    mock_file.assert_called_once_with(3, "w", encoding="utf-8")

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)
    data = json.loads(written)

    assert data == [
        {
            "channel_id": "channel123",
            "channel_title": "Channel One",
            "videos": [
                {
                    "video_id": "vid1",
                    "video_title": "Video One",
                    "chapter_entries": [
                        {
                            "timestamp": "00:00:01",
                            "total_seconds": 1,
                            "text": "intro",
                            "youtube_url": "https://www.youtube.com/watch?v=vid1&t=1s",
                        },
                        {
                            "timestamp": "01:02:03",
                            "total_seconds": 3723,
                            "text": "main topic",
                            "youtube_url": "https://www.youtube.com/watch?v=vid1&t=3723s",
                        },
                    ],
                }
            ],
        }
    ]


def test_run_processes_multiple_channels():
    channel_1 = Channel(title="Channel One", uploads_playlist_id="UPLOADS_1")
    channel_2 = Channel(title="Channel Two", uploads_playlist_id="UPLOADS_2")
    videos_channel_1 = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]
    videos_channel_2 = [
        Video(video_id="vid2", title="Video Two", description="00:02 second intro"),
    ]

    with (
        patch(
            "yt_ccc.crawler.get_channel",
            side_effect=[channel_1, channel_2],
        ) as mock_get_channel,
        patch(
            "yt_ccc.crawler.get_videos_in_channel",
            side_effect=[videos_channel_1, videos_channel_2],
        ) as mock_get_videos,
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.crawler.os.replace"),
    ):
        run(["channel123", "channel456"], "api123", "out.json")

    assert mock_get_channel.call_count == 2
    mock_get_channel.assert_any_call(api_key="api123", channel_id="channel123")
    mock_get_channel.assert_any_call(api_key="api123", channel_id="channel456")
    assert mock_get_videos.call_count == 2
    mock_get_videos.assert_any_call(api_key="api123", playlist_id="UPLOADS_1")
    mock_get_videos.assert_any_call(api_key="api123", playlist_id="UPLOADS_2")
    mock_file.assert_called_once_with(3, "w", encoding="utf-8")

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)
    data = json.loads(written)

    assert data == [
        {
            "channel_id": "channel123",
            "channel_title": "Channel One",
            "videos": [
                {
                    "video_id": "vid1",
                    "video_title": "Video One",
                    "chapter_entries": [
                        {
                            "timestamp": "00:00:01",
                            "total_seconds": 1,
                            "text": "intro",
                            "youtube_url": "https://www.youtube.com/watch?v=vid1&t=1s",
                        }
                    ],
                }
            ],
        },
        {
            "channel_id": "channel456",
            "channel_title": "Channel Two",
            "videos": [
                {
                    "video_id": "vid2",
                    "video_title": "Video Two",
                    "chapter_entries": [
                        {
                            "timestamp": "00:00:02",
                            "total_seconds": 2,
                            "text": "second intro",
                            "youtube_url": "https://www.youtube.com/watch?v=vid2&t=2s",
                        }
                    ],
                }
            ],
        },
    ]


def test_run_warns_and_omits_videos_without_chapter_entries():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")
    videos = [
        Video(video_id="vid1", title="Video One", description="no timestamps here"),
        Video(video_id="vid2", title="Video Two", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=channel),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.crawler.os.replace"),
        patch("yt_ccc.crawler.logger.warning") as mock_warning,
    ):
        run(["channel123"], "api123", "out.json")

    mock_warning.assert_called_once_with(
        "No chapter entries found in description for video: %r [%s]",
        "Video One",
        "vid1",
    )

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)
    data = json.loads(written)

    assert [video["video_id"] for video in data[0]["videos"]] == ["vid2"]


def test_shorts_max_seconds_defaults_to_180():
    with patch("yt_ccc.crawler.os.getenv", return_value=None):
        assert _get_shorts_max_seconds() == DEFAULT_SHORTS_MAX_SECONDS == 180


def test_shorts_max_seconds_can_be_overridden_by_environment():
    with patch("yt_ccc.crawler.os.getenv", return_value="240") as mock_getenv:
        assert _get_shorts_max_seconds() == 240

    mock_getenv.assert_called_once_with(SHORTS_MAX_SECONDS_ENV)


@pytest.mark.parametrize("value", ["", "  ", "0", "-5", "abc", "9" * 5000])
def test_shorts_max_seconds_falls_back_when_value_is_invalid(value):
    with (
        patch("yt_ccc.crawler.os.getenv", return_value=value),
        patch("yt_ccc.crawler.logger.warning") as mock_warning,
    ):
        assert _get_shorts_max_seconds() == DEFAULT_SHORTS_MAX_SECONDS

    if value.strip():
        mock_warning.assert_called_once()
    else:
        mock_warning.assert_not_called()


def test_run_skip_shorts_skips_videos_at_or_under_limit():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")
    videos = [
        Video(video_id="short1", title="Short One", description="no timestamps"),
        Video(video_id="long1", title="Long One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=channel),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch(
            "yt_ccc.crawler.get_video_durations",
            return_value={"short1": 180, "long1": 181},
        ) as mock_durations,
        patch("yt_ccc.crawler.os.getenv", return_value=None),
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.crawler.os.replace"),
        patch("yt_ccc.crawler.logger.warning"),
    ):
        run(["channel123"], "api123", "out.json", skip_shorts=True)

    mock_durations.assert_called_once_with("api123", ["short1", "long1"])
    written = "".join(call.args[0] for call in mock_file().write.call_args_list)
    data = json.loads(written)
    assert [video["video_id"] for video in data[0]["videos"]] == ["long1"]


def test_run_processes_video_when_duration_is_unknown():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")
    videos = [
        Video(video_id="live1", title="Live One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=channel),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.get_video_durations", return_value={"live1": None}),
        patch("yt_ccc.crawler.os.getenv", return_value=None),
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.crawler.os.replace"),
        patch("yt_ccc.crawler.logger.warning"),
    ):
        run(["channel123"], "api123", "out.json", skip_shorts=True)

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)
    data = json.loads(written)
    assert [video["video_id"] for video in data[0]["videos"]] == ["live1"]


def test_run_skip_shorts_uses_environment_limit():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=channel),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.get_video_durations", return_value={"vid1": 240}),
        patch("yt_ccc.crawler.os.getenv", return_value="200"),
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.crawler.os.replace"),
        patch("yt_ccc.crawler.logger.warning"),
    ):
        run(["channel123"], "api123", "out.json", skip_shorts=True)

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)
    data = json.loads(written)
    assert [video["video_id"] for video in data[0]["videos"]] == ["vid1"]


def test_run_skip_shorts_does_not_fetch_durations_when_disabled():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=channel),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.get_video_durations") as mock_durations,
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()),
        patch("yt_ccc.crawler.os.replace"),
        patch("yt_ccc.crawler.logger.warning"),
    ):
        run(["channel123"], "api123", "out.json")

    mock_durations.assert_not_called()


def test_run_omits_channel_when_no_videos_have_chapter_entries():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")
    videos = [
        Video(video_id="vid1", title="Video One", description="no timestamps here"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=channel),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.crawler.os.replace") as mock_replace,
        patch("yt_ccc.crawler.logger.warning") as mock_warning,
        pytest.raises(EmptyDatasetError),
    ):
        run(["channel123"], "api123", "out.json")

    mock_warning.assert_called_once()
    mock_file.assert_not_called()
    mock_replace.assert_not_called()


def test_run_skips_timestamp_only_lines():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")
    videos = [
        Video(
            video_id="vid1",
            title="Video One",
            description="01:02:03 main topic\n00:05",
        ),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=channel),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.crawler.os.replace"),
        patch("yt_ccc.crawler.logger.warning") as mock_warning,
    ):
        run(["channel123"], "api123", "out.json")

    mock_warning.assert_called_once_with(
        "Skipping timestamp-only line in video: %r [%s]",
        "Video One",
        "vid1",
    )

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)
    data = json.loads(written)

    assert data[0]["videos"][0]["chapter_entries"] == [
        {
            "timestamp": "01:02:03",
            "total_seconds": 3723,
            "text": "main topic",
            "youtube_url": "https://www.youtube.com/watch?v=vid1&t=3723s",
        }
    ]


def test_run_writes_minified_json():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=channel),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.crawler.os.replace"),
    ):
        run(["channel123"], "api123", "out.json")

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)

    assert written == json.dumps(json.loads(written), separators=(",", ":"))


def test_run_writes_non_ascii_text_unchanged():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")
    videos = [
        Video(video_id="vid1", title="Café", description="00:01 café intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=channel),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.crawler.os.replace"),
    ):
        run(["channel123"], "api123", "out.json")

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)

    assert "café intro" in written


def test_run_removes_temp_file_when_replace_fails():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=channel),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()),
        patch("yt_ccc.crawler.os.replace", side_effect=OSError("disk full")),
        patch("yt_ccc.crawler.os.remove") as mock_remove,
        pytest.raises(OSError),
    ):
        run(["channel123"], "api123", "out.json")

    mock_remove.assert_called_once_with(TEMP_FILE)


def test_run_replaces_output_file_atomically():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=channel),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch(
            "yt_ccc.crawler.tempfile.mkstemp",
            return_value=(3, TEMP_FILE),
        ) as mock_mkstemp,
        patch("yt_ccc.crawler.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.crawler.os.replace") as mock_replace,
    ):
        run(["channel123"], "api123", "out.json")

    mock_mkstemp.assert_called_once_with(
        dir=os.path.dirname(os.path.abspath("out.json")),
        prefix=".out.json.",
        suffix=".tmp",
    )
    mock_replace.assert_called_once_with(TEMP_FILE, "out.json")
    mock_file.assert_called_once_with(3, "w", encoding="utf-8")


def test_run_writes_empty_list_when_no_videos_are_found_and_allowed():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")

    with (
        patch("yt_ccc.crawler.get_channel", return_value=channel),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=[]),
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.crawler.os.replace") as mock_replace,
    ):
        run(["channel123"], "api123", "out.json", allow_empty=True)

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)

    assert json.loads(written) == []
    mock_replace.assert_called_once_with(TEMP_FILE, "out.json")


def test_run_does_not_write_output_when_a_channel_fails():
    channel = Channel(title="Channel One", uploads_playlist_id="UPLOADS")

    with (
        patch(
            "yt_ccc.crawler.get_channel",
            side_effect=[channel, RuntimeError("later channel failed")],
        ),
        patch(
            "yt_ccc.crawler.get_videos_in_channel",
            return_value=[
                Video(video_id="vid1", title="Video One", description="00:01 intro")
            ],
        ),
        patch("yt_ccc.crawler.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.crawler.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.crawler.os.replace") as mock_replace,
        pytest.raises(RuntimeError),
    ):
        run(["channel123", "channel456"], "api123", "out.json")

    mock_file.assert_not_called()
    mock_replace.assert_not_called()
