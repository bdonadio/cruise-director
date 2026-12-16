# How it works

Cruise Director is a Home Assistant custom integration. It runs inside Home
Assistant, uses HA's own web server and ffmpeg, and plays announcements through
**Alexa Media Player** (Echos) and standard `media_player` entities (Sonos,
Cast, etc.).

## Three ways in

### 1. iPhone Shortcut (your real voice)

1. The Shortcut records you and POSTs the audio to
   `/api/cruise_director/announce` with the integration's token.
2. ffmpeg builds one MP3: **chime + 0.3 s pause + your recording**. Silence at
   the start and end is trimmed, rumble is filtered, volume is normalized, and
   the recording is capped at 60 s.
3. The MP3 is saved under a random 32-character name in
   `config/cruise_director/.clips/`. It's deleted after 15 minutes.
4. Echos get the SSML message `<audio src='https://<public>/api/cruise_director/public/clips/<id>.mp3'/>`
   through `notify.alexa_media`. Local speakers get `media_player.play_media`
   with `announce: true` and the LAN URL.

### 2. Alexa skill (Alexa's voice)

1. "Alexa, open Cruise Director" → Amazon sends a request to
   `/api/cruise_director/public/alexa`.
2. The integration verifies Amazon's signature (details below), then asks
   Alexa to prompt "What's the announcement?"
3. You answer; Amazon sends the **transcribed text**.
4. The integration replies with silence, so the Echo you spoke to just ends the
   session. Then it announces the text everywhere, as in path 3.

### 3. Text announcements (`cruise_director.announce`)

Used by the skill, automations, the noon blueprint and `POST /announce/text`.

- **Echos** receive a single SSML message:
  `<audio src='…/chime.mp3'/> Your message here <audio src='…/horn.mp3'/>`.
  Alexa plays the chime, speaks the text in its own voice, then plays the
  optional outro.
- **Local speakers** get the chime, then TTS of the text, then the outro. Each
  is a separate `announce` playback, timed with delays: chime length + 0.3 s,
  then about 2.6 words per second of speech.

## Audio format

Alexa's `<audio>` tag is strict: **MP3, 48 kbps, 16 / 22.05 / 24 kHz**, under 240
seconds per response, served over HTTPS with a publicly trusted certificate.
Cruise Director converts every chime and outro to **24 kHz mono 48 kbps** the
first time it's used. It caches the result in `config/cruise_director/.alexa/`
and rebuilds it when the source file changes.

The conversion also **strips embedded album art and ID3 tags**. Alexa refuses
MP3s that contain a cover image, a common surprise with ringtone downloads.

## Endpoints

| Path | Who calls it | Auth |
|---|---|---|
| `GET /api/cruise_director/public/clips/<id>.mp3` | Amazon, local speakers | None. Random 32-char IDs, deleted after 15 min |
| `GET /api/cruise_director/public/sounds/<name>.mp3` | Amazon, local speakers | None. Only converted chimes and outros are served |
| `POST /api/cruise_director/public/alexa` | Amazon | Amazon request signature + your skill ID |
| `POST /api/cruise_director/announce` | iPhone Shortcut | Integration token or HA access token |
| `POST /api/cruise_director/announce/text` | Scripts, other tools | Integration token or HA access token |

Only `/api/cruise_director/public/` needs to be reachable from the internet.

## Security model

- **Public paths serve no Home Assistant data.** They serve only generated
  audio files (never your original files or arbitrary paths; names are strictly
  validated) and the skill endpoint.
- **Alexa requests are verified** following Amazon's rules for self-hosted skills:
  - the signing-certificate URL must be `https://s3.amazonaws.com/echo.api/…`
  - the certificate chain must be valid and lead to a trusted root
  - the certificate must be issued to `echo-api.amazon.com`
  - the RSA-SHA256 signature must match the exact request body
  - the timestamp must be within 150 s
  - the skill ID must match yours

  Anything else gets HTTP 400 and a log warning.
- **The announce endpoints need a token.** It's random, generated at setup, and
  shown in the integration's **Configure** dialog. A real HA long-lived access
  token also works. Wrong tokens count as failed logins, so HA's `ip_ban`
  applies if you have it enabled.
- If your whole Home Assistant is already public (e.g. Nabu Casa), the
  announce endpoints are reachable from the internet too, protected by the
  token. If you expose only the `/public/` path (e.g. a Tailscale Funnel path
  handler), they stay on your home network.

## Files

```
media/cruise_director/        (Media panel → My media → cruise_director)
├── chimes/     your chimes; the filename without extension is the chime name
└── horns/      your noon outro sounds (any folder works as an outro pool)

config/cruise_director/
├── chimes/, horns/   also searched (checked first)
├── .alexa/     generated: Alexa-format copies (safe to delete)
└── .clips/     generated: voice clips, auto-deleted after 15 minutes
```
