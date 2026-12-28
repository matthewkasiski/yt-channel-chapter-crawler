import re
import time
from datetime import UTC
from email.utils import parsedate_to_datetime

import requests

from .models import Channel, Video
from .stop import StopRequested, stop_requested

API_URL = "https://www.googleapis.com/youtube/v3"
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = 1.0
MAX_RETRY_DELAY_SECONDS = 60
VIDEOS_PER_BATCH = 50
DURATION_PATTERN = re.compile(
    r"^PT(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?$"
)

_session = requests.Session()


class YouTubeAPIError(RuntimeError):
    pass


def _redact(message: str, api_key: str) -> str:
    return message.replace(api_key, "***") if api_key else message


def _retry_delay(response, attempt: int) -> float:
    retry_after = response.headers.get("Retry-After")
    if retry_after:
        try:
            delay = float(retry_after)
        except ValueError:
            pass
        else:
            return min(max(0.0, delay), MAX_RETRY_DELAY_SECONDS)

        try:
            retry_at = parsedate_to_datetime(retry_after)
        except (TypeError, ValueError):
            retry_at = None
        if retry_at is not None:
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=UTC)
            delay = retry_at.timestamp() - time.time()
            return min(max(0.0, delay), MAX_RETRY_DELAY_SECONDS)
    return RETRY_BACKOFF_SECONDS * attempt


def _get(url, params, api_key):
    headers = {"x-goog-api-key": api_key}

    for attempt in range(1, MAX_ATTEMPTS + 1):
        if stop_requested.is_set():
            raise StopRequested("Stop requested during YouTube API request")
        try:
            response = _session.get(url, params=params, headers=headers, timeout=30)
            if (
                response.status_code in RETRYABLE_STATUS_CODES
                and attempt < MAX_ATTEMPTS
            ):
                if stop_requested.wait(_retry_delay(response, attempt)):
                    raise StopRequested(
                        "Stop requested during YouTube API request"
                    ) from None
                continue
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise YouTubeAPIError("YouTube API returned unexpected data")
            return data
        except (requests.ConnectionError, requests.Timeout) as exc:
            if attempt < MAX_ATTEMPTS:
                if stop_requested.wait(RETRY_BACKOFF_SECONDS * attempt):
                    raise StopRequested(
                        "Stop requested during YouTube API request"
                    ) from exc
                continue
            raise YouTubeAPIError(
                f"YouTube API request failed: {_redact(str(exc), api_key)}"
            ) from exc
        except requests.RequestException as exc:
            raise YouTubeAPIError(
                f"YouTube API request failed: {_redact(str(exc), api_key)}"
            ) from exc

    raise YouTubeAPIError("YouTube API request failed after retries")


def get_channel(api_key: str, channel_id: str) -> Channel:
    data = {"id": channel_id, "part": "contentDetails,snippet"}
    response = _get(f"{API_URL}/channels", data, api_key)

    try:
        item = response["items"][0]
        title = item["snippet"]["title"]
        uploads_playlist_id = item["contentDetails"]["relatedPlaylists"]["uploads"]
    except (KeyError, IndexError, TypeError) as e:
        raise YouTubeAPIError("Could not resolve channel metadata") from e
    if not isinstance(title, str) or not isinstance(uploads_playlist_id, str):
        raise YouTubeAPIError("Could not resolve channel metadata")
    return Channel(title=title, uploads_playlist_id=uploads_playlist_id)


def _parse_duration_seconds(raw_duration: str) -> int | None:
    """Convert a YouTube ISO 8601 duration to seconds, or None if unknown."""
    match = DURATION_PATTERN.match(raw_duration)
    if match is None:
        return None
    hours, minutes, seconds = match.group("hours", "minutes", "seconds")
    total = int(hours or 0) * 3600 + int(minutes or 0) * 60 + int(seconds or 0)
    return total or None


def get_video_durations(api_key: str, video_ids: list[str]) -> dict[str, int | None]:
    """Return video durations in seconds for the given video ids."""
    durations: dict[str, int | None] = {}

    for start in range(0, len(video_ids), VIDEOS_PER_BATCH):
        batch = video_ids[start : start + VIDEOS_PER_BATCH]
        data = {
            "id": ",".join(batch),
            "part": "contentDetails",
        }
        response = _get(f"{API_URL}/videos", data, api_key)

        try:
            for item in response.get("items", []):
                video_id = item["id"]
                raw_duration = item["contentDetails"]["duration"]
                durations[video_id] = _parse_duration_seconds(raw_duration)
        except (KeyError, TypeError, ValueError) as e:
            raise YouTubeAPIError("Could not parse video duration") from e

    return durations


def get_videos_in_channel(api_key: str, playlist_id: str) -> list[Video]:
    output: list[Video] = []
    next_page_token: str | None = None
    seen_page_tokens: set[str] = set()

    while True:
        data = {
            "playlistId": playlist_id,
            "part": "snippet",
            "maxResults": "50",
        }
        if next_page_token:
            data["pageToken"] = next_page_token

        response = _get(f"{API_URL}/playlistItems", data, api_key)

        try:
            for video in response.get("items", []):
                snippet = video["snippet"]
                video_id = snippet["resourceId"]["videoId"]
                title = snippet.get("title", "")
                description = snippet.get("description", "")
                if not (
                    isinstance(video_id, str)
                    and isinstance(title, str)
                    and isinstance(description, str)
                ):
                    raise YouTubeAPIError("Could not parse playlist item")
                output.append(
                    Video(
                        video_id=video_id,
                        title=title,
                        description=description,
                    )
                )
        except (KeyError, TypeError, AttributeError) as e:
            raise YouTubeAPIError("Could not parse playlist item") from e

        next_page_token = response.get("nextPageToken")
        if not next_page_token:
            break
        if next_page_token in seen_page_tokens:
            raise YouTubeAPIError("YouTube API returned a repeated page token")
        seen_page_tokens.add(next_page_token)

    return output
