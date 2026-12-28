import logging

from .config import DEFAULT_SHORTS_MAX_SECONDS, get_shorts_max_seconds
from .dataset import write_json_atomic
from .description_chapters import extract_chapter_entries
from .youtube_api import get_channel, get_video_durations, get_videos_in_channel

logger = logging.getLogger(__name__)


class EmptyDatasetError(RuntimeError):
    pass


def run(
    channel_ids: list[str],
    api_key: str,
    output_file: str,
    allow_empty: bool = False,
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
            max_short_seconds = get_shorts_max_seconds()
            durations = get_video_durations(
                api_key, [video.video_id for video in videos]
            )

        logger.info("Processing video descriptions")
        video_objects: list[dict[str, object]] = []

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
            chapter_entries = extract_chapter_entries(video)

            if not chapter_entries:
                logger.warning(
                    "No chapter entries found in description for video: %r [%s]",
                    video.title,
                    video.video_id,
                )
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
    write_json_atomic(output_file, dataset)

    logger.info("Dataset written to %s", output_file)
