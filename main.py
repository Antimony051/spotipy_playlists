"""
Spotify Playlist Builder CLI.

Reads a list of song names from a text file, searches Spotify for each one,
and adds the results to a playlist (existing or newly created).

Usage:
    python main.py songs.txt
    python main.py songs.txt --public
"""

import argparse
import logging
import os
import sys
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv

from spotify.auth import get_access_token
from spotify.client import add_tracks_to_playlist, resolve_playlist, search_track
from spotify.exceptions import SpotifyAPIError, SpotifyAuthError

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def read_songs(path):
    """
    Reads song names from a text file, one per line.

    Args:
        path: Path to the input file.

    Returns:
        List of non-empty, stripped song name strings.

    Raises:
        SystemExit: If the file cannot be opened.
    """
    try:
        with open(path) as f:
            return [line.strip() for line in f if line.strip()]
    except OSError as e:
        logger.error("Cannot read songs file: %s", e)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Search Spotify for songs and add them to a playlist."
    )
    parser.add_argument("songs_file", help="Text file with one song name per line")
    parser.add_argument(
        "--public", action="store_true", help="Make new playlists public (default: private)"
    )
    args = parser.parse_args()

    load_dotenv()
    client_id = os.environ.get("CLIENT_ID")
    client_secret = os.environ.get("CLIENT_SECRET")
    redirect_uri = os.environ.get("REDIRECT_URI")

    if not all([client_id, client_secret, redirect_uri]):
        logger.error("Missing credentials. Ensure CLIENT_ID, CLIENT_SECRET, and REDIRECT_URI are set in .env")
        sys.exit(1)

    songs = read_songs(args.songs_file)
    if not songs:
        print("No songs found in file.")
        sys.exit(0)

    logger.info("Loaded %d songs from %s", len(songs), args.songs_file)

    try:
        token = get_access_token(client_id, client_secret, redirect_uri)
    except SpotifyAuthError as e:
        logger.error("Authentication failed: %s", e)
        sys.exit(1)

    playlist_name = input("Enter playlist name: ").strip()
    if not playlist_name:
        logger.error("Playlist name cannot be empty.")
        sys.exit(1)

    try:
        playlist_id = resolve_playlist(token, playlist_name, public=args.public)
    except SpotifyAPIError as e:
        logger.error("Failed to resolve playlist: %s", e)
        sys.exit(1)

    def _search(song):
        try:
            return search_track(token, song), None
        except SpotifyAPIError as e:
            return None, e

    logger.info("Searching for %d songs...", len(songs))
    with ThreadPoolExecutor(max_workers=5) as executor:
        results = list(executor.map(_search, songs))

    track_ids = []
    for song, (track_id, error) in zip(songs, results):
        if error:
            logger.error("Search error for '%s': %s", song, error)
        elif track_id is None:
            logger.warning("No results found for: %s", song)
        else:
            logger.debug("Found track for '%s': %s", song, track_id)
            track_ids.append(track_id)

    if not track_ids:
        print("No tracks found for any of the songs.")
        sys.exit(0)

    logger.info("Found %d/%d tracks. Adding to playlist...", len(track_ids), len(songs))

    try:
        add_tracks_to_playlist(token, playlist_id, track_ids)
    except SpotifyAPIError as e:
        logger.error("Failed to add tracks: %s", e)
        sys.exit(1)

    print(f"\nDone! https://open.spotify.com/playlist/{playlist_id}")


if __name__ == "__main__":
    main()
