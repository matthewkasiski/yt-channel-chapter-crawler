import logging
import signal
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .config import (
    DEFAULT_SHORTS_MAX_SECONDS,
    get_shorts_max_seconds,
    get_ytdlp_workers,
)
from .dataset import serialize_json, write_json_atomic
from .description_chapters import extract_chapter_entries
from .models import ChapterEntry, Video
from .stop import StopRequested, stop_requested
from .youtube_api import get_channel, get_video_durations, get_videos_in_channel
from .ytdlp_chapters import get_ytdlp_chapters

logger = logging.getLogger(__name__)


class EmptyDatasetError(RuntimeError):
    pass


class SmallerDatasetError(RuntimeError):
    pass


def _request_stop(signum: int, frame: object) -> None:
    name = signal.Signals(signum).name
    if stop_requested.is_set():
        logger.info("Received %s again; exiting now", name)
        raise KeyboardInterrupt
    logger.info(
        "Received %s; stopping after current work",
        name,
    )
    stop_requested.set()


@contextmanager
def _stop_handlers() -> Iterator[None]:
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    previous_handlers = {}
    for sig in (signal.SIGTERM, signal.SIGINT):
        previous_handlers[sig] = signal.getsignal(sig)
        signal.signal(sig, _request_stop)
    try:
        yield
    finally:
        for sig, handler in previous_handlers.items():
            signal.signal(sig, handler)


def run(
    channel_ids: list[str],
    api_key: str,
    output_file: str,
    allow_empty: bool = False,
    allow_smaller_output: bool = False,
    keep_videos_without_chapters: bool = False,
    fallback_to_yt_dlp: bool = False,
    skip_shorts: bool = False,
) -> None:
    """Collect chapter entries from the videos in the given channels."""
    dataset: list[dict[str, object]] = []
    has_chapter_entries = False

    stop_requested.clear()
    with _stop_handlers():
        for channel_id in channel_ids:
            if stop_requested.is_set():
                break

            try:
                channel = get_channel(api_key=api_key, channel_id=channel_id)
                logger.info(
                    "Gathering uploaded videos and live streams for %r (%s)",
                    channel.title,
                    channel_id,
                )
                videos = get_videos_in_channel(
                    api_key=api_key,
                    playlist_id=channel.uploads_playlist_id,
                )

                durations: dict[str, int | None] = {}
                max_short_seconds = DEFAULT_SHORTS_MAX_SECONDS
                if skip_shorts:
                    max_short_seconds = get_shorts_max_seconds()
                    durations = get_video_durations(
                        api_key, [video.video_id for video in videos]
                    )
            except StopRequested:
                logger.info("Stop requested during API request")
                break

            logger.info("Processing video descriptions")
            processed: list[tuple[Video, list[ChapterEntry], bool]] = []
            fallback_videos: list[Video] = []

            for video in videos:
                if stop_requested.is_set():
                    break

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
                chapter_entries = extract_chapter_entries(video)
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

            if stop_requested.is_set():
                fallback_videos = []

            ytdlp_chapters = get_ytdlp_chapters(
                fallback_videos,
                get_ytdlp_workers(),
            )

            video_objects: list[dict[str, object]] = []
            for video, chapter_entries, needs_fallback in processed:
                if needs_fallback:
                    chapter_entries = ytdlp_chapters.get(video.video_id, [])

                if chapter_entries:
                    has_chapter_entries = True
                elif not keep_videos_without_chapters:
                    continue

                video_objects.append(
                    {
                        "video_id": video.video_id,
                        "video_title": video.title,
                        "chapter_entries": [
                            entry.to_dict() for entry in chapter_entries
                        ],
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

            if stop_requested.is_set():
                break

    if stop_requested.is_set() and not has_chapter_entries:
        logger.info(
            "Stop requested before any chapter entries were collected; "
            "existing output file was not changed"
        )
        return

    if not has_chapter_entries and not allow_empty:
        raise EmptyDatasetError(
            "No chapter entries found; existing output file was not changed. "
            "Pass --allow-empty to write an empty dataset."
        )

    if not allow_smaller_output and not allow_empty:
        output_path = Path(output_file)
        if output_path.is_file():
            existing_size = output_path.stat().st_size
            new_size = len(serialize_json(dataset).encode("utf-8"))
            if new_size < existing_size:
                raise SmallerDatasetError(
                    f"New dataset is smaller than existing output file "
                    f"({new_size} < {existing_size} bytes); existing output file "
                    "was not changed. Pass --allow-smaller-output to write it."
                )

    logger.info("Serializing data to JSON format")
    logger.info("Writing dataset...")
    write_json_atomic(output_file, dataset)

    logger.info("Dataset written to %s", output_file)
