# Spotify Playlist Builder

A Python CLI tool that reads a list of song names from a text file, searches Spotify for each one, and adds the results to a playlist. If the playlist name you enter doesn't exist, it creates one.

## Requirements

- Python 3.13+
- [uv](https://docs.astral.sh/uv/) for dependency management
- A Spotify account and a registered developer app

## Setup

### 1. Create a Spotify Developer App

1. Go to [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard)
2. Create a new app and select **Web API**
3. In the app settings, add `http://127.0.0.1:8888/callback` as a Redirect URI
4. Copy your **Client ID** and **Client Secret**

### 2. Configure credentials

```bash
cp .env.example .env
```

Fill in `CLIENT_ID`, `CLIENT_SECRET`, and `REDIRECT_URI` in `.env`.

### 3. Install dependencies

```bash
uv sync
```

## Usage

```bash
python main.py songs.txt
```

**Options:**

| Flag | Description |
|---|---|
| `--public` | Make newly created playlists public (default: private) |

**Input format** — one song name per line:

```
Bohemian Rhapsody
Smells Like Teen Spirit
Rolling in the Deep
```

## What happens when you run it

1. On first run, your browser opens to Spotify's authorization page
2. After you authorize, Spotify redirects to `http://127.0.0.1:8888/callback?code=...`
   — the page will show a connection error, which is expected
3. Paste the full redirect URL into the terminal
4. Enter a playlist name — an existing playlist is used if the name matches (case-insensitive), otherwise a new one is created
5. All songs are searched and the top result for each is added to the playlist
6. The final playlist URL is printed

Songs with no search results are skipped with a warning. The token is saved to `.spotify_token.json` after first login and refreshed automatically on subsequent runs — you won't be asked to log in again unless the refresh token expires.

## Running tests

```bash
uv run pytest
```

## To-Do
If the playlist already exists, list the tracks in it. Before adding check if the track already exists in playlist.
