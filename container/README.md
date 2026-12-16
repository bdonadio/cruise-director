# Standalone container (advanced)

**Most people should use the integration instead** (see the main README). This
folder contains the original standalone version: a small Docker service that
does the same audio work outside Home Assistant. Consider it only if you'd rather
expose a separate port than any part of Home Assistant, e.g. a Tailscale Funnel
pointed at this container instead of HA.

It provides the same Shortcut, skill and text endpoints, with different paths:
`/announce`, `/announce/text`, `/alexa`, `/clips/…`, `/chimes/…`. It hands
playback to Home Assistant through a webhook and a YAML package.

## Pieces

| File | |
|---|---|
| `app/announcer.py`, `app/alexa_skill.py` | The service (Python stdlib + ffmpeg + `cryptography`) |
| `Dockerfile`, `compose.yaml`, `.env.example` | Container |
| `homeassistant-package.yaml` | HA package: scripts, webhook + noon automations, `rest_command` |

## Setup

1. **Container**
   ```sh
   cp .env.example .env && chmod 600 .env          # fill it in
   mkdir -p data/chimes data/horns && sudo chown -R 1000:1000 data
   docker compose up -d --build
   curl http://localhost:8095/health                # {"ok": true}
   ```
   It uses host networking. The public listener binds `127.0.0.1:PUBLIC_PORT`
   (default 8096), and HA is expected on the same host at `127.0.0.1:8123`
   (`HA_URL`).
2. **Public access:** expose only `127.0.0.1:8096` (e.g.
   `tailscale funnel --bg http://127.0.0.1:8096`), and set `PUBLIC_BASE_URL`.
3. **Home Assistant:** enable packages, copy `homeassistant-package.yaml` to
   `config/packages/cruise_director.yaml`, add the two secrets listed at its top,
   edit the `EDIT` spots, and restart HA.
4. **Sounds:** `data/chimes/`, `data/horns/`.
5. **Shortcut:** `http://<docker-host>:8095/announce`, header
   `Authorization: Bearer <ANNOUNCE_TOKEN>`.
6. **Skill endpoint:** `<PUBLIC_BASE_URL>/alexa`, with `ALEXA_SKILL_ID` set in `.env`.

The Alexa Media Player, skill creation and Shortcut guides in `../docs/` apply
here too; only the URLs differ.
