import time

import requests

from .models import Channel, Video

API_URL = "https://www.googleapis.com/youtube/v3"
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = 1.0
MAX_RETRY_DELAY_SECONDS = 60

_session = requests.Session()


class YouTubeAPIError(RuntimeError):
    pass


def _redact(message: str, api_key: str) -> str:
    return message.replace(api_key, "***") if api_key else message


def _retry_delay(response, attempt: int) -> float:
    retry_after = response.headers.get("Retry-After")
    if retry_after:
        try:
            delay = max(0.0, float(retry_after))
            return min(delay, MAX_RETRY_DELAY_SECONDS)
        except ValueError:
            pass
    return RETRY_BACKOFF_SECONDS * attempt


def _get(url, params, api_key):
    headers = {"x-goog-api-key": api_key}

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = _session.get(url, params=params, headers=headers, timeout=30)
            if (
                response.status_code in RETRYABLE_STATUS_CODES
                and attempt < MAX_ATTEMPTS
            ):
                time.sleep(_retry_delay(response, attempt))
                continue
            response.raise_for_status()
            return response.json()
        except (requests.ConnectionError, requests.Timeout) as exc:
            if attempt < MAX_ATTEMPTS:
                time.sleep(RETRY_BACKOFF_SECONDS * attempt)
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
        return Channel(
            title=item["snippet"]["title"],
            uploads_playlist_id=item["contentDetails"]["relatedPlaylists"]["uploads"],
        )
    except (KeyError, IndexError) as e:
        raise YouTubeAPIError("Could not resolve channel metadata") from e


def get_videos_in_channel(api_key: str, playlist_id: str) -> list[Video]:
    output: list[Video] = []
    next_page_token = None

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
                output.append(
                    Video(
                        video_id=snippet["resourceId"]["videoId"],
                        title=snippet.get("title", ""),
                        description=snippet.get("description", ""),
                    )
                )
        except (KeyError, TypeError) as e:
            raise YouTubeAPIError("Could not parse playlist item") from e

        next_page_token = response.get("nextPageToken")
        if not next_page_token:
            break

    return output
