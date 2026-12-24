# 🛳️ Cruise Director

**Cruise-ship-style announcements for Home Assistant and Amazon Echo.**

A custom chime, then your message, on every Echo in the house (plus Sonos/Cast
speakers if you have them), like the shipboard announcements on a Disney
cruise.

- **📱 Your own voice from your iPhone:** "Hey Siri, Ship Announcement" records
  you; everyone hears the chime and then your actual recording.
- **🗣️ From any Echo:** "Alexa, open Cruise Director" → *"What's the
  announcement?"* → chime + Alexa reads it on every Echo.
- **🕛 The noon Captain's update:** every day at noon, a Captain's update with
  your live weather, then a random ship's-horn tune. Optionally, a
  [fleet report](docs/fleet-report.md) on where a real Disney ship is today.
- **🤖 From automations:** one action, `cruise_director.announce`, with an
  optional random "outro" sound afterward.
- **🎙️ Voices:** Alexa's own voice, or any Home Assistant text-to-speech engine
  (Amazon Polly, ElevenLabs, Piper…), with separate Captain and Cruise Director
  [voices](docs/voices.md).
- **📱 Phones and tablets:** a notification with the announcement on iPhones
  and iPads (press and hold to play), spoken aloud on Android. See
  [phones](docs/phones.md).
- **🎅 Holiday characters:** Santa on Christmas Eve, Cupid on Valentine's Day,
  or your own: a message, a date and time, and a character voice. See
  [holiday announcements](docs/holidays.md).

> Not affiliated with or endorsed by Disney or Amazon. **No audio is
> included.** You supply your own chime and horn files.

## How it works

```
 📱 iPhone Shortcut        🗣️ "Alexa, open Cruise Director"        🤖 Automations
  records your voice         Amazon sends the transcribed text       cruise_director.announce
        │                               │                                  │
        ▼                               ▼                                  ▼
 ┌──────────────────────── Home Assistant + Cruise Director ────────────────────────┐
 │  /api/cruise_director/announce        ← recordings (token, home network)          │
 │  /api/cruise_director/public/alexa    ← Alexa skill (Amazon-signed requests only) │
 │  ffmpeg: chime + voice → MP3 in the format Alexa requires                         │
 │  /api/cruise_director/public/…mp3     → audio for Amazon to download              │
 └──────────────┬───────────────────────────────────────────────┬───────────────────┘
                │ Alexa Media Player                            │ media_player.play_media
                │ "<audio src='https://…/public/…mp3'/>"         │ (announce)
                ▼                                               ▼
   Amazon's cloud downloads the MP3                    Sonos / Cast speakers
   over your public HTTPS URL                          fetch it on your network
   → plays on each Echo
```

**The one hard requirement:** Echos never download audio from your network.
Amazon's cloud downloads the MP3 and streams it to the Echo, so **Amazon must be
able to reach `/api/cruise_director/public/` on a public HTTPS URL with a trusted
certificate**. Nabu Casa, Tailscale Funnel, Cloudflare Tunnel or your own
reverse proxy all work; see [Public access](docs/public-access.md). Only that
one path needs to be public.

More detail: [How it works](docs/how-it-works.md).

## Requirements

| | |
|---|---|
| Home Assistant | 2025.1 or newer (any install type: OS, Container, Core) |
| [Alexa Media Player](https://github.com/alandtse/alexa_media_player) | Custom integration, logged in to the Amazon account your Echos use |
| Public HTTPS | Nabu Casa, Tailscale Funnel, Cloudflare Tunnel or a reverse proxy |
| Sounds | Your own chime (and horn files for the noon update), uploaded through HA's Media panel |
| Optional: Alexa skill | Free Amazon developer account, same Amazon account as your Echos |
| Optional: iPhone Shortcut | iPhone on your home Wi-Fi or VPN |

## Setup

| Step | Guide | Time |
|---|---|---|
| 1. Install Alexa Media Player and log in | [Alexa Media Player](docs/alexa-media-player.md) | 10 min |
| 2. Install Cruise Director | [Installation](docs/installation.md) | 5 min |
| 3. Make `/api/cruise_director/public/` reachable | [Public access](docs/public-access.md) | 5–20 min |
| 4. Upload your chime and horns (Media panel) | [Sounds](docs/sounds.md) | 5 min |
| 5. Test from Developer tools | [Installation → Test](docs/installation.md#test-it) | 1 min |
| 6. iPhone Shortcut | [iPhone Shortcut](docs/iphone-shortcut.md) | 5 min |
| 7. Alexa skill | [Alexa skill](docs/alexa-skill.md) | 10 min |
| 8. Noon Captain's update | [Noon announcement](docs/noon-announcement.md) | 2 min |
| 9. Optional: fleet report | [Fleet report](docs/fleet-report.md) | 1 min |
| 10. Optional: Captain and Cruise Director voices | [Voices](docs/voices.md) | 5–15 min |
| 11. Optional: holiday characters | [Holiday announcements](docs/holidays.md) | 5 min |
| 12. Optional: phones and tablets | [Phones and tablets](docs/phones.md) | 2 min |

[Actions & HTTP API](docs/api.md) · [Troubleshooting](docs/troubleshooting.md) ·
[Standalone container (advanced)](container/README.md)

## Quick install

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bdonadio&repository=cruise-director&category=integration)

Or in HACS (the **Marketplace** in Home Assistant 2026.11+): ⋮ → **Custom
repositories** → `https://github.com/bdonadio/cruise-director`, type
**Integration** → download **Cruise Director** → restart → **Settings → Devices &
services → Add integration → Cruise Director**.

## Example

```yaml
action: cruise_director.announce
data:
  message: Dinner is now being served in the main dining room.
  outro: horns        # optional: random sound from the horns folder
  targets: all        # all | echos | local
```

## Limitations

- **Echo playback goes through Alexa Media Player**, which uses Amazon's
  unofficial API and breaks from time to time when Amazon changes things.
- **Echos play one after another, a second or two apart**, not in perfect sync.
- **Alexa speaker groups can't play custom audio.** List individual Echos.
- **Alexa+** is unreliable at launching custom skills by voice. "Alexa, open
  Cruise Director" works best. See [Alexa skill](docs/alexa-skill.md#alexa-caveats).
- **The Alexa skill uses Alexa's voice**, since Amazon only gives the skill the
  transcribed text. Use the iPhone Shortcut for your own voice.

## License

[MIT](LICENSE)
