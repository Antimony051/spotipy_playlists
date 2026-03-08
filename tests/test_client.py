"""Tests for spotify/client.py."""

import pytest
import requests

from spotify.client import (
    add_tracks_to_playlist,
    create_playlist,
    get_user_playlists,
    resolve_playlist,
    search_track,
)
from spotify.exceptions import SpotifyAPIError


TOKEN = "test_token"


def make_http_error(status_code, text="error"):
    mock_resp = requests.Response()
    mock_resp.status_code = status_code
    mock_resp._content = text.encode()
    return requests.HTTPError(response=mock_resp)


# ---------------------------------------------------------------------------
# search_track
# ---------------------------------------------------------------------------

def test_search_track_returns_top_result_id(mocker):
    mock_resp = mocker.MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "tracks": {"items": [{"id": "track123"}]}
    }
    mocker.patch("requests.get", return_value=mock_resp)

    result = search_track(TOKEN, "Bohemian Rhapsody")
    assert result == "track123"


def test_search_track_returns_none_when_no_results(mocker):
    mock_resp = mocker.MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"tracks": {"items": []}}
    mocker.patch("requests.get", return_value=mock_resp)

    result = search_track(TOKEN, "xyzzy nonexistent song")
    assert result is None


def test_search_track_raises_on_api_error(mocker):
    mock_resp = mocker.MagicMock()
    mock_resp.raise_for_status.side_effect = make_http_error(401, "Unauthorized")
    mocker.patch("requests.get", return_value=mock_resp)

    with pytest.raises(SpotifyAPIError, match="Search failed for 'some song'"):
        search_track(TOKEN, "some song")


# ---------------------------------------------------------------------------
# get_user_playlists
# ---------------------------------------------------------------------------

def test_get_user_playlists_returns_list(mocker):
    mock_resp = mocker.MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "items": [{"id": "pl1", "name": "Chill"}, {"id": "pl2", "name": "Workout"}],
        "next": None,
    }
    mocker.patch("requests.get", return_value=mock_resp)

    result = get_user_playlists(TOKEN)
    assert result == [{"id": "pl1", "name": "Chill"}, {"id": "pl2", "name": "Workout"}]


def test_get_user_playlists_handles_pagination(mocker):
    page1 = mocker.MagicMock()
    page1.raise_for_status.return_value = None
    page1.json.return_value = {
        "items": [{"id": "pl1", "name": "Page1"}],
        "next": "https://api.spotify.com/v1/me/playlists?offset=50",
    }

    page2 = mocker.MagicMock()
    page2.raise_for_status.return_value = None
    page2.json.return_value = {
        "items": [{"id": "pl2", "name": "Page2"}],
        "next": None,
    }

    mocker.patch("requests.get", side_effect=[page1, page2])

    result = get_user_playlists(TOKEN)
    assert len(result) == 2
    assert result[0]["id"] == "pl1"
    assert result[1]["id"] == "pl2"


def test_get_user_playlists_raises_on_api_error(mocker):
    mock_resp = mocker.MagicMock()
    mock_resp.raise_for_status.side_effect = make_http_error(500, "Server Error")
    mocker.patch("requests.get", return_value=mock_resp)

    with pytest.raises(SpotifyAPIError, match="Failed to fetch playlists"):
        get_user_playlists(TOKEN)


def test_get_user_playlists_returns_empty_list_when_no_playlists(mocker):
    mock_resp = mocker.MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"items": [], "next": None}
    mocker.patch("requests.get", return_value=mock_resp)

    assert get_user_playlists(TOKEN) == []


# ---------------------------------------------------------------------------
# create_playlist
# ---------------------------------------------------------------------------

def test_create_playlist_returns_new_id(mocker):
    mock_resp = mocker.MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"id": "new_playlist_id"}
    mocker.patch("requests.post", return_value=mock_resp)

    result = create_playlist(TOKEN, "My Playlist")
    assert result == "new_playlist_id"


def test_create_playlist_raises_on_api_error(mocker):
    mock_resp = mocker.MagicMock()
    mock_resp.raise_for_status.side_effect = make_http_error(403, "Forbidden")
    mocker.patch("requests.post", return_value=mock_resp)

    with pytest.raises(SpotifyAPIError, match="Failed to create playlist 'My Playlist'"):
        create_playlist(TOKEN, "My Playlist")


# ---------------------------------------------------------------------------
# resolve_playlist
# ---------------------------------------------------------------------------

def test_resolve_playlist_returns_existing_id_on_exact_match(mocker):
    mocker.patch(
        "spotify.client.get_user_playlists",
        return_value=[{"id": "existing_id", "name": "Road Trip"}],
    )

    result = resolve_playlist(TOKEN, "road trip")
    assert result == "existing_id"


def test_resolve_playlist_match_is_case_insensitive(mocker):
    mocker.patch(
        "spotify.client.get_user_playlists",
        return_value=[{"id": "existing_id", "name": "ROAD TRIP"}],
    )

    result = resolve_playlist(TOKEN, "road trip")
    assert result == "existing_id"


def test_resolve_playlist_creates_new_when_no_match(mocker):
    mocker.patch("spotify.client.get_user_playlists", return_value=[])
    mock_create = mocker.patch("spotify.client.create_playlist", return_value="new_id")

    result = resolve_playlist(TOKEN, "Brand New", public=True)
    assert result == "new_id"
    mock_create.assert_called_once_with(TOKEN, "Brand New", public=True)


# ---------------------------------------------------------------------------
# add_tracks_to_playlist
# ---------------------------------------------------------------------------

def test_add_tracks_to_playlist_sends_correct_uris(mocker):
    mock_resp = mocker.MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_post = mocker.patch("requests.post", return_value=mock_resp)

    add_tracks_to_playlist(TOKEN, "playlist1", ["abc", "def"])

    call_json = mock_post.call_args[1]["json"]
    assert call_json["uris"] == ["spotify:track:abc", "spotify:track:def"]


def test_add_tracks_to_playlist_batches_over_100_tracks(mocker):
    mock_resp = mocker.MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_post = mocker.patch("requests.post", return_value=mock_resp)

    track_ids = [f"track{i}" for i in range(150)]
    add_tracks_to_playlist(TOKEN, "playlist1", track_ids)

    assert mock_post.call_count == 2
    first_batch = mock_post.call_args_list[0][1]["json"]["uris"]
    second_batch = mock_post.call_args_list[1][1]["json"]["uris"]
    assert len(first_batch) == 100
    assert len(second_batch) == 50


def test_add_tracks_to_playlist_raises_on_api_error(mocker):
    mock_resp = mocker.MagicMock()
    mock_resp.raise_for_status.side_effect = make_http_error(429, "Rate Limited")
    mocker.patch("requests.post", return_value=mock_resp)

    with pytest.raises(SpotifyAPIError, match="Failed to add tracks to playlist"):
        add_tracks_to_playlist(TOKEN, "playlist1", ["track1"])


def test_add_tracks_to_playlist_does_nothing_for_empty_list(mocker):
    mock_post = mocker.patch("requests.post")
    add_tracks_to_playlist(TOKEN, "playlist1", [])
    mock_post.assert_not_called()
