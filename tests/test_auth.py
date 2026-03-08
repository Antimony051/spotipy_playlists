"""Tests for spotify/auth.py."""

import json
import time

import pytest
import requests

from spotify.auth import get_access_token, _load_cached_token, _is_expired, TOKEN_CACHE_FILE
from spotify.exceptions import SpotifyAuthError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_token_data(expires_in=3600, include_refresh=True):
    data = {
        "access_token": "test_access_token",
        "token_type": "Bearer",
        "expires_in": expires_in,
        "expires_at": time.time() + expires_in,
    }
    if include_refresh:
        data["refresh_token"] = "test_refresh_token"
    return data


# ---------------------------------------------------------------------------
# _is_expired
# ---------------------------------------------------------------------------

def test_is_expired_returns_false_for_fresh_token():
    token = make_token_data(expires_in=3600)
    from spotify.auth import _is_expired
    assert not _is_expired(token)


def test_is_expired_returns_true_for_expired_token():
    from spotify.auth import _is_expired
    token = {"expires_at": time.time() - 10}
    assert _is_expired(token)


def test_is_expired_returns_true_within_60_second_buffer():
    from spotify.auth import _is_expired
    token = {"expires_at": time.time() + 30}
    assert _is_expired(token)


# ---------------------------------------------------------------------------
# get_access_token — cached token path
# ---------------------------------------------------------------------------

def test_get_access_token_returns_cached_token_when_valid(tmp_path, mocker):
    cache_file = tmp_path / TOKEN_CACHE_FILE
    token_data = make_token_data(expires_in=3600)

    mocker.patch("spotify.auth.TOKEN_CACHE_FILE", str(cache_file))
    mocker.patch("spotify.auth._load_cached_token", return_value=token_data)
    mocker.patch("spotify.auth._is_expired", return_value=False)

    token = get_access_token("id", "secret", "http://127.0.0.1:8888/callback")
    assert token == "test_access_token"


# ---------------------------------------------------------------------------
# get_access_token — refresh path
# ---------------------------------------------------------------------------

def test_get_access_token_refreshes_when_token_expired(mocker):
    expired_token = make_token_data(expires_in=-1)

    mocker.patch("spotify.auth._load_cached_token", return_value=expired_token)
    mocker.patch("spotify.auth._is_expired", return_value=True)
    mock_refresh = mocker.patch("spotify.auth._refresh_access_token", return_value="refreshed_token")

    token = get_access_token("id", "secret", "http://127.0.0.1:8888/callback")
    assert token == "refreshed_token"
    mock_refresh.assert_called_once_with("id", "secret", "test_refresh_token")


def test_get_access_token_falls_back_to_auth_flow_when_refresh_fails(mocker):
    expired_token = make_token_data(expires_in=-1)

    mocker.patch("spotify.auth._load_cached_token", return_value=expired_token)
    mocker.patch("spotify.auth._is_expired", return_value=True)
    mocker.patch("spotify.auth._refresh_access_token", side_effect=SpotifyAuthError("refresh failed"))
    mock_flow = mocker.patch("spotify.auth._run_auth_flow", return_value="new_token")

    token = get_access_token("id", "secret", "http://127.0.0.1:8888/callback")
    assert token == "new_token"
    mock_flow.assert_called_once()


def test_get_access_token_runs_auth_flow_when_no_cache(mocker):
    mocker.patch("spotify.auth._load_cached_token", return_value=None)
    mock_flow = mocker.patch("spotify.auth._run_auth_flow", return_value="fresh_token")

    token = get_access_token("id", "secret", "http://127.0.0.1:8888/callback")
    assert token == "fresh_token"
    mock_flow.assert_called_once_with("id", "secret", "http://127.0.0.1:8888/callback")


# ---------------------------------------------------------------------------
# _refresh_access_token
# ---------------------------------------------------------------------------

def test_refresh_raises_on_http_error(mocker):
    from spotify.auth import _refresh_access_token

    mock_resp = mocker.MagicMock()
    mock_resp.status_code = 400
    mock_resp.text = "Bad Request"
    http_error = requests.HTTPError(response=mock_resp)
    mock_resp.raise_for_status.side_effect = http_error

    mocker.patch("requests.post", return_value=mock_resp)

    with pytest.raises(SpotifyAuthError, match="Token refresh failed"):
        _refresh_access_token("id", "secret", "old_refresh_token")


def test_refresh_preserves_old_refresh_token_if_not_in_response(mocker, tmp_path):
    from spotify.auth import _refresh_access_token

    mock_resp = mocker.MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "access_token": "new_access",
        "token_type": "Bearer",
        "expires_in": 3600,
        # no refresh_token in response
    }
    mocker.patch("requests.post", return_value=mock_resp)
    mock_save = mocker.patch("spotify.auth._save_token")

    _refresh_access_token("id", "secret", "old_refresh")

    saved = mock_save.call_args[0][0]
    assert saved["refresh_token"] == "old_refresh"
