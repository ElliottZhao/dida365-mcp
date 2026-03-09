"""OAuth2 authentication for Dida365 API.

Supports two modes:
1. **Token via env var** (``DIDA365_ACCESS_TOKEN``) — for Docker / headless.
2. **Browser-based OAuth flow** — for local development.
"""

from __future__ import annotations

import json
import logging
import os
import secrets
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from typing import Optional
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

log = logging.getLogger(__name__)

# --------------------------------------------------------------------------- #
#  Service configuration
# --------------------------------------------------------------------------- #

SERVICE_CONFIG = {
    "dida365": {
        "authorize_url": "https://dida365.com/oauth/authorize",
        "token_url": "https://dida365.com/oauth/token",
        "api_base": "https://api.dida365.com/open/v1",
    },
    "ticktick": {
        "authorize_url": "https://ticktick.com/oauth/authorize",
        "token_url": "https://ticktick.com/oauth/token",
        "api_base": "https://api.ticktick.com/open/v1",
    },
}

TOKEN_FILE = Path(os.getenv("DIDA365_TOKEN_FILE", ".token.json"))


# --------------------------------------------------------------------------- #
#  Token persistence
# --------------------------------------------------------------------------- #


def load_token() -> Optional[str]:
    """Load access token from disk."""
    if TOKEN_FILE.exists():
        try:
            data = json.loads(TOKEN_FILE.read_text())
            return data.get("access_token")
        except (json.JSONDecodeError, OSError):
            log.warning("Failed to read token file %s", TOKEN_FILE)
    return None


def save_token(token_data: dict) -> None:
    """Persist token data to disk."""
    try:
        TOKEN_FILE.write_text(json.dumps(token_data, indent=2))
    except OSError:
        log.warning("Failed to save token to %s", TOKEN_FILE)


# --------------------------------------------------------------------------- #
#  OAuth2 callback server (local dev only)
# --------------------------------------------------------------------------- #


class _OAuthCallbackHandler(BaseHTTPRequestHandler):
    """Minimal HTTP handler that captures the OAuth2 authorization code."""

    auth_code: Optional[str] = None
    error: Optional[str] = None

    def do_GET(self) -> None:
        query = parse_qs(urlparse(self.path).query)

        if "code" in query:
            _OAuthCallbackHandler.auth_code = query["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(
                b"<h1>Authorization successful!</h1>"
                b"<p>You can close this window.</p>"
            )
        elif "error" in query:
            _OAuthCallbackHandler.error = query.get(
                "error_description", query["error"]
            )[0]
            self.send_response(400)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(
                f"<h1>Authorization failed</h1>"
                f"<p>{_OAuthCallbackHandler.error}</p>".encode()
            )
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        """Suppress default stderr logging."""


# --------------------------------------------------------------------------- #
#  Token exchange (used by both browser flow and code-grant)
# --------------------------------------------------------------------------- #


async def exchange_code(
    code: str,
    client_id: str,
    client_secret: str,
    redirect_uri: str,
    service_type: str = "dida365",
) -> str:
    """Exchange an authorization code for an access token."""
    config = SERVICE_CONFIG[service_type]

    async with httpx.AsyncClient() as http:
        resp = await http.post(
            config["token_url"],
            data={
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri,
            },
            auth=(client_id, client_secret),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        resp.raise_for_status()
        token_data = resp.json()

    save_token(token_data)
    access_token: str = token_data["access_token"]
    log.info("Token exchange successful.")
    return access_token


# --------------------------------------------------------------------------- #
#  OAuth2 browser flow (local dev)
# --------------------------------------------------------------------------- #


async def authenticate(
    client_id: str,
    client_secret: str,
    service_type: str = "dida365",
    redirect_uri: str = "http://localhost:8080/callback",
    scope: str = "tasks:write tasks:read",
) -> str:
    """Run the full OAuth2 authorization code flow.

    This opens a browser for the user to authorize, then exchanges the
    code for an access token.  Only suitable for local / interactive use.
    In Docker, set ``DIDA365_ACCESS_TOKEN`` instead.
    """
    config = SERVICE_CONFIG[service_type]
    state = secrets.token_urlsafe(16)

    parsed = urlparse(redirect_uri)
    port = parsed.port or 8080

    # --- Start callback server in a thread ---
    _OAuthCallbackHandler.auth_code = None
    _OAuthCallbackHandler.error = None
    server = HTTPServer(("127.0.0.1", port), _OAuthCallbackHandler)

    thread = Thread(target=server.handle_request, daemon=True)
    thread.start()

    # --- Open browser ---
    params = {
        "client_id": client_id,
        "scope": scope,
        "state": state,
        "redirect_uri": redirect_uri,
        "response_type": "code",
    }
    auth_url = f"{config['authorize_url']}?{urlencode(params)}"
    log.info("Opening browser for authorization...\n%s", auth_url)
    webbrowser.open(auth_url)

    # --- Wait for callback ---
    thread.join(timeout=120)
    server.server_close()

    if _OAuthCallbackHandler.error:
        raise RuntimeError(
            f"OAuth authorization failed: {_OAuthCallbackHandler.error}"
        )
    if not _OAuthCallbackHandler.auth_code:
        raise RuntimeError(
            "OAuth authorization timed out — no code received within 120s."
        )

    return await exchange_code(
        code=_OAuthCallbackHandler.auth_code,
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        service_type=service_type,
    )
