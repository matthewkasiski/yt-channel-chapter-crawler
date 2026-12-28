import contextlib
import json
import logging
import os
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed

from .models import ChapterEntry, Timestamp, Video
from .youtube_api import get_channel, get_videos_in_channel
from .ytdlp_chapters import get_chapters_with_ytdlp
from .youtube_api import get_channel, get_video_durations, get_videos_in_channel

logger = logging.getLogger(__name__)

YT_DLP_WORKERS_ENV = "YT_CRAWL_YTDLP_WORKERS"
DEFAULT_YT_DLP_WORKERS = 2

SHORTS_MAX_SECONDS_ENV = "YT_CRAWL_SHORTS_MAX_SECONDS"
DEFAULT_SHORTS_MAX_SECONDS = 180

TIMESTAMP_PATTERN = re.compile(
    r"^\s*(?P<timestamp>\d+:\d{2}(?::\d{2})?)(?:\.\d+)?(?=\s|$|[-–—|,]|:(?!\d))"
)


class EmptyDatasetError(RuntimeError):
    pass


def parse_timestamp(line: str) -> tuple[Timestamp, str] | None:
    """Parse a timestamped description line.

    Accepts MM:SS and HH:MM:SS prefixes. Returns the parsed timestamp
    and the remaining description text. Returns None if the line does
    not begin with a valid timestamp.
    """
    match = TIMESTAMP_PATTERN.match(line)
    if match is None:
        return None

    raw_timestamp = match.group("timestamp")
    try:
        parts = [int(part) for part in raw_timestamp.split(":")]
    except ValueError:
        return None

    if len(parts) == 2:
        minutes, seconds = parts
        hours, minutes = divmod(minutes, 60)
    else:
        hours, minutes, seconds = parts

    try:
        timestamp = Timestamp(
            hours=hours,
            minutes=minutes,
            seconds=seconds,
        )
    except ValueError:
        return None

    description = line[match.end() :].lstrip(" \t-–—:|,").strip()
    return timestamp, description


def _extract_chapter_entries(video: Video) -> list[ChapterEntry]:
    chapter_entries: list[ChapterEntry] = []

    for line in video.description.splitlines():
        parsed = parse_timestamp(line)
        if parsed is None:
            logger.debug(
                "Skipped line (no time prefix) in video: %r [%s]: %r",
                video.title,
                video.video_id,
                line,
            )
            continue

        timestamp, text = parsed
        if not text:
            logger.warning(
                "Skipping timestamp-only line in video: %r [%s]",
                video.title,
                video.video_id,
            )
            continue

        chapter_entries.append(
            ChapterEntry(
                video_id=video.video_id,
                timestamp=timestamp,
                text=text,
            )
        )

    return chapter_entries


def _extract_ytdlp_chapter_entries(video: Video) -> list[ChapterEntry]:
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


def _get_positive_int_env(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if raw_value is None or raw_value.strip() == "":
        return default

    try:
        value = int(raw_value)
    except ValueError:
        value = 0

    if value < 1:
        logger.warning(
            "Ignoring invalid %s value %r; using %d",
            name,
            raw_value,
            default,
        )
        return default

    return value


def _get_ytdlp_workers() -> int:
    return _get_positive_int_env(YT_DLP_WORKERS_ENV, DEFAULT_YT_DLP_WORKERS)


def _get_ytdlp_chapters(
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
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(_extract_ytdlp_chapter_entries, video): video
            for video in videos
        }
        for done_count, future in enumerate(as_completed(futures), start=1):
            video = futures[future]
            results[video.video_id] = future.result()
            logger.info(
                "yt-dlp fallback progress: %d/%d done, %d remaining",
                done_count,
                total,
                total - done_count,
            )

    return results


def _get_shorts_max_seconds() -> int:
    raw_value = os.getenv(SHORTS_MAX_SECONDS_ENV)
    if raw_value is None or raw_value.strip() == "":
        return DEFAULT_SHORTS_MAX_SECONDS

    try:
        value = int(raw_value)
    except ValueError:
        value = 0

    if value < 1:
        logger.warning(
            "Ignoring invalid %s value %r; using %d",
            SHORTS_MAX_SECONDS_ENV,
            raw_value,
            DEFAULT_SHORTS_MAX_SECONDS,
        )
        return DEFAULT_SHORTS_MAX_SECONDS

    return value


def _write_json_atomic(output_file: str, data: object) -> None:
    dataset_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    output_dir = os.path.dirname(os.path.abspath(output_file))
    prefix = f".{os.path.basename(output_file)}."
    fd, temp_file = tempfile.mkstemp(dir=output_dir, prefix=prefix, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as dataset_file:
            dataset_file.write(dataset_json)
        os.replace(temp_file, output_file)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(temp_file)
        raise


def run(
    channel_ids: list[str],
    api_key: str,
    output_file: str,
    allow_empty: bool = False,
    fallback_to_yt_dlp: bool = False,
    skip_shorts: bool = False,
) -> None:
    """Collect chapter entries from the videos in the given channels."""
    dataset: list[dict[str, object]] = []

    for channel_id in channel_ids:
        logger.info(
            "Gathering uploaded videos and live streams for %r",
            channel_id,
        )
        channel = get_channel(api_key=api_key, channel_id=channel_id)
        videos = get_videos_in_channel(
            api_key=api_key,
            playlist_id=channel.uploads_playlist_id,
        )

        durations: dict[str, int | None] = {}
        max_short_seconds = DEFAULT_SHORTS_MAX_SECONDS
        if skip_shorts:
            max_short_seconds = _get_shorts_max_seconds()
            durations = get_video_durations(
                api_key, [video.video_id for video in videos]
            )

        logger.info("Processing video descriptions")
        processed: list[tuple[Video, list[ChapterEntry], bool]] = []
        fallback_videos: list[Video] = []

        for video in videos:
            duration = durations.get(video.video_id)
            if duration is not None and duration <= max_short_seconds:
                logger.info(
                    "Skipping short video: %r [%s] (%ds <= %ds)",
                    video.title,
                    video.video_id,
                    duration,
                    max_short_seconds,
                )
                continue

            logger.info(
                "Processing video: %r [%s]",
                video.title,
                video.video_id,
            )
            chapter_entries = _extract_chapter_entries(video)
            needs_fallback = False

            if not chapter_entries:
                logger.warning(
                    "No chapter entries found in description for video: %r [%s]",
                    video.title,
                    video.video_id,
                )
                if fallback_to_yt_dlp:
                    needs_fallback = True
                    fallback_videos.append(video)

            processed.append((video, chapter_entries, needs_fallback))

        ytdlp_chapters = _get_ytdlp_chapters(
            fallback_videos,
            _get_ytdlp_workers(),
        )

        video_objects: list[dict[str, object]] = []
        for video, chapter_entries, needs_fallback in processed:
            if needs_fallback:
                chapter_entries = ytdlp_chapters.get(video.video_id, [])

            if not chapter_entries:
                continue

            video_objects.append(
                {
                    "video_id": video.video_id,
                    "video_title": video.title,
                    "chapter_entries": [entry.to_dict() for entry in chapter_entries],
                }
            )

        if video_objects:
            dataset.append(
                {
                    "channel_id": channel_id,
                    "channel_title": channel.title,
                    "videos": video_objects,
                }
            )

    if not dataset and not allow_empty:
        raise EmptyDatasetError(
            "No chapter entries found; existing output file was not changed. "
            "Pass --allow-empty to write an empty dataset."
        )

    logger.info("Serializing data to JSON format")
    logger.info("Writing dataset...")
    _write_json_atomic(output_file, dataset)

    logger.info("Dataset written to %s", output_file)
