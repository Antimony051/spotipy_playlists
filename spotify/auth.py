"""
OAuth Authorization Code flow for Spotify.

Tokens are cached in .spotify_token.json to avoid re-authenticating on every run.
On startup: load cache → refresh if expired → full flow if no cache or refresh fails.

The redirect URI must be registered in the Spotify Developer Dashboard.
Since running a local HTTPS server requires SSL certificates, auth uses a
copy-paste flow: the browser opens Spotify's login page, the user authorizes,
then pastes the redirect URL (which contains the auth code) back into the terminal.
"""

import json
import logging
import os
import time
import webbrowser
from urllib.parse import parse_qs, urlencode, urlparse

import requests

from spotify.exceptions import SpotifyAuthError

logger = logging.getLogger(__name__)

TOKEN_CACHE_FILE = ".spotify_token.json"
AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
SCOPES = "user-read-private playlist-read-private playlist-modify-public playlist-modify-private"


def _load_cached_token():
    if os.path.exists(TOKEN_CACHE_FILE):
        with open(TOKEN_CACHE_FILE) as f:
            return json.load(f)
    return None


def _save_token(token_data):
    token_data["expires_at"] = time.time() + token_data["expires_in"]
    with open(TOKEN_CACHE_FILE, "w") as f:
        json.dump(token_data, f)


def _is_expired(token_data):
    return time.time() >= token_data.get("expires_at", 0) - 60


def _refresh_access_token(client_id, client_secret, refresh_token):
    resp = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": client_id,
            "client_secret": client_secret,
        },
    )
    try:
        resp.raise_for_status()
    except requests.HTTPError as e:
        raise SpotifyAuthError(
            f"Token refresh failed: HTTP {e.response.status_code} — {e.response.text}"
        ) from e

    new_token = resp.json()
    if "refresh_token" not in new_token:
        new_token["refresh_token"] = refresh_token
    _save_token(new_token)
    logger.debug("Token refreshed successfully.")
    return new_token["access_token"]


def _run_auth_flow(client_id, client_secret, redirect_uri):
    """
    Opens the Spotify authorization page in the browser and prompts the user
    to paste back the redirect URL containing the auth code.
    """
    params = {
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": redirect_uri,
        "scope": SCOPES,
    }
    auth_url = f"{AUTH_URL}?{urlencode(params)}"

    print("\nOpening Spotify authorization page in your browser.")
    print("If it doesn't open automatically, visit this URL:")
    print(f"\n  {auth_url}\n")
    webbrowser.open(auth_url)

    print(f"After authorizing, you'll be redirected to: {redirect_uri}?code=...")
    print("The page may show a connection error — that's expected.")
    redirected = input("Paste the full redirect URL here: ").strip()

    parsed = urlparse(redirected)
    query_params = parse_qs(parsed.query)

    if "error" in query_params:
        raise SpotifyAuthError(f"Authorization denied: {query_params['error'][0]}")
    if "code" not in query_params:
        raise SpotifyAuthError(f"No authorization code found in URL: {redirected}")

    code = query_params["code"][0]

    resp = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": client_id,
            "client_secret": client_secret,
        },
    )
    try:
        resp.raise_for_status()
    except requests.HTTPError as e:
        raise SpotifyAuthError(
            f"Token exchange failed: HTTP {e.response.status_code} — {e.response.text}"
        ) from e

    token_data = resp.json()
    _save_token(token_data)
    logger.info("Authenticated successfully.")
    return token_data["access_token"]


def get_access_token(client_id, client_secret, redirect_uri):
    """
    Returns a valid Spotify access token.

    Uses a cached token if available and not expired. Refreshes automatically
    when the token is expired (if a refresh_token is cached). Falls back to
    the full OAuth flow otherwise.

    Args:
        client_id: Spotify app client ID.
        client_secret: Spotify app client secret.
        redirect_uri: Redirect URI registered in the Spotify Developer Dashboard.

    Returns:
        A valid access token string.

    Raises:
        SpotifyAuthError: If authentication or token exchange fails.
    """
    cached = _load_cached_token()

    if cached:
        if not _is_expired(cached):
            logger.debug("Using cached token.")
            return cached["access_token"]
        if "refresh_token" in cached:
            try:
                return _refresh_access_token(client_id, client_secret, cached["refresh_token"])
            except SpotifyAuthError as e:
                logger.warning("Token refresh failed (%s), re-authenticating.", e)

    return _run_auth_flow(client_id, client_secret, redirect_uri)
