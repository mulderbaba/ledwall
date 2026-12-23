"""One-time Spotify sign-in: python -m ledwall.spotify_login

Run it on a laptop, not the NAS: Spotify only sends the sign-in back to
http://127.0.0.1. It prints a link, waits for you to approve in the browser,
and writes spotify-token.json. Copy that file into the NAS's config folder.

Needs SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET in the environment, from your
own app at developer.spotify.com with http://127.0.0.1:8888/callback as its
redirect address.
"""

from __future__ import annotations

import json
import os
import secrets
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx

REDIRECT = "http://127.0.0.1:8888/callback"
SCOPES = "user-read-currently-playing user-read-playback-state"
AUTHORIZE_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"


def authorize_link(client_id: str, state: str) -> str:
    query = urllib.parse.urlencode({"client_id": client_id, "response_type": "code",
                                    "redirect_uri": REDIRECT, "scope": SCOPES, "state": state})
    return f"{AUTHORIZE_URL}?{query}"


def wait_for_code(expected_state: str) -> str:
    result: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if params.get("state", [""])[0] == expected_state and "code" in params:
                result["code"] = params["code"][0]
                body = b"Signed in. You can close this tab."
            else:
                body = b"Sign-in did not complete. Try again."
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 8888), Handler)
    while "code" not in result:
        server.handle_request()
    server.server_close()
    return result["code"]


def main() -> None:
    client_id = os.environ.get("SPOTIFY_CLIENT_ID", "")
    client_secret = os.environ.get("SPOTIFY_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        sys.exit("Set SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET first.")
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "spotify-token.json")
    state = secrets.token_urlsafe(16)
    print("Open this link and approve:\n" + authorize_link(client_id, state))
    code = wait_for_code(state)
    resp = httpx.post(TOKEN_URL, auth=(client_id, client_secret), data={
        "grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT})
    resp.raise_for_status()
    out.write_text(json.dumps({"refresh_token": resp.json()["refresh_token"]}))
    print(f"Saved {out}. Copy it into the NAS's ledwall/config folder.")


if __name__ == "__main__":
    main()
