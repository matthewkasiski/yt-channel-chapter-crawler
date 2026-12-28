"""Fetch chapters from YouTube with yt-dlp."""

import logging
import math
from concurrent.futures import (
    FIRST_COMPLETED,
    ThreadPoolExecutor,
    as_completed,
    wait,
)

import yt_dlp

from .models import (
    SECONDS_PER_HOUR,
    SECONDS_PER_MINUTE,
    ChapterEntry,
    Timestamp,
    Video,
)
from .stop import stop_requested

logger = logging.getLogger(__name__)


def _timestamp_from_seconds(total_seconds: object) -> Timestamp:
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


def extract_ytdlp_chapter_entries(video: Video) -> list[ChapterEntry]:
    try:
        chapter_entries = get_chapters_with_ytdlp(video.video_id)
    except Exception:
        logger.warning(
            "yt-dlp could not get chapters for video: %r [%s]",
            video.title,
            video.video_id,
            exc_info=True,
        )
        return []

    if chapter_entries:
        logger.info(
            "Using %d yt-dlp chapters for video: %r [%s]",
            len(chapter_entries),
            video.title,
            video.video_id,
        )
    else:
        logger.warning(
            "No yt-dlp chapters found for video: %r [%s]",
            video.title,
            video.video_id,
        )
    return chapter_entries


def get_ytdlp_chapters(
    videos: list[Video],
    workers: int,
) -> dict[str, list[ChapterEntry]]:
    if not videos:
        return {}

    total = len(videos)
    logger.info(
        "Fetching yt-dlp chapters for %d video(s) with %d worker(s)",
        total,
        workers,
    )

    results: dict[str, list[ChapterEntry]] = {}
    executor = ThreadPoolExecutor(max_workers=workers)
    futures = {
        executor.submit(extract_ytdlp_chapter_entries, video): video for video in videos
    }
    pending = set(futures)
    done_count = 0
    try:
        while pending:
            if stop_requested.is_set():
                for future in pending:
                    future.cancel()
                pending = {future for future in pending if not future.cancelled()}
                break
            done, pending = wait(pending, timeout=0.1, return_when=FIRST_COMPLETED)
            for future in done:
                video = futures[future]
                results[video.video_id] = future.result()
                done_count += 1
                logger.info(
                    "yt-dlp fallback progress: %d/%d done, %d remaining",
                    done_count,
                    total,
                    total - done_count,
                )
        for future in as_completed(pending):
            video = futures[future]
            results[video.video_id] = future.result()
    finally:
        executor.shutdown(wait=True, cancel_futures=True)

    return results
