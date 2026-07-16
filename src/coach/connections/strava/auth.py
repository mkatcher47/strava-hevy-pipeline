"""Strava OAuth token management.

Loads the cached access token, refreshing it via the Strava API when expired.
The initial OAuth authorization must be performed manually; this module only
maintains an existing token.
"""

import json
import logging
from datetime import datetime, timezone

import requests

from coach.config import STRAVA_CLIENT_ID, STRAVA_CLIENT_SECRET, STRAVA_TOKEN_FILE

logger = logging.getLogger(__name__)

REFRESH_URL = "https://www.strava.com/api/v3/oauth/token"


def load_token():
    """Load the existing token and refresh it if it is expired."""
    if not STRAVA_TOKEN_FILE.exists():
        raise FileNotFoundError("No token file found. Run initial OAuth manually.")

    with open(STRAVA_TOKEN_FILE) as f:
        token = json.load(f)

    expires_at = datetime.fromtimestamp(token["expires_at"], tz=timezone.utc)
    if datetime.now(tz=timezone.utc) >= expires_at:
        logger.info("Token expired, refreshing...")
        token = refresh_token(token["refresh_token"])
        save_token(token)
    return token


def save_token(token):
    """Save the token to the file established in the config."""
    with open(STRAVA_TOKEN_FILE, "w") as f:
        json.dump(token, f, indent=2)


def refresh_token(refresh_token):
    """Call the API to obtain and return a fresh token."""
    response = requests.post(
        REFRESH_URL,
        data={
            "client_id": STRAVA_CLIENT_ID,
            "client_secret": STRAVA_CLIENT_SECRET,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        },
    )
    response.raise_for_status()
    return response.json()


def get_access_token():
    """Return valid token."""
    return load_token()["access_token"]


if __name__ == "__main__":
    token = load_token()
    logger.info("Access Token: %s", token["access_token"])
    logger.info("Expires At: %s", token["expires_at"])
