import json
import os
import signal
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import mock_open, patch

import pytest

from yt_ccc.crawler import EmptyDatasetError, SmallerDatasetError, run
from yt_ccc.description_chapters import extract_chapter_entries
from yt_ccc.models import Channel, ChapterEntry, Timestamp, Video
from yt_ccc.stop import StopRequested, stop_requested

TEMP_FILE = "out.json.unique.tmp"


@pytest.fixture
def output_mocks():
    with (
        patch("yt_ccc.dataset.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.dataset.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.dataset.Path.replace") as mock_replace,
        patch("yt_ccc.dataset.os.fsync"),
    ):
        yield SimpleNamespace(file=mock_file, replace=mock_replace)


def _written_data(mock_file):
    written = "".join(call.args[0] for call in mock_file().write.call_args_list)
    return json.loads(written)


def _channel(title="Channel One", uploads_playlist_id="UPLOADS"):
    return Channel(title=title, uploads_playlist_id=uploads_playlist_id)


def test_run_extracts_timestamped_lines_and_writes_entries(output_mocks):
    videos = [
        Video(
            video_id="vid1",
            title="Video One",
            description="00:01 intro\n01:02:03 main topic\nnot a timestamp",
        ),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
    ):
        run(["channel123"], "api123", "out.json")

    output_mocks.file.assert_called_once_with(3, "w", encoding="utf-8")
    assert _written_data(output_mocks.file) == [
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


def test_run_logs_channel_title_and_id(output_mocks):
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.logger.info") as mock_info,
    ):
        run(["channel123"], "api123", "out.json")

    mock_info.assert_any_call(
        "Gathering uploaded videos and live streams for %r (%s)",
        "Channel One",
        "channel123",
    )


def test_run_processes_multiple_channels(output_mocks):
    channel_1 = _channel("Channel One", "UPLOADS_1")
    channel_2 = _channel("Channel Two", "UPLOADS_2")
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
    ):
        run(["channel123", "channel456"], "api123", "out.json")

    assert mock_get_channel.call_count == 2
    mock_get_channel.assert_any_call(api_key="api123", channel_id="channel123")
    mock_get_channel.assert_any_call(api_key="api123", channel_id="channel456")
    assert mock_get_videos.call_count == 2
    mock_get_videos.assert_any_call(api_key="api123", playlist_id="UPLOADS_1")
    mock_get_videos.assert_any_call(api_key="api123", playlist_id="UPLOADS_2")
    output_mocks.file.assert_called_once_with(3, "w", encoding="utf-8")
    assert _written_data(output_mocks.file) == [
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


def test_run_warns_and_omits_videos_without_chapter_entries(output_mocks):
    videos = [
        Video(video_id="vid1", title="Video One", description="no timestamps here"),
        Video(video_id="vid2", title="Video Two", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.logger.warning") as mock_warning,
    ):
        run(["channel123"], "api123", "out.json")

    mock_warning.assert_called_once_with(
        "No chapter entries found in description for video: %r [%s]",
        "Video One",
        "vid1",
    )
    data = _written_data(output_mocks.file)
    assert [video["video_id"] for video in data[0]["videos"]] == ["vid2"]


def test_run_uses_ytdlp_chapters_when_enabled_and_description_has_none(output_mocks):
    videos = [
        Video(video_id="vid1", title="Video One", description="no timestamps here"),
    ]
    fallback_entries = [
        ChapterEntry(
            video_id="vid1",
            timestamp=Timestamp(hours=0, minutes=1, seconds=2),
            text="auto chapter",
        )
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch(
            "yt_ccc.crawler.get_ytdlp_chapters",
            return_value={"vid1": fallback_entries},
        ) as mock_ytdlp,
        patch("yt_ccc.config.os.getenv", return_value=None),
        patch("yt_ccc.crawler.logger.warning"),
    ):
        run(["channel123"], "api123", "out.json", fallback_to_yt_dlp=True)

    mock_ytdlp.assert_called_once()
    assert _written_data(output_mocks.file)[0]["videos"] == [
        {
            "video_id": "vid1",
            "video_title": "Video One",
            "chapter_entries": [
                {
                    "timestamp": "00:01:02",
                    "total_seconds": 62,
                    "text": "auto chapter",
                    "youtube_url": "https://www.youtube.com/watch?v=vid1&t=62s",
                }
            ],
        }
    ]


def test_run_does_not_use_ytdlp_when_description_has_chapters(output_mocks):
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.ytdlp_chapters.get_chapters_with_ytdlp") as mock_ytdlp,
        patch("yt_ccc.config.os.getenv", return_value=None),
    ):
        run(["channel123"], "api123", "out.json", fallback_to_yt_dlp=True)

    mock_ytdlp.assert_not_called()


def test_run_omits_video_when_ytdlp_gets_no_chapters(output_mocks):
    videos = [
        Video(video_id="vid1", title="Video One", description="no timestamps here"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.get_ytdlp_chapters", return_value={"vid1": []}),
        patch("yt_ccc.config.os.getenv", return_value=None),
        patch("yt_ccc.crawler.logger.warning"),
        pytest.raises(EmptyDatasetError),
    ):
        run(["channel123"], "api123", "out.json", fallback_to_yt_dlp=True)


def test_run_omits_video_when_ytdlp_fails(output_mocks):
    videos = [
        Video(video_id="vid1", title="Video One", description="no timestamps here"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch(
            "yt_ccc.ytdlp_chapters.get_chapters_with_ytdlp",
            side_effect=RuntimeError("extract failed"),
        ),
        patch("yt_ccc.config.os.getenv", return_value=None),
        patch("yt_ccc.ytdlp_chapters.logger.warning") as mock_warning,
        pytest.raises(EmptyDatasetError),
    ):
        run(["channel123"], "api123", "out.json", fallback_to_yt_dlp=True)

    mock_warning.assert_any_call(
        "yt-dlp could not get chapters for video: %r [%s]",
        "Video One",
        "vid1",
        exc_info=True,
    )


def test_run_fetches_ytdlp_chapters_in_parallel_and_keeps_video_order(output_mocks):
    videos = [
        Video(video_id="vid1", title="Video One", description="no timestamps here"),
        Video(video_id="vid2", title="Video Two", description="no timestamps here"),
    ]
    second_started = threading.Event()

    def fake_get_chapters(video_id):
        if video_id == "vid1":
            # With fewer than 2 workers, this wait times out.
            assert second_started.wait(timeout=5)
        else:
            second_started.set()
        return [
            ChapterEntry(
                video_id=video_id,
                timestamp=Timestamp(hours=0, minutes=0, seconds=0),
                text=f"chapter {video_id}",
            )
        ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch(
            "yt_ccc.ytdlp_chapters.get_chapters_with_ytdlp",
            side_effect=fake_get_chapters,
        ),
        patch("yt_ccc.config.os.getenv", return_value=None),
        patch("yt_ccc.crawler.logger.warning"),
    ):
        run(["channel123"], "api123", "out.json", fallback_to_yt_dlp=True)

    data = _written_data(output_mocks.file)
    assert [
        (video["video_id"], video["chapter_entries"][0]["text"])
        for video in data[0]["videos"]
    ] == [("vid1", "chapter vid1"), ("vid2", "chapter vid2")]


def test_run_skip_shorts_skips_videos_at_or_under_limit(output_mocks):
    videos = [
        Video(video_id="short1", title="Short One", description="no timestamps"),
        Video(video_id="long1", title="Long One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch(
            "yt_ccc.crawler.get_video_durations",
            return_value={"short1": 180, "long1": 181},
        ) as mock_durations,
        patch("yt_ccc.config.os.getenv", return_value=None),
        patch("yt_ccc.crawler.logger.warning"),
    ):
        run(["channel123"], "api123", "out.json", skip_shorts=True)

    mock_durations.assert_called_once_with("api123", ["short1", "long1"])
    data = _written_data(output_mocks.file)
    assert [video["video_id"] for video in data[0]["videos"]] == ["long1"]


def test_run_processes_video_when_duration_is_unknown(output_mocks):
    videos = [
        Video(video_id="live1", title="Live One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.get_video_durations", return_value={"live1": None}),
        patch("yt_ccc.config.os.getenv", return_value=None),
        patch("yt_ccc.crawler.logger.warning"),
    ):
        run(["channel123"], "api123", "out.json", skip_shorts=True)

    data = _written_data(output_mocks.file)
    assert [video["video_id"] for video in data[0]["videos"]] == ["live1"]


def test_run_skip_shorts_uses_environment_limit(output_mocks):
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.get_video_durations", return_value={"vid1": 240}),
        patch("yt_ccc.config.os.getenv", return_value="200"),
        patch("yt_ccc.crawler.logger.warning"),
    ):
        run(["channel123"], "api123", "out.json", skip_shorts=True)

    data = _written_data(output_mocks.file)
    assert [video["video_id"] for video in data[0]["videos"]] == ["vid1"]


def test_run_skip_shorts_does_not_fetch_durations_when_disabled(output_mocks):
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.get_video_durations") as mock_durations,
        patch("yt_ccc.crawler.logger.warning"),
    ):
        run(["channel123"], "api123", "out.json")

    mock_durations.assert_not_called()


def test_run_keeps_video_without_chapters_when_flag_is_enabled(output_mocks):
    videos = [
        Video(video_id="vid1", title="NOHUP", description="no timestamps here"),
        Video(video_id="vid2", title="Video Two", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
    ):
        run(
            ["channel123"],
            "api123",
            "out.json",
            keep_videos_without_chapters=True,
        )

    data = _written_data(output_mocks.file)
    assert data[0]["videos"] == [
        {
            "video_id": "vid1",
            "video_title": "NOHUP",
            "chapter_entries": [],
        },
        {
            "video_id": "vid2",
            "video_title": "Video Two",
            "chapter_entries": [
                {
                    "timestamp": "00:00:01",
                    "total_seconds": 1,
                    "text": "intro",
                    "youtube_url": "https://www.youtube.com/watch?v=vid2&t=1s",
                }
            ],
        },
    ]


def test_run_rejects_only_chapterless_videos_without_allow_empty(output_mocks):
    videos = [
        Video(video_id="vid1", title="NOHUP", description="no timestamps here"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        pytest.raises(EmptyDatasetError),
    ):
        run(
            ["channel123"],
            "api123",
            "out.json",
            keep_videos_without_chapters=True,
        )

    output_mocks.file.assert_not_called()
    output_mocks.replace.assert_not_called()


def test_run_keeps_only_chapterless_videos_with_flag_and_allow_empty(output_mocks):
    videos = [
        Video(video_id="vid1", title="NOHUP", description="no timestamps here"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
    ):
        run(
            ["channel123"],
            "api123",
            "out.json",
            allow_empty=True,
            keep_videos_without_chapters=True,
        )

    assert _written_data(output_mocks.file) == [
        {
            "channel_id": "channel123",
            "channel_title": "Channel One",
            "videos": [
                {
                    "video_id": "vid1",
                    "video_title": "NOHUP",
                    "chapter_entries": [],
                }
            ],
        }
    ]


def test_run_keeps_video_when_fallback_finds_no_chapters_and_keep_enabled(output_mocks):
    videos = [
        Video(video_id="vid1", title="Video One", description="no timestamps here"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.get_ytdlp_chapters", return_value={"vid1": []}),
        patch("yt_ccc.config.os.getenv", return_value=None),
        patch("yt_ccc.crawler.logger.warning"),
    ):
        run(
            ["channel123"],
            "api123",
            "out.json",
            allow_empty=True,
            keep_videos_without_chapters=True,
            fallback_to_yt_dlp=True,
        )

    assert _written_data(output_mocks.file) == [
        {
            "channel_id": "channel123",
            "channel_title": "Channel One",
            "videos": [
                {
                    "video_id": "vid1",
                    "video_title": "Video One",
                    "chapter_entries": [],
                }
            ],
        }
    ]


def test_run_omits_channel_when_no_videos_have_chapter_entries(output_mocks):
    videos = [
        Video(video_id="vid1", title="Video One", description="no timestamps here"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.logger.warning") as mock_warning,
        pytest.raises(EmptyDatasetError),
    ):
        run(["channel123"], "api123", "out.json")

    mock_warning.assert_called_once()
    output_mocks.file.assert_not_called()
    output_mocks.replace.assert_not_called()


def test_run_skips_timestamp_only_lines(output_mocks):
    videos = [
        Video(
            video_id="vid1",
            title="Video One",
            description="01:02:03 main topic\n00:05",
        ),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.description_chapters.logger.warning") as mock_warning,
    ):
        run(["channel123"], "api123", "out.json")

    mock_warning.assert_called_once_with(
        "Skipping timestamp-only line in video: %r [%s]",
        "Video One",
        "vid1",
    )
    data = _written_data(output_mocks.file)
    assert data[0]["videos"][0]["chapter_entries"] == [
        {
            "timestamp": "01:02:03",
            "total_seconds": 3723,
            "text": "main topic",
            "youtube_url": "https://www.youtube.com/watch?v=vid1&t=3723s",
        }
    ]


def test_run_writes_empty_list_when_no_videos_are_found_and_allowed(output_mocks):
    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=[]),
    ):
        run(["channel123"], "api123", "out.json", allow_empty=True)

    assert _written_data(output_mocks.file) == []
    output_mocks.replace.assert_called_once_with(Path("out.json"))


def test_run_does_not_write_output_when_a_channel_fails(output_mocks):
    with (
        patch(
            "yt_ccc.crawler.get_channel",
            side_effect=[_channel(), RuntimeError("later channel failed")],
        ),
        patch(
            "yt_ccc.crawler.get_videos_in_channel",
            return_value=[
                Video(video_id="vid1", title="Video One", description="00:01 intro")
            ],
        ),
        pytest.raises(RuntimeError),
    ):
        run(["channel123", "channel456"], "api123", "out.json")

    output_mocks.file.assert_not_called()
    output_mocks.replace.assert_not_called()


def test_run_stops_on_signal_and_writes_collected_chapters(output_mocks):
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
        Video(video_id="vid2", title="Video Two", description="00:02 second"),
    ]

    def extract_and_signal(video):
        entries = extract_chapter_entries(video)
        os.kill(os.getpid(), signal.SIGTERM)
        return entries

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()) as mock_channel,
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch(
            "yt_ccc.crawler.extract_chapter_entries",
            side_effect=extract_and_signal,
        ),
    ):
        run(["channel123"], "api123", "out.json")

    mock_channel.assert_called_once()
    data = _written_data(output_mocks.file)
    assert [video["video_id"] for video in data[0]["videos"]] == ["vid1"]


def test_run_stops_ytdlp_fallback_promptly_on_signal(output_mocks):
    videos = [
        Video(video_id=f"vid{i}", title=f"Video {i}", description="no timestamps")
        for i in range(4)
    ]
    calls = []

    def fake_get_chapters(video_id):
        calls.append(video_id)
        os.kill(os.getpid(), signal.SIGTERM)
        return [
            ChapterEntry(
                video_id=video_id,
                timestamp=Timestamp(hours=0, minutes=0, seconds=1),
                text="chapter",
            )
        ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch("yt_ccc.crawler.get_ytdlp_workers", return_value=1),
        patch(
            "yt_ccc.ytdlp_chapters.get_chapters_with_ytdlp",
            side_effect=fake_get_chapters,
        ),
        patch("yt_ccc.crawler.logger.warning"),
    ):
        run(["channel123"], "api123", "out.json", fallback_to_yt_dlp=True)

    assert calls == ["vid0"]
    data = _written_data(output_mocks.file)
    assert [video["video_id"] for video in data[0]["videos"]] == ["vid0"]


def test_run_writes_collected_channels_when_stop_requested_during_api_call(
    output_mocks,
):
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    with (
        patch(
            "yt_ccc.crawler.get_channel",
            side_effect=[_channel(), StopRequested("stop")],
        ),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
    ):
        run(["channel123", "channel456"], "api123", "out.json")

    data = _written_data(output_mocks.file)
    assert [channel["channel_id"] for channel in data] == ["channel123"]


def test_run_second_signal_exits_immediately(output_mocks):
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    def extract_and_signal_twice(video):
        os.kill(os.getpid(), signal.SIGINT)
        os.kill(os.getpid(), signal.SIGINT)
        return extract_chapter_entries(video)

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch(
            "yt_ccc.crawler.extract_chapter_entries",
            side_effect=extract_and_signal_twice,
        ),
        pytest.raises(KeyboardInterrupt),
    ):
        run(["channel123"], "api123", "out.json")

    output_mocks.file.assert_not_called()
    output_mocks.replace.assert_not_called()
    stop_requested.clear()


def test_run_rejects_smaller_output_and_keeps_existing_file(output_mocks, tmp_path):
    output_path = tmp_path / "out.json"
    output_path.write_text("x" * 10000)
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        pytest.raises(SmallerDatasetError),
    ):
        run(["channel123"], "api123", str(output_path))

    output_mocks.file.assert_not_called()
    output_mocks.replace.assert_not_called()
    assert output_path.read_text() == "x" * 10000


def test_run_writes_larger_output_over_existing_file(output_mocks, tmp_path):
    output_path = tmp_path / "out.json"
    output_path.write_text("x")
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
    ):
        run(["channel123"], "api123", str(output_path))

    output_mocks.replace.assert_called_once_with(Path(str(output_path)))


def test_run_writes_smaller_output_with_allow_smaller_output(output_mocks, tmp_path):
    output_path = tmp_path / "out.json"
    output_path.write_text("x" * 10000)
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
    ):
        run(
            ["channel123"],
            "api123",
            str(output_path),
            allow_smaller_output=True,
        )

    output_mocks.replace.assert_called_once_with(Path(str(output_path)))


def test_run_writes_empty_output_over_larger_file_with_allow_empty(
    output_mocks, tmp_path
):
    output_path = tmp_path / "out.json"
    output_path.write_text("x" * 10000)

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=[]),
    ):
        run(["channel123"], "api123", str(output_path), allow_empty=True)

    assert _written_data(output_mocks.file) == []
    output_mocks.replace.assert_called_once_with(Path(str(output_path)))


def test_run_rejects_smaller_output_on_stop_without_flag(output_mocks, tmp_path):
    output_path = tmp_path / "out.json"
    output_path.write_text("x" * 10000)
    videos = [
        Video(video_id="vid1", title="Video One", description="00:01 intro"),
    ]

    def extract_and_signal(video):
        entries = extract_chapter_entries(video)
        os.kill(os.getpid(), signal.SIGTERM)
        return entries

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch("yt_ccc.crawler.get_videos_in_channel", return_value=videos),
        patch(
            "yt_ccc.crawler.extract_chapter_entries",
            side_effect=extract_and_signal,
        ),
        pytest.raises(SmallerDatasetError),
    ):
        run(["channel123"], "api123", str(output_path))

    output_mocks.file.assert_not_called()
    output_mocks.replace.assert_not_called()
    stop_requested.clear()


def test_run_keeps_output_unchanged_when_signal_arrives_before_chapters(output_mocks):
    def fetch_and_signal(api_key, playlist_id):
        os.kill(os.getpid(), signal.SIGTERM)
        return []

    with (
        patch("yt_ccc.crawler.get_channel", return_value=_channel()),
        patch(
            "yt_ccc.crawler.get_videos_in_channel",
            side_effect=fetch_and_signal,
        ),
    ):
        run(["channel123"], "api123", "out.json")

    output_mocks.file.assert_not_called()
    output_mocks.replace.assert_not_called()
    stop_requested.clear()
