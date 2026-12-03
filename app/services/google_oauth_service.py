
import json
import secrets

import redis

from google_auth_oauthlib.flow import Flow
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token

from app.config import (
    GOOGLE_CLIENT_ID,
    GOOGLE_CLIENT_SECRET,
    GOOGLE_REDIRECT_URI,
    GOOGLE_SCOPES,
    REDIS_URL
)


redis_client = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True
)


GOOGLE_CLIENT_CONFIG = {
    "web": {
        "client_id": GOOGLE_CLIENT_ID,
        "client_secret": GOOGLE_CLIENT_SECRET,
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "redirect_uris": [GOOGLE_REDIRECT_URI]
    }
}


def create_google_flow(code_verifier: str | None = None):

    flow = Flow.from_client_config(
        GOOGLE_CLIENT_CONFIG,
        scopes=GOOGLE_SCOPES,
        code_verifier=code_verifier,
        autogenerate_code_verifier=code_verifier is None
    )

    flow.redirect_uri = GOOGLE_REDIRECT_URI

    return flow


def generate_authorization_url(user_id: int):

    state = secrets.token_urlsafe(32)

    flow = create_google_flow()

    authorization_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        state=state
    )

    # Keep the PKCE verifier paired with state across the Google redirect.
    redis_client.setex(
        f"google_oauth_state:{state}",
        600,
        json.dumps({
            "user_id": user_id,
            "code_verifier": flow.code_verifier
        })
    )

    return authorization_url


def consume_oauth_state(state: str) -> tuple[int, str] | None:

    # GETDEL makes the state usable only once.
    saved_state = redis_client.getdel(
        f"google_oauth_state:{state}"
    )

    if saved_state is None:
        return None

    try:
        state_data = json.loads(saved_state)
    except (TypeError, ValueError):
        return None

    if not isinstance(state_data, dict):
        return None

    user_id = state_data.get("user_id")
    code_verifier = state_data.get("code_verifier")

    if isinstance(user_id, bool) or not isinstance(user_id, int):
        return None

    if not isinstance(code_verifier, str) or not code_verifier:
        return None

    return user_id, code_verifier


def exchange_authorization_code(code: str, code_verifier: str):

    flow = create_google_flow(code_verifier=code_verifier)
    flow.fetch_token(code=code)

    return flow.credentials


def verify_google_identity(credentials):

    if not credentials.id_token:
        raise ValueError("Google ID token was not returned")

    claims = id_token.verify_oauth2_token(
        credentials.id_token,
        GoogleRequest(),
        GOOGLE_CLIENT_ID
    )

    if not claims.get("email_verified"):
        raise ValueError("Google email is not verified")

    return {
        "google_user_id": claims["sub"],
        "email": claims["email"].lower()
    }
