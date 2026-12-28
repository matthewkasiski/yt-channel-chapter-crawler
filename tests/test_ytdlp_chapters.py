from unittest.mock import patch

import pytest

from yt_ccc.models import ChapterEntry, Timestamp
from yt_ccc.ytdlp_chapters import get_chapters_with_ytdlp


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
