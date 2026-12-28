from datetime import UTC, datetime
from email.utils import format_datetime
from unittest.mock import patch

import pytest
import requests

from yt_ccc.models import Channel, Video
from yt_ccc.stop import StopRequested, stop_requested
from yt_ccc.youtube_api import (
    MAX_ATTEMPTS,
    MAX_RETRY_DELAY_SECONDS,
    RETRY_BACKOFF_SECONDS,
    YouTubeAPIError,
    _get,
    get_channel,
    get_video_durations,
    get_videos_in_channel,
)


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
            "yt_ccc.youtube_api._session.get",
            side_effect=requests.ConnectionError("connection lost"),
        ),
        patch("yt_ccc.youtube_api.stop_requested.wait", return_value=False),
        pytest.raises(YouTubeAPIError, match="YouTube API request failed"),
    ):
        get_channel("api123", "channel123")


def test_get_channel_redacts_api_key_from_error():
    class FailingResponse:
        status_code = 400

        def raise_for_status(self):
            raise requests.HTTPError(
                "400 Client Error for url: https://example.com?key=api123"
            )

    with (
        patch("yt_ccc.youtube_api._session.get", return_value=FailingResponse()),
        pytest.raises(YouTubeAPIError) as exc_info,
    ):
        get_channel("api123", "channel123")

    assert "api123" not in str(exc_info.value)


def test_get_channel_sends_api_key_in_header():
    class OkResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"items": []}

    with (
        patch("yt_ccc.youtube_api._session.get", return_value=OkResponse()) as mock_get,
        pytest.raises(YouTubeAPIError),
    ):
        get_channel("api123", "channel123")

    kwargs = mock_get.call_args.kwargs
    assert kwargs["headers"] == {"x-goog-api-key": "api123"}
    assert "key" not in kwargs["params"]


def test_get_channel_retries_connection_error():
    class OkResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "items": [
                    {
                        "snippet": {"title": "Example channel"},
                        "contentDetails": {
                            "relatedPlaylists": {"uploads": "UPLOADS_PLAYLIST_ID"}
                        },
                    }
                ]
            }

    with (
        patch(
            "yt_ccc.youtube_api._session.get",
            side_effect=[requests.ConnectionError("connection lost"), OkResponse()],
        ) as mock_get,
        patch(
            "yt_ccc.youtube_api.stop_requested.wait", return_value=False
        ) as mock_wait,
    ):
        channel = get_channel("api123", "channel123")

    assert channel.title == "Example channel"
    assert mock_get.call_count == 2
    mock_wait.assert_called_once()


def test_get_channel_retries_server_error():
    class ErrorResponse:
        status_code = 503

        def __init__(self):
            self.headers = {}

        def raise_for_status(self):
            raise requests.HTTPError("503 Server Error")

    class OkResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "items": [
                    {
                        "snippet": {"title": "Example channel"},
                        "contentDetails": {
                            "relatedPlaylists": {"uploads": "UPLOADS_PLAYLIST_ID"}
                        },
                    }
                ]
            }

    with (
        patch(
            "yt_ccc.youtube_api._session.get",
            side_effect=[ErrorResponse(), OkResponse()],
        ) as mock_get,
        patch("yt_ccc.youtube_api.stop_requested.wait", return_value=False),
    ):
        channel = get_channel("api123", "channel123")

    assert channel.title == "Example channel"
    assert mock_get.call_count == 2


def test_get_channel_uses_retry_after_header():
    class ErrorResponse:
        status_code = 503

        def __init__(self):
            self.headers = {"Retry-After": "7"}

        def raise_for_status(self):
            raise requests.HTTPError("503 Server Error")

    class OkResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "items": [
                    {
                        "snippet": {"title": "Example channel"},
                        "contentDetails": {
                            "relatedPlaylists": {"uploads": "UPLOADS_PLAYLIST_ID"}
                        },
                    }
                ]
            }

    with (
        patch(
            "yt_ccc.youtube_api._session.get",
            side_effect=[ErrorResponse(), OkResponse()],
        ),
        patch(
            "yt_ccc.youtube_api.stop_requested.wait", return_value=False
        ) as mock_wait,
    ):
        get_channel("api123", "channel123")

    mock_wait.assert_called_once_with(7.0)


def test_get_channel_caps_retry_after_header():
    class ErrorResponse:
        status_code = 503

        def __init__(self):
            self.headers = {"Retry-After": "3600"}

        def raise_for_status(self):
            raise requests.HTTPError("503 Server Error")

    class OkResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "items": [
                    {
                        "snippet": {"title": "Example channel"},
                        "contentDetails": {
                            "relatedPlaylists": {"uploads": "UPLOADS_PLAYLIST_ID"}
                        },
                    }
                ]
            }

    with (
        patch(
            "yt_ccc.youtube_api._session.get",
            side_effect=[ErrorResponse(), OkResponse()],
        ),
        patch(
            "yt_ccc.youtube_api.stop_requested.wait", return_value=False
        ) as mock_wait,
    ):
        get_channel("api123", "channel123")

    mock_wait.assert_called_once_with(MAX_RETRY_DELAY_SECONDS)


def test_get_channel_falls_back_when_retry_after_is_not_a_number():
    class ErrorResponse:
        status_code = 429

        def __init__(self):
            self.headers = {"Retry-After": "soon"}

        def raise_for_status(self):
            raise requests.HTTPError("429 Too Many Requests")

    class OkResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "items": [
                    {
                        "snippet": {"title": "Example channel"},
                        "contentDetails": {
                            "relatedPlaylists": {"uploads": "UPLOADS_PLAYLIST_ID"}
                        },
                    }
                ]
            }

    with (
        patch(
            "yt_ccc.youtube_api._session.get",
            side_effect=[ErrorResponse(), OkResponse()],
        ),
        patch(
            "yt_ccc.youtube_api.stop_requested.wait", return_value=False
        ) as mock_wait,
    ):
        get_channel("api123", "channel123")

    mock_wait.assert_called_once_with(RETRY_BACKOFF_SECONDS)


def test_get_stops_retry_wait_when_stop_requested():
    class ErrorResponse:
        status_code = 503

        def __init__(self):
            self.headers = {}

    with (
        patch("yt_ccc.youtube_api._session.get", return_value=ErrorResponse()),
        patch("yt_ccc.youtube_api._retry_delay", return_value=60.0),
        patch("yt_ccc.youtube_api.stop_requested.wait", return_value=True) as mock_wait,
        pytest.raises(StopRequested),
    ):
        _get("https://example.com", {}, "api123")

    mock_wait.assert_called_once_with(60.0)
    stop_requested.clear()


def test_get_raises_when_stop_already_requested():
    stop_requested.set()
    try:
        with (
            patch("yt_ccc.youtube_api._session.get") as mock_get,
            pytest.raises(StopRequested),
        ):
            _get("https://example.com", {}, "api123")

        mock_get.assert_not_called()
    finally:
        stop_requested.clear()


def test_get_channel_raises_after_all_retryable_status_attempts():
    class ErrorResponse:
        status_code = 503

        def __init__(self):
            self.headers = {}

        def raise_for_status(self):
            raise requests.HTTPError("503 Server Error")

    with (
        patch(
            "yt_ccc.youtube_api._session.get",
            return_value=ErrorResponse(),
        ) as mock_get,
        patch(
            "yt_ccc.youtube_api.stop_requested.wait", return_value=False
        ) as mock_wait,
        pytest.raises(YouTubeAPIError, match="YouTube API request failed"),
    ):
        get_channel("api123", "channel123")

    assert mock_get.call_count == MAX_ATTEMPTS
    assert mock_wait.call_count == MAX_ATTEMPTS - 1


def test_get_channel_uses_retry_after_http_date():
    retry_at = datetime(2015, 10, 21, 7, 28, 0, tzinfo=UTC)
    retry_after = format_datetime(retry_at, usegmt=True)

    class ErrorResponse:
        status_code = 503

        def __init__(self):
            self.headers = {"Retry-After": retry_after}

        def raise_for_status(self):
            raise requests.HTTPError("503 Server Error")

    class OkResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "items": [
                    {
                        "snippet": {"title": "Example channel"},
                        "contentDetails": {
                            "relatedPlaylists": {"uploads": "UPLOADS_PLAYLIST_ID"}
                        },
                    }
                ]
            }

    with (
        patch(
            "yt_ccc.youtube_api._session.get",
            side_effect=[ErrorResponse(), OkResponse()],
        ),
        patch(
            "yt_ccc.youtube_api.time.time",
            return_value=retry_at.timestamp() - 7,
        ),
        patch(
            "yt_ccc.youtube_api.stop_requested.wait", return_value=False
        ) as mock_wait,
    ):
        get_channel("api123", "channel123")

    mock_wait.assert_called_once_with(7.0)


def test_get_channel_falls_back_when_retry_after_date_is_in_the_past():
    class ErrorResponse:
        status_code = 429

        def __init__(self):
            self.headers = {"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"}

        def raise_for_status(self):
            raise requests.HTTPError("429 Too Many Requests")

    class OkResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "items": [
                    {
                        "snippet": {"title": "Example channel"},
                        "contentDetails": {
                            "relatedPlaylists": {"uploads": "UPLOADS_PLAYLIST_ID"}
                        },
                    }
                ]
            }

    with (
        patch(
            "yt_ccc.youtube_api._session.get",
            side_effect=[ErrorResponse(), OkResponse()],
        ),
        patch("yt_ccc.youtube_api.time.time", return_value=9999999999),
        patch(
            "yt_ccc.youtube_api.stop_requested.wait", return_value=False
        ) as mock_wait,
    ):
        get_channel("api123", "channel123")

    mock_wait.assert_called_once_with(0.0)


def test_get_channel_raises_when_channel_is_missing():
    with (
        patch("yt_ccc.youtube_api._get", return_value={"items": []}),
        pytest.raises(YouTubeAPIError),
    ):
        get_channel("api123", "channel123")


def test_get_rejects_non_object_json():
    class ListResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return []

    with (
        patch("yt_ccc.youtube_api._session.get", return_value=ListResponse()),
        pytest.raises(YouTubeAPIError, match="unexpected data"),
    ):
        _get("https://example.com", {}, "api123")


@pytest.mark.parametrize(
    "response",
    [
        {"items": None},
        {
            "items": [
                {
                    "snippet": {"title": None},
                    "contentDetails": {"relatedPlaylists": {"uploads": None}},
                }
            ]
        },
    ],
)
def test_get_channel_raises_on_wrong_type_data(response):
    with (
        patch("yt_ccc.youtube_api._get", return_value=response),
        pytest.raises(YouTubeAPIError, match="Could not resolve channel metadata"),
    ):
        get_channel("api123", "channel123")


def test_get_video_durations_parses_iso_durations():
    response = {
        "items": [
            {
                "id": "vid1",
                "contentDetails": {"duration": "PT1M2S"},
            },
            {
                "id": "vid2",
                "contentDetails": {"duration": "PT1H1M1S"},
            },
            {
                "id": "vid3",
                "contentDetails": {"duration": "PT45S"},
            },
            {
                "id": "vid4",
                "contentDetails": {"duration": "P0D"},
            },
            {
                "id": "vid5",
                "contentDetails": {"duration": "PT"},
            },
            {
                "id": "vid6",
                "contentDetails": {"duration": "PT0S"},
            },
        ]
    }

    with patch("yt_ccc.youtube_api._get", return_value=response):
        durations = get_video_durations(
            "api123", ["vid1", "vid2", "vid3", "vid4", "vid5", "vid6"]
        )

    assert durations == {
        "vid1": 62,
        "vid2": 3661,
        "vid3": 45,
        "vid4": None,
        "vid5": None,
        "vid6": None,
    }


def test_get_video_durations_batches_by_50_ids():
    video_ids = [f"vid{index}" for index in range(120)]

    with patch("yt_ccc.youtube_api._get", return_value={"items": []}) as mock_get:
        durations = get_video_durations("api123", video_ids)

    assert durations == {}
    assert mock_get.call_count == 3
    batches = [call.args[1]["id"].split(",") for call in mock_get.call_args_list]
    assert [len(batch) for batch in batches] == [50, 50, 20]
    for call in mock_get.call_args_list:
        assert call.args[1]["part"] == "contentDetails"


@pytest.mark.parametrize(("count", "expected_calls"), [(0, 0), (50, 1)])
def test_get_video_durations_batches_edge_sizes(count, expected_calls):
    video_ids = [f"vid{index}" for index in range(count)]

    with patch("yt_ccc.youtube_api._get", return_value={"items": []}) as mock_get:
        assert get_video_durations("api123", video_ids) == {}

    assert mock_get.call_count == expected_calls


@pytest.mark.parametrize(
    "response",
    [
        {"items": [{"id": "vid1", "contentDetails": {}}]},
        {"items": [{"id": "vid1", "contentDetails": {"duration": None}}]},
    ],
)
def test_get_video_durations_raises_on_malformed_item(response):
    with (
        patch("yt_ccc.youtube_api._get", return_value=response),
        pytest.raises(YouTubeAPIError, match="Could not parse video duration"),
    ):
        get_video_durations("api123", ["vid1"])


def test_get_video_durations_raises_on_very_long_digits():
    response = {
        "items": [
            {
                "id": "vid1",
                "contentDetails": {"duration": "PT" + "9" * 5000 + "S"},
            }
        ]
    }

    with (
        patch("yt_ccc.youtube_api._get", return_value=response),
        pytest.raises(YouTubeAPIError, match="Could not parse video duration"),
    ):
        get_video_durations("api123", ["vid1"])


def test_get_videos_in_channel_raises_on_malformed_item():
    with (
        patch(
            "yt_ccc.youtube_api._get",
            return_value={"items": [{"snippet": {}}]},
        ),
        pytest.raises(YouTubeAPIError, match="Could not parse playlist item"),
    ):
        get_videos_in_channel("api123", "UPLOADS_PLAYLIST_ID")


@pytest.mark.parametrize(
    "snippet",
    [
        {"resourceId": {"videoId": None}, "title": "t", "description": "d"},
        {"resourceId": {"videoId": "v"}, "title": None, "description": "d"},
        {"resourceId": {"videoId": "v"}, "title": "t", "description": None},
    ],
)
def test_get_videos_in_channel_raises_on_wrong_type_fields(snippet):
    with (
        patch(
            "yt_ccc.youtube_api._get",
            return_value={"items": [{"snippet": snippet}]},
        ),
        pytest.raises(YouTubeAPIError, match="Could not parse playlist item"),
    ):
        get_videos_in_channel("api123", "UPLOADS_PLAYLIST_ID")


def test_get_videos_in_channel_raises_on_repeated_page_token():
    response = {"items": [], "nextPageToken": "TOKEN"}

    with (
        patch("yt_ccc.youtube_api._get", return_value=response) as mock_get,
        pytest.raises(YouTubeAPIError, match="repeated page token"),
    ):
        get_videos_in_channel("api123", "UPLOADS_PLAYLIST_ID")

    assert mock_get.call_count == 2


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
