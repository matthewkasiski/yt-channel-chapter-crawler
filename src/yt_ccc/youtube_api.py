import requests

from .models import Channel, Video

API_URL = "https://www.googleapis.com/youtube/v3"


class YouTubeAPIError(RuntimeError):
    pass


def _get(url, params):
    try:
        r = requests.get(url, params=params, timeout=30)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as exc:
        raise YouTubeAPIError(f"YouTube API request failed: {exc}") from exc


def get_channel(api_key: str, channel_id: str) -> Channel:
    data = {"id": channel_id, "key": api_key, "part": "contentDetails,snippet"}
    response = _get(f"{API_URL}/channels", data)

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
            "key": api_key,
            "playlistId": playlist_id,
            "part": "snippet",
            "maxResults": "50",
        }
        if next_page_token:
            data["pageToken"] = next_page_token

        response = _get(f"{API_URL}/playlistItems", data)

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
