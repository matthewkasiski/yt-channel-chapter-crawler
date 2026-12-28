"""Fetch chapters from YouTube with yt-dlp."""

import logging
import math

import yt_dlp

from .models import ChapterEntry, Timestamp

logger = logging.getLogger(__name__)

SECONDS_PER_HOUR = 3600
SECONDS_PER_MINUTE = 60


def _timestamp_from_seconds(total_seconds: float) -> Timestamp:
    if isinstance(total_seconds, bool) or not isinstance(total_seconds, (int, float)):
        raise TypeError("start_time must be a number")
    if isinstance(total_seconds, float) and not math.isfinite(total_seconds):
        raise ValueError("start_time must be finite")
    total = max(0, int(total_seconds))
    hours, remainder = divmod(total, SECONDS_PER_HOUR)
    minutes, seconds = divmod(remainder, SECONDS_PER_MINUTE)
    return Timestamp(hours=hours, minutes=minutes, seconds=seconds)


def get_chapters_with_ytdlp(video_id: str) -> list[ChapterEntry]:
    """Return the chapters yt-dlp finds for a video."""
    options = {"quiet": True, "no_warnings": True, "skip_download": True}
    url = f"https://www.youtube.com/watch?v={video_id}"

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=False)

    if not isinstance(info, dict):
        return []

    chapters = info.get("chapters")
    if not isinstance(chapters, list):
        return []

    entries: list[ChapterEntry] = []
    for chapter in chapters:
        if not isinstance(chapter, dict):
            logger.debug("Skipped yt-dlp chapter with wrong type: %r", chapter)
            continue
        raw_title = chapter.get("title")
        if not isinstance(raw_title, str):
            logger.debug("Skipped yt-dlp chapter without title: %r", chapter)
            continue
        text = raw_title.strip()
        if not text:
            continue
        try:
            timestamp = _timestamp_from_seconds(chapter.get("start_time"))
        except (TypeError, ValueError):
            logger.debug("Skipped yt-dlp chapter without start time: %r", chapter)
            continue
        entries.append(ChapterEntry(video_id=video_id, timestamp=timestamp, text=text))

    return entries
