import asyncio
import json

import httpx

from ledwall.spotify import MusicState, SpotifyClient
from ledwall.spotify_login import authorize_link


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_music_state_waits_before_turning_off():
    clock = Clock()
    state = MusicState(stop_after=60, clock=clock)
    assert state.update(False) is False
    assert state.update(True) is True
    clock.now = 30
    assert state.update(False) is True
    clock.now = 61
    assert state.update(False) is False


def make_client(tmp_path, playing_status=200, is_playing=True):
    token_file = tmp_path / "spotify-token.json"
    token_file.write_text(json.dumps({"refresh_token": "refresh-example"}))
    calls = []

    def handler(request: httpx.Request):
        calls.append(request.url.host)
        if request.url.host == "accounts.spotify.com":
            assert b"refresh-example" in request.content
            return httpx.Response(200, json={"access_token": "access-example", "expires_in": 3600})
        assert request.headers["Authorization"] == "Bearer access-example"
        if playing_status == 204:
            return httpx.Response(204)
        return httpx.Response(200, json={"is_playing": is_playing})

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return SpotifyClient("id", "secret", token_file, http), http, calls


def test_is_playing_refreshes_token_once(tmp_path):
    client, http, calls = make_client(tmp_path)

    async def go():
        async with http:
            return await client.is_playing(), await client.is_playing()

    assert asyncio.run(go()) == (True, True)
    assert calls.count("accounts.spotify.com") == 1


def test_nothing_playing(tmp_path):
    client, http, _ = make_client(tmp_path, playing_status=204)

    async def go():
        async with http:
            return await client.is_playing()

    assert asyncio.run(go()) is False


def test_login_link_uses_loopback_redirect():
    link = authorize_link("client-example", "state-example")
    assert "redirect_uri=http%3A%2F%2F127.0.0.1%3A8888%2Fcallback" in link
    assert "user-read-currently-playing" in link
