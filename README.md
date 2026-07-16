# strava-hevy-pipeline

A personal data pipeline that pulls training data from the Strava API (with Hevy
planned), stores the raw API payloads, and derives structured tables for analysis.

## Design

The pipeline follows a raw/derived split:

- **Raw** — the complete, unmodified JSON payload from the API is stored as-is,
  one row per activity. This is the expensive-to-acquire layer (API calls are
  rate-limited), so it is treated as append-only and never discarded.
- **Derived** — structured, typed tables (`activities_focused`, `laps`,
  `splits_standard`, `splits_metric`) are generated *from* the raw payloads.
  These are cheap and disposable: if the schema changes, they can be rebuilt
  from the raw layer without re-hitting the API.

Storage is currently SQLite. All code lives in an importable package (`coach`),
with thin entry points in `scripts/` — so the same logic can later be driven by
an AWS Lambda handler without duplication.

## Structure

```
src/coach/
├── config.py              # Env loading, paths, secrets — single source of truth
├── connections/
│   ├── strava/            # Strava OAuth + activity sync
│   └── hevy/              # (planned)
└── database/
    ├── schema.py          # Table definitions, inserts, raw → derived migration
    ├── db_queries.py      # Read helpers
    └── connection.py

scripts/
├── sync_connections.py    # Entry point: run a sync
└── migrate_database.py    # One-off: rebuild derived tables from raw
```

## Setup

Requires Python 3.14+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

The editable install (`-e`) registers `coach` as an importable package, so
imports resolve regardless of how scripts are invoked.

## Configuration

Create a `.env` in the project root:

```
STRAVA_CLIENT_ID=your_client_id
STRAVA_CLIENT_SECRET=your_client_secret
DATA_DIR=/path/to/data
```

`DATA_DIR` is environment-specific (it differs between local, WSL, and cloud),
which is why it lives in `.env` rather than in code. Everything else — API
endpoints, rate limits — is a constant and lives in the source.

OAuth tokens are cached in `strava_token.json` and refreshed automatically.
Neither `.env` nor the token file is tracked in git.

## Usage

```bash
python scripts/sync_connections.py     # Fetch and store new activities
python scripts/migrate_database.py     # Rebuild derived tables from raw
```

The sync skips activities already present in the database and pauses when the
Strava rate limit is reached.

## Development

Linting and formatting via [ruff](https://docs.astral.sh/ruff/):

```bash
ruff check .
ruff format .
```

Configuration lives in `pyproject.toml`.

## Roadmap

- Hevy integration
- Deploy to AWS (Lambda + EventBridge for scheduled syncs)
- CI/CD via GitHub Actions
- Migrate storage from SQLite to a managed database