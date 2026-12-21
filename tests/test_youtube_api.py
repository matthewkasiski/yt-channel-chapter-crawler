from unittest.mock import patch

import pytest
import requests

from yt_ccc.models import Channel, Video
from yt_ccc.youtube_api import YouTubeAPIError, get_channel, get_videos_in_channel


def test_get_channel():
    response = {
        "items": [
            {
                "snippet": {"title": "Example channel"},
                "contentDetails": {
                    "relatedPlaylists": {"uploads": "UPLOADS_PLAYLIST_ID"}
                },
            }
        ]
    }

    with patch("yt_ccc.youtube_api._get", return_value=response) as mock_get:
        channel = get_channel("api123", "channel123")

    assert channel == Channel(
        title="Example channel",
        uploads_playlist_id="UPLOADS_PLAYLIST_ID",
    )
    assert mock_get.call_args.args[1]["part"] == "contentDetails,snippet"


def test_get_channel_raises_when_request_fails():
    with (
        patch(
            "yt_ccc.youtube_api.requests.get",
            side_effect=requests.ConnectionError("connection lost"),
        ),
        pytest.raises(YouTubeAPIError, match="YouTube API request failed"),
    ):
        get_channel("api123", "channel123")


def test_get_channel_raises_when_channel_is_missing():
    with (
        patch("yt_ccc.youtube_api._get", return_value={"items": []}),
        pytest.raises(YouTubeAPIError),
    ):
        get_channel("api123", "channel123")


def test_get_videos_in_channel_raises_on_malformed_item():
    with (
        patch(
            "yt_ccc.youtube_api._get",
            return_value={"items": [{"snippet": {}}]},
        ),
        pytest.raises(YouTubeAPIError, match="Could not parse playlist item"),
    ):
        get_videos_in_channel("api123", "UPLOADS_PLAYLIST_ID")


def test_get_videos_in_channel_paginates():
    first = {
        "items": [
            {
                "snippet": {
                    "publishedAt": "2024-01-01T00:00:00Z",
                    "resourceId": {"videoId": "vid1"},
                    "title": "Video One",
                    "description": "desc1",
                }
            }
        ],
        "nextPageToken": "TOKEN",
    }
    second = {
        "items": [
            {
                "snippet": {
                    "publishedAt": "2024-01-02T00:00:00Z",
                    "resourceId": {"videoId": "vid2"},
                    "title": "Video Two",
                    "description": "desc2",
                }
            }
        ]
    }

    with patch("yt_ccc.youtube_api._get", side_effect=[first, second]) as mock_get:
        videos = get_videos_in_channel("api123", "UPLOADS_PLAYLIST_ID")

    assert videos == [
        Video(video_id="vid1", title="Video One", description="desc1"),
        Video(video_id="vid2", title="Video Two", description="desc2"),
    ]
    assert mock_get.call_args_list[1].args[1]["pageToken"] == "TOKEN"
