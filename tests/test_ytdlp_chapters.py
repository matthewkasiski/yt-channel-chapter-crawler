from unittest.mock import patch

import pytest

from yt_ccc.models import ChapterEntry, Timestamp, Video
from yt_ccc.ytdlp_chapters import (
    extract_ytdlp_chapter_entries,
    get_chapters_with_ytdlp,
    get_ytdlp_chapters,
)


def test_get_chapters_with_ytdlp_parses_chapters():
    info = {
        "chapters": [
            {"start_time": 0, "title": "Intro"},
            {"start_time": 49.147, "title": " Running the script "},
            {"start_time": 3723, "title": "Later"},
            {"start_time": 3800, "title": ""},
            {"title": "No start"},
        ]
    }

    with patch("yt_ccc.ytdlp_chapters.yt_dlp.YoutubeDL") as mock_ydl:
        mock_ydl.return_value.__enter__.return_value.extract_info.return_value = info
        chapters = get_chapters_with_ytdlp("vid1")

    assert chapters == [
        ChapterEntry(
            video_id="vid1",
            timestamp=Timestamp(hours=0, minutes=0, seconds=0),
            text="Intro",
        ),
        ChapterEntry(
            video_id="vid1",
            timestamp=Timestamp(hours=0, minutes=0, seconds=49),
            text="Running the script",
        ),
        ChapterEntry(
            video_id="vid1",
            timestamp=Timestamp(hours=1, minutes=2, seconds=3),
            text="Later",
        ),
    ]


def test_get_chapters_with_ytdlp_returns_empty_list_when_no_chapters():
    with patch("yt_ccc.ytdlp_chapters.yt_dlp.YoutubeDL") as mock_ydl:
        mock_ydl.return_value.__enter__.return_value.extract_info.return_value = {}
        chapters = get_chapters_with_ytdlp("vid1")

    assert chapters == []


@pytest.mark.parametrize(
    "info",
    [
        None,
        {"chapters": None},
        {"chapters": "bad"},
        {"chapters": [None]},
        {"chapters": [{"start_time": 1, "title": 5}]},
        {"chapters": [{"start_time": 1, "title": "   "}]},
        {"chapters": [{"start_time": float("inf"), "title": "Bad"}]},
        {"chapters": [{"start_time": float("nan"), "title": "Bad"}]},
        {"chapters": [{"start_time": True, "title": "Bad"}]},
        {"chapters": [{"start_time": "10", "title": "Bad"}]},
        {"chapters": [{"start_time": None, "title": "Bad"}]},
    ],
)
def test_get_chapters_with_ytdlp_returns_empty_list_for_invalid_data(info):
    with patch("yt_ccc.ytdlp_chapters.yt_dlp.YoutubeDL") as mock_ydl:
        mock_ydl.return_value.__enter__.return_value.extract_info.return_value = info
        assert get_chapters_with_ytdlp("vid1") == []


def test_get_chapters_with_ytdlp_clamps_negative_and_keeps_large_start_times():
    info = {
        "chapters": [
            {"start_time": -5, "title": "Negative"},
            {"start_time": 10**100, "title": "Huge"},
        ]
    }
    with patch("yt_ccc.ytdlp_chapters.yt_dlp.YoutubeDL") as mock_ydl:
        mock_ydl.return_value.__enter__.return_value.extract_info.return_value = info
        chapters = get_chapters_with_ytdlp("vid1")

    huge_hours, remainder = divmod(10**100, 3600)
    huge_minutes, huge_seconds = divmod(remainder, 60)
    assert chapters == [
        ChapterEntry(
            video_id="vid1",
            timestamp=Timestamp(hours=0, minutes=0, seconds=0),
            text="Negative",
        ),
        ChapterEntry(
            video_id="vid1",
            timestamp=Timestamp(
                hours=huge_hours,
                minutes=huge_minutes,
                seconds=huge_seconds,
            ),
            text="Huge",
        ),
    ]


def test_extract_ytdlp_chapter_entries_logs_warning_when_none_found():
    video = Video(video_id="vid1", title="Video One", description="")

    with (
        patch("yt_ccc.ytdlp_chapters.get_chapters_with_ytdlp", return_value=[]),
        patch("yt_ccc.ytdlp_chapters.logger.warning") as mock_warning,
    ):
        assert extract_ytdlp_chapter_entries(video) == []

    mock_warning.assert_called_once_with(
        "No yt-dlp chapters found for video: %r [%s]",
        "Video One",
        "vid1",
    )


def test_extract_ytdlp_chapter_entries_logs_info_when_found():
    video = Video(video_id="vid1", title="Video One", description="")
    entries = [
        ChapterEntry(
            video_id="vid1",
            timestamp=Timestamp(hours=0, minutes=0, seconds=0),
            text="Intro",
        )
    ]

    with (
        patch("yt_ccc.ytdlp_chapters.get_chapters_with_ytdlp", return_value=entries),
        patch("yt_ccc.ytdlp_chapters.logger.info") as mock_info,
    ):
        assert extract_ytdlp_chapter_entries(video) == entries

    mock_info.assert_called_once_with(
        "Using %d yt-dlp chapters for video: %r [%s]",
        1,
        "Video One",
        "vid1",
    )


def test_extract_ytdlp_chapter_entries_catches_errors():
    video = Video(video_id="vid1", title="Video One", description="")

    with (
        patch(
            "yt_ccc.ytdlp_chapters.get_chapters_with_ytdlp",
            side_effect=RuntimeError("extract failed"),
        ),
        patch("yt_ccc.ytdlp_chapters.logger.warning") as mock_warning,
    ):
        assert extract_ytdlp_chapter_entries(video) == []

    mock_warning.assert_called_once_with(
        "yt-dlp could not get chapters for video: %r [%s]",
        "Video One",
        "vid1",
        exc_info=True,
    )


def test_get_ytdlp_chapters_returns_empty_dict_for_no_videos():
    assert get_ytdlp_chapters([], workers=2) == {}


def test_get_ytdlp_chapters_logs_progress_with_remaining_count():
    videos = [
        Video(video_id="vid1", title="Video One", description=""),
        Video(video_id="vid2", title="Video Two", description=""),
        Video(video_id="vid3", title="Video Three", description=""),
    ]

    with (
        patch("yt_ccc.ytdlp_chapters.get_chapters_with_ytdlp", return_value=[]),
        patch("yt_ccc.ytdlp_chapters.logger.info") as mock_info,
    ):
        result = get_ytdlp_chapters(videos, workers=2)

    assert result == {"vid1": [], "vid2": [], "vid3": []}
    messages = [call.args[0] % call.args[1:] for call in mock_info.call_args_list]
    progress_messages = [
        message
        for message in messages
        if message.startswith("yt-dlp fallback progress:")
    ]
    assert progress_messages == [
        "yt-dlp fallback progress: 1/3 done, 2 remaining",
        "yt-dlp fallback progress: 2/3 done, 1 remaining",
        "yt-dlp fallback progress: 3/3 done, 0 remaining",
    ]
