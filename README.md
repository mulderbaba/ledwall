# ledwall

ledwall drives WLED LED matrix panels (built for the Apollo M-1, 64x64) from a Docker container on a NAS.

- Shows photos from an Immich album on a schedule
- Switches to WLED animations at set hours, and to music-reactive effects while Spotify plays
- Shows a guest Wi-Fi QR code for 60 seconds on request
- Flashes alerts from Hubitat, such as the doorbell
- Turns the panel off during sleep hours

Status: shows Immich photos, WLED animations and sleep on a daily schedule, switches to music effects while Spotify plays, shows the guest Wi-Fi QR code on request, and flashes Hubitat alerts. Not yet tested on real panels.

## How it works

One Python process decides what each panel shows. Photos, the QR code and alerts are drawn by ledwall and streamed to WLED over DDP. Animations, music and sleep are WLED's own presets, switched through WLED's JSON API.

Priority, highest first: alert, guest QR, Spotify, manual mode, schedule.

## Web page and API

The page at `http://NAS_ADDRESS:8080` has buttons for the QR code, next photo, pause and resume. The same actions are plain HTTP calls, for Hubitat or a phone shortcut. Each takes an optional `panel=` name; without it, every panel reacts.

```
POST /api/qr?seconds=60      show the guest Wi-Fi QR (default from settings)
POST /api/qr/hide            go back to photos now
POST /api/alert?icon=doorbell   flash an icon (doorbell, door, washer, package, info)
POST /api/mode/animations    photos, animations or off until the next schedule slot
POST /api/mode/auto          back to the schedule
POST /api/next               next photo
POST /api/pause              keep the current photo
POST /api/resume             carry on with the slideshow
GET  /api/status             what each panel shows now
GET  /healthz                quick health check
```

## Schedule

Each panel has a day plan of `photos`, `animations` and `sleep` slots in `config.yaml`, with an optional separate weekend plan. A slot like 22:00 to 09:00 runs past midnight. A mode picked on the web page lasts until the next slot starts.

## Spotify

While Spotify plays, panels with `react_to_spotify: true` switch to their `music_preset`, an audio-reactive WLED preset that uses the panel's microphone. They go back once the music has been quiet for `stop_after`.

1. Create an app at developer.spotify.com with `http://127.0.0.1:8888/callback` as its redirect address.
2. On a laptop, set `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET`, then run `python -m ledwall.spotify_login` and approve in the browser.
3. Copy the `spotify-token.json` it writes into the NAS's `config` folder, put the same two values in `secrets.env`, and set `spotify.enabled: true`.

## Hubitat

A Hubitat rule (Rule Machine, "Send HTTP Post") can call `http://NAS_ADDRESS:8080/api/alert?icon=doorbell` when the doorbell rings, or `/api/qr` from a virtual switch shared with Google Home.

## Trying it without Docker

```
pip install .
LEDWALL_CONFIG=./config/config.yaml python -m ledwall
```

Set `IMMICH_API_KEY`, `GUEST_WIFI_SSID` and `GUEST_WIFI_PASSWORD` in the shell first, and set `cache_dir` in the settings to a folder you can write to.

## Running it

1. Copy `docker-compose.example.yml`, `config.example.yaml` and `secrets.example.env` to a folder on the NAS, for example `docker/ledwall/`.
2. Rename them to `docker-compose.yml`, `config/config.yaml` and `config/secrets.env`, and fill in your own values.
3. Deploy the Compose project. The web page opens at `http://NAS_ADDRESS:8080`.

Images are published to `ghcr.io/mulderbaba/ledwall` for `linux/amd64`. Pin a version such as `0.2.0` rather than `latest`.

## Secrets

Never commit real settings. `config.yaml`, `secrets.env` and any `.env` file are ignored by git and by Docker builds. Only the `*.example.*` files, with placeholders, belong in this repository.

## Releases

Tag a version (`v0.2.0`) and push the tag. The release workflow builds the image and publishes it to GitHub Container Registry with the version and `latest` tags.

## License

MIT
