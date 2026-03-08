"""
Spotify Web API client.

Covers track search, playlist lookup/creation, and adding tracks.
All functions take a valid access token as their first argument.
"""

import logging

import requests

from spotify.exceptions import SpotifyAPIError

logger = logging.getLogger(__name__)

BASE_URL = "https://api.spotify.com/v1"


def _headers(token):
    return {"Authorization": f"Bearer {token}"}


def search_track(token, query):
    """
    Search Spotify for a track.

    Args:
        token: Valid Spotify access token.
        query: Search string (e.g. "Bohemian Rhapsody Queen").

    Returns:
        The top result's track ID (str), or None if no results were found.

    Raises:
        SpotifyAPIError: If the API request fails.
    """
    try:
        resp = requests.get(
            f"{BASE_URL}/search",
            headers=_headers(token),
            params={"q": query, "type": "track", "limit": 1},
        )
        resp.raise_for_status()
    except requests.HTTPError as e:
        raise SpotifyAPIError(
            f"Search failed for '{query}': HTTP {e.response.status_code} — {e.response.text}"
        ) from e

    items = resp.json()["tracks"]["items"]
    if not items:
        return None
    return items[0]["id"]


def get_user_playlists(token):
    """
    Fetches all playlists for the current user, handling pagination.

    Args:
        token: Valid Spotify access token.

    Returns:
        List of dicts with 'id' and 'name' keys.

    Raises:
        SpotifyAPIError: If any API request fails.
    """
    playlists = []
    url = f"{BASE_URL}/me/playlists"

    while url:
        try:
            resp = requests.get(url, headers=_headers(token), params={"limit": 50})
            resp.raise_for_status()
        except requests.HTTPError as e:
            raise SpotifyAPIError(
                f"Failed to fetch playlists: HTTP {e.response.status_code} — {e.response.text}"
            ) from e

        data = resp.json()
        for p in data["items"]:
            playlists.append({"id": p["id"], "name": p["name"]})
        url = data.get("next")

    return playlists


def create_playlist(token, name, public=False):
    """
    Creates a new Spotify playlist for the authenticated user.

    Uses POST /v1/me/playlists to avoid permission issues with the
    user-scoped endpoint.

    Args:
        token: Valid Spotify access token.
        name: Playlist name.
        public: If True, the playlist is public. Default is private.

    Returns:
        The new playlist's ID string.

    Raises:
        SpotifyAPIError: If the API request fails.
    """
    try:
        resp = requests.post(
            f"{BASE_URL}/me/playlists",
            headers={**_headers(token), "Content-Type": "application/json"},
            json={"name": name, "public": public, "description": "Auto-generated playlist"},
        )
        resp.raise_for_status()
    except requests.HTTPError as e:
        raise SpotifyAPIError(
            f"Failed to create playlist '{name}': HTTP {e.response.status_code} — {e.response.text}"
        ) from e

    playlist_id = resp.json()["id"]
    logger.info("Created playlist '%s' (%s)", name, playlist_id)
    return playlist_id


def resolve_playlist(token, name, public=False):
    """
    Finds or creates a playlist by name.

    Checks the user's existing playlists for a case-insensitive exact match.
    If found, returns its ID. If not found, creates a new playlist with that name.

    Args:
        token: Valid Spotify access token.
        name: Playlist name to look up or create.
        public: Used only when creating a new playlist. Default is private.

    Returns:
        The playlist ID string.

    Raises:
        SpotifyAPIError: If any API request fails.
    """
    playlists = get_user_playlists(token)

    for p in playlists:
        if p["name"].lower() == name.lower():
            logger.info("Found existing playlist '%s' (%s)", p["name"], p["id"])
            return p["id"]

    logger.info("No playlist named '%s' found. Creating it.", name)
    return create_playlist(token, name, public=public)


def add_tracks_to_playlist(token, playlist_id, track_ids):
    """
    Adds tracks to a playlist, batching into chunks of 100 (Spotify's API limit).

    Args:
        token: Valid Spotify access token.
        playlist_id: Target playlist ID.
        track_ids: List of Spotify track IDs (bare IDs, not URIs).

    Raises:
        SpotifyAPIError: If any API request fails.
    """
    uris = [f"spotify:track:{tid}" for tid in track_ids]

    for i in range(0, len(uris), 100):
        batch = uris[i : i + 100]
        try:
            resp = requests.post(
                f"{BASE_URL}/playlists/{playlist_id}/items",
                headers={**_headers(token), "Content-Type": "application/json"},
                json={"uris": batch},
            )
            resp.raise_for_status()
        except requests.HTTPError as e:
            raise SpotifyAPIError(
                f"Failed to add tracks to playlist {playlist_id}: "
                f"HTTP {e.response.status_code} — {e.response.text}"
            ) from e

        logger.debug("Added batch of %d tracks to playlist %s", len(batch), playlist_id)
