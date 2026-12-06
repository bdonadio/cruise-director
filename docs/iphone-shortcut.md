# iPhone Shortcut: announce in your own voice

The Shortcut records you, uploads the recording to the container, and everyone
hears chime + your voice.

## Build it

Shortcuts app → **+** → name it **Ship Announcement**. Add these actions:

1. **Record Audio**
   - Expand: Audio Quality **Normal**, Start Recording **Immediately**,
     Finish Recording **On Tap**.
2. **Get Contents of URL**
   - URL: `http://<docker-host-ip>:8095/announce`
   - Expand: Method **POST**
   - Headers: `Authorization` = `Bearer <ANNOUNCE_TOKEN>`
   - Request Body: **File** → pick **Recorded Audio**
3. Optional: **Show Notification**: "Announcement sent 🛳️"

Run it: **"Hey Siri, Ship Announcement."** Recording starts right away; tap to
stop. The container trims leading/trailing silence, normalizes volume, and caps
the recording at 60 seconds.

## Variations

Add query parameters to the URL:

| URL | Effect |
|---|---|
| `…/announce?targets=echos` | Echos only |
| `…/announce?targets=local` | Sonos/Cast only |
| `…/announce?chime=<name>` | Use `data/chimes/<name>.*` instead of the default |

Duplicate the Shortcut for each variation you want on Siri.

## Where it works

The upload goes to the **private** port, so the phone must be on the home
Wi-Fi, or on Tailscale/VPN when away. The phone does **not** need public
access; only Amazon's fetch of the finished clip uses the public URL.

## Sharing the Shortcut

Shortcuts can be shared via iCloud link, but **the token is baked into the
header**. Remove it before sharing, and have the recipient paste their own URL
and token.
