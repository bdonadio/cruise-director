# Cruise Director

Disney-Cruise-style whole-house announcements for Home Assistant and Amazon
Echo: a custom chime, then your message, played on every Echo plus any
Sonos/Cast speakers.

- **📱 iPhone Shortcut:** "Hey Siri, Ship Announcement" records **your real voice**;
  everyone hears chime + your recording.
- **🗣️ Alexa skill:** "Alexa, open Cruise Director" → "What's the announcement?" →
  chime + Alexa reads it on every Echo.
- **🕛 Noon Captain's update:** every day at noon, a Captain's update with the
  live weather, followed by a random ship-horn tune.

## How it works

```
 📱 iPhone Shortcut               🗣️ "Alexa, open Cruise Director"      🕛 HA noon automation
   (records voice)                  Amazon cloud ──HTTPS (signed)──┐      (rest_command)
        │ POST audio (LAN/VPN, token)                              │            │ POST text
        ▼                                                          ▼            ▼
 ┌──────────────────────── cruise-director container ─────────────────────────────────┐
 │ private :8095  /announce  /announce/text  /clips  /chimes        (LAN / tailnet)    │
 │ public  127.0.0.1:8096  /alexa (verified)  /clips  /chimes  ◀── Tailscale Funnel ◀─ Internet
 │ ffmpeg: chime + voice → Alexa-spec MP3 (48 kbps, 24 kHz mono)                       │
 └───────────────────────────────┬────────────────────────────────────────────────────┘
                                 │ HA webhook (local only)
                                 ▼
                  Home Assistant  (homeassistant/cruise_director.yaml)
              ┌──────────────────┴─────────────────────┐
   Alexa Media Player                         media_player.play_media
   notify.alexa_media                          announce: true
   "<audio src='https://…/clip.mp3'/>"         http://<lan-ip>:8095/clips/…
              │                                        │
   Amazon cloud fetches the MP3 over                Sonos / Cast speakers
   the public URL → plays on each Echo              fetch it on the LAN
```

**Why a public URL is needed:** Echos never download audio from your network.
Amazon's cloud fetches the MP3 and streams it to the Echo, so clips and chimes
must be on a public HTTPS address with a trusted certificate. The public
listener serves only random-named clips (auto-deleted after 15 min), chime/horn
files, and the signature-verified Alexa endpoint. Everything else is 404.

## What's in the repo

| Path | What |
|---|---|
| `app/announcer.py` | HTTP service: builds clips, serves audio, calls the HA webhook |
| `app/alexa_skill.py` | Self-hosted Alexa skill endpoint with Amazon signature verification |
| `Dockerfile`, `compose.yaml`, `.env.example` | Container |
| `homeassistant/cruise_director.yaml` | HA package: scripts, webhook + noon automations, rest_command |
| `skill/interaction-model.json` | Alexa skill interaction model (paste into the developer console) |
| `docs/` | Setup for the parts that can't be containerized |

## Requirements

- A Docker host on the same LAN as Home Assistant (host networking). Home
  Assistant OS users: run this on another machine and set `HA_URL` (see
  [docs/home-assistant.md](docs/home-assistant.md)).
- Home Assistant with **Alexa Media Player** (custom integration)
- A public HTTPS path to the host: **Tailscale Funnel** (free) or Cloudflare Tunnel
- An Amazon developer account (free) for the skill. Same account as your Echos.
- Your own sound files (not included): a chime and, optionally, horn tunes

## Setup order

1. [Public HTTPS](docs/public-https.md): Tailscale Funnel to `127.0.0.1:8096`
2. **Container**
   ```sh
   cp .env.example .env && chmod 600 .env    # fill it in
   mkdir -p data/chimes data/horns && sudo chown -R 1000:1000 data
   docker compose up -d --build
   curl http://localhost:8095/health          # {"ok": true}
   ```
3. [Sounds](docs/sounds.md): drop your chime into `data/chimes/` and horns into `data/horns/`
4. [Alexa Media Player](docs/alexa-media-player.md): install and log in, find your Echo entity IDs
5. [Home Assistant package](docs/home-assistant.md): secrets, speaker lists, weather entity, restart
6. [iPhone Shortcut](docs/iphone-shortcut.md): first end-to-end test
7. [Alexa skill](docs/alexa-skill.md): "Alexa, open Cruise Director"

[Troubleshooting](docs/troubleshooting.md)

## API (private port)

All `POST`s need `Authorization: Bearer <ANNOUNCE_TOKEN>`.

| Request | Body | Query / JSON fields |
|---|---|---|
| `POST /announce` | raw audio (any format ffmpeg reads, e.g. iPhone `.m4a`), ≤60 s used | `?chime=<name>&targets=all\|echos\|local` |
| `POST /announce/text` | JSON or plain text | `message`, `chime`, `targets`, `outro` (folder under `data/`, random file, e.g. `horns`) |
| `GET /health` | | |

```sh
curl -X POST http://<host>:8095/announce/text -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"message":"Dinner is served","outro":"horns"}'
```
