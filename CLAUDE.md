# Spotify Playlist Builder — Agent Instructions

## Project Summary

This project is a Python CLI script that:
1. Reads a plaintext file of song names (one per line)
2. Searches the Spotify Web API for each song
3. Adds the results to a Spotify playlist — creating one with a random name if the given playlist ID doesn't exist or none is provided

The full API research and a developer handoff document have already been completed. Your job is to implement, test, and document the code.

---

## Environment

- **Python virtual environment:** `../.venv` (relative to the project root)
- **Package manager:** `uv` — use this for all dependency management, not pip directly

```bash
# Activate the venv
source ../.venv/bin/activate

# Add a dependency
uv add requests

# Add a dev dependency
uv add --dev pytest pytest-mock

# Run the script
python main.py songs.txt

# Run tests
pytest
```

---

## Spotify API

### Auth
- Creating/modifying playlists requires **OAuth (Authorization Code flow)**
- Scopes needed: `playlist-modify-public playlist-modify-private`
- The OAuth callback runs a temporary local server on `http://127.0.0.1:8888/callback`
- Search-only operations can use **Client Credentials** (simpler, no user login)
- Store `CLIENT_ID` and `CLIENT_SECRET` in a `.env` file — never hardcode credentials

### Endpoints Used
| Action | Method | Endpoint |
|---|---|---|
| Search tracks | GET | `/v1/search?q=<query>&type=track&limit=<n>` |
| Get current user | GET | `/v1/me` |
| Get playlist | GET | `/v1/playlists/{id}` |
| Create playlist | POST | `/v1/users/{user_id}/playlists` |
| Add tracks | POST | `/v1/playlists/{playlist_id}/tracks` |

### ID Formats
- Track IDs are 22-character alphanumeric strings: `4uLU6hMCjMI75M1A2tKUQC`
- When adding to a playlist, convert to URI format: `spotify:track:4uLU6hMCjMI75M1A2tKUQC`
- The API caps `add tracks` at **100 URIs per request** — batch accordingly

---

## Code Standards

### The bar for "done"
Code is not done when it runs — it is done when:
- It handles both the happy path and error cases
- It has tests that prove it works and will catch regressions
- It is documented clearly enough for a future maintainer (human or AI) to understand intent, not just mechanics
- It is as simple as it needs to be, and no simpler

### Correctness first
- Before writing code, understand the problem. Re-read the task if anything is unclear.
- The script should degrade gracefully: if one song search returns no results, log it clearly and skip — don't crash.
- API errors (rate limits, network failures, bad credentials) must be caught and surfaced with enough context to diagnose the issue.

### Error handling
- Never swallow exceptions silently
- Error messages should answer: *what went wrong, where, and with what input?*
- Use specific exception types — avoid bare `except Exception`
- HTTP errors should include the status code and response body in the message

```python
# Bad
try:
    resp = requests.post(url, ...)
except Exception:
    pass

# Good
try:
    resp = requests.post(url, json=payload, headers=headers)
    resp.raise_for_status()
except requests.HTTPError as e:
    raise SpotifyAPIError(
        f"Failed to add tracks to playlist {playlist_id}: "
        f"HTTP {e.response.status_code} — {e.response.text}"
    ) from e
```

### Simplicity and YAGNI
- Write only what the task requires
- Don't add configuration options, plugin systems, or abstractions for features that don't exist yet
- Prefer flat over nested, explicit over implicit
- Functions should do one thing. If you need to describe a function with "and", split it.

### Tests
- Every meaningful function should have tests
- Tests live in a `tests/` directory mirroring the source structure
- Use `pytest` with `pytest-mock` for mocking HTTP calls — never make real API calls in tests
- Test cases must cover:
  - Normal/happy path
  - Empty input (empty song list, no results from search)
  - API error responses (4xx, 5xx)
  - Playlist not found → creation path
  - Batch chunking (>100 tracks)
- Test names should read as specifications: `test_search_returns_empty_list_when_no_results_found`

### Documentation
- Each public function gets a docstring: what it does, its parameters, what it returns, and what it raises
- The README describes: purpose, setup steps, how to run, how to run tests, and expected input format
- If you change existing behaviour, update the relevant docstring and README section — stale docs are worse than no docs

### Security
- Credentials come from environment variables via `.env` — use `python-dotenv` to load them
- `.env` must be in `.gitignore`
- Never log or print tokens, secrets, or full auth headers

### Observability
- Use Python's `logging` module (not `print`) for diagnostic output
- Log at appropriate levels: `DEBUG` for per-song detail, `INFO` for milestone steps, `WARNING` for skipped songs, `ERROR` for failures
- The user-facing output (stdout) should be clean and readable

---

## Project Layout

```
project/
├── CLAUDE.md
├── README.md
├── .env               # credentials — never commit
├── .env.example       # template with placeholder values — do commit
├── .gitignore
├── pyproject.toml     # managed by uv
├── main.py            # CLI entry point
├── spotify/
│   ├── __init__.py
│   ├── auth.py        # OAuth + token management
│   ├── client.py      # API calls (search, playlist CRUD)
│   └── exceptions.py  # Custom exception types
└── tests/
    ├── __init__.py
    ├── test_auth.py
    └── test_client.py
```

---

## Workflow

1. **Read before writing.** Review this file and any existing code before making changes.
2. **One logical change per step.** Don't refactor and add features at the same time.
3. **Run tests after every change.** If tests break, fix them before moving on.
4. **Check your work.** After implementing a function, trace through it manually with an example input before writing tests.
5. **Update docs as you go.** Don't leave documentation updates to the end.