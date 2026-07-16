"""Sets project-wide constants from env."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Directories
HOME = Path.home()
PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", HOME / "data"))
STRAVA_DATA_DIR = DATA_DIR / "raw" / "strava"

# Files
STRAVA_TOKEN_FILE = PROJECT_ROOT / "strava_token.json"

# Secrets
STRAVA_CLIENT_ID = os.getenv("STRAVA_CLIENT_ID")
STRAVA_CLIENT_SECRET = os.getenv("STRAVA_CLIENT_SECRET")

# Run Type
LEVEL_OPTIONS = frozenset(["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
if LOG_LEVEL not in LEVEL_OPTIONS:
    LOG_LEVEL = "INFO"
