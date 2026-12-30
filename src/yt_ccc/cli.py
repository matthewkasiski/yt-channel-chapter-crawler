import argparse
import importlib.metadata
import logging
import sys

from .config import API_KEY_ENV, SHORTS_MAX_SECONDS_ENV, get_api_key
from .crawler import EmptyDatasetError, SmallerDatasetError, run
from .youtube_api import YouTubeAPIError

logger = logging.getLogger(__name__)

STARTUP_EVENT = "yt-ccc.startup"


def _get_version() -> str:
    try:
        return importlib.metadata.version("yt-ccc")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


class _VersionAction(argparse.Action):
    def __init__(self, option_strings, dest=argparse.SUPPRESS, **kwargs):
        super().__init__(option_strings, dest, nargs=0, **kwargs)

    def __call__(self, parser, namespace, values, option_string=None):
        sys.stdout.write(f"{_get_version()}\n")
        parser.exit()


def build_parser():
    parser = argparse.ArgumentParser(description="Generate the dataset for the web app")
    parser.add_argument(
        "-c",
        "--yt-channel-id",
        "--yt_channel_id",
        dest="yt_channel_id",
        required=True,
        action="append",
        help="YouTube Channel ID to parse (can be provided multiple times)",
    )
    parser.add_argument(
        "-o",
        "--output-file",
        "--output_file",
        dest="output_file",
        default="dataset.json",
        help="Output JSON file path",
    )
    parser.add_argument(
        "--allow-empty",
        action="store_true",
        help="Write an empty dataset when no chapter entries are found",
    )
    parser.add_argument(
        "--allow-smaller-output",
        action="store_true",
        help="Write the output file even when it is smaller than the existing file",
    )
    parser.add_argument(
        "--keep-videos-without-chapters",
        action="store_true",
        help="Include videos with no chapter entries and an empty chapter_entries list",
    )
    parser.add_argument(
        "--fallback-to-yt-dlp",
        action="store_true",
        help=(
            "Use yt-dlp to get chapters for videos without chapters in "
            "the description"
        ),
    )
    parser.add_argument(
        "--skip-shorts",
        action="store_true",
        help=(
            "Skip videos with a duration of 180 seconds or less (Shorts); "
            f"set {SHORTS_MAX_SECONDS_ENV} to change the limit"
        ),
    )
    parser.add_argument(
        "--version",
        action=_VersionAction,
        help="Show version and exit",
    )
    return parser


def cli():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    args = build_parser().parse_args()
    version = _get_version()
    logger.info(
        "yt-ccc version %s",
        version,
        extra={"event": STARTUP_EVENT, "version": version},
    )
    api_key = get_api_key()

    if not api_key:
        logger.error("No API key; set %s", API_KEY_ENV)
        raise SystemExit(1)

    try:
        run(
            args.yt_channel_id,
            api_key,
            args.output_file,
            allow_empty=args.allow_empty,
            allow_smaller_output=args.allow_smaller_output,
            keep_videos_without_chapters=args.keep_videos_without_chapters,
            fallback_to_yt_dlp=args.fallback_to_yt_dlp,
            skip_shorts=args.skip_shorts,
        )
    except (YouTubeAPIError, EmptyDatasetError, SmallerDatasetError, OSError) as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc
    except KeyboardInterrupt:
        logger.info("Stopped by user")
        raise SystemExit(130) from None


if __name__ == "__main__":
    cli()
