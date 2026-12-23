# ledwall

ledwall drives WLED LED matrix panels (built for the Apollo M-1, 64x64) from a Docker container on a NAS.

- Shows photos from an Immich album on a schedule
- Switches to WLED animations at set hours, and to music-reactive effects while Spotify plays
- Shows a guest Wi-Fi QR code for 60 seconds on request
- Flashes alerts from Hubitat, such as the doorbell
- Turns the panel off during sleep hours

Status: version 0.1.0 shows photos from one Immich album on each panel, shows the guest Wi-Fi QR code on request, and has a small web page. The schedule, animations, Spotify and Hubitat alerts come next.

## How it works

One Python process decides what each panel shows. Photos, the QR code and alerts are drawn by ledwall and streamed to WLED over DDP. Animations, music and sleep are WLED's own presets, switched through WLED's JSON API.

Priority, highest first: alert, guest QR, Spotify, manual mode, schedule.

## Web page and API

The page at `http://NAS_ADDRESS:8080` has buttons for the QR code, next photo, pause and resume. The same actions are plain HTTP calls, for Hubitat or a phone shortcut. Each takes an optional `panel=` name; without it, every panel reacts.

```
POST /api/qr?seconds=60      show the guest Wi-Fi QR (default from settings)
POST /api/qr/hide            go back to photos now
POST /api/next               next photo
POST /api/pause              keep the current photo
POST /api/resume             carry on with the slideshow
GET  /api/status             what each panel shows now
GET  /healthz                quick health check
```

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

Images are published to `ghcr.io/mulderbaba/ledwall` for `linux/amd64`. Pin a version such as `0.1.0` rather than `latest`.

## Secrets

Never commit real settings. `config.yaml`, `secrets.env` and any `.env` file are ignored by git and by Docker builds. Only the `*.example.*` files, with placeholders, belong in this repository.

## Releases

Tag a version (`v0.1.0`) and push the tag. The release workflow builds the image and publishes it to GitHub Container Registry with the version and `latest` tags.

## License

MIT
