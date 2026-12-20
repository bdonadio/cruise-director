# iPhone Shortcut: announce in your own voice

The Shortcut records you and uploads the recording. Everyone hears the chime and
then **your actual voice**.

## You'll need

From **Settings → Devices & services → Cruise Director → Configure → iPhone
Shortcut & Alexa skill info**:

- the Shortcut URL: your **local URL** + `/api/cruise_director/announce`, e.g.
  `http://192.168.1.10:8123/api/cruise_director/announce`
- the token: `Bearer …`

## Build it

**Shortcuts** app → **+** → name it **Ship Announcement**. Add three actions:

1. **Record Audio**
   - Tap the arrow to expand: Audio Quality **Normal**, Start Recording
     **Immediately**, Finish Recording **On Tap**
2. **Get Contents of URL**
   - URL: the Shortcut URL above
   - Expand → Method: **POST**
   - Headers → **Add new header**: key `Authorization`, value `Bearer <token>`
     (the word Bearer, a space, then the token)
   - Request Body: **File** → tap *File* and choose **Recorded Audio**
3. *(Optional)* **Show Notification**: `Announcement sent 🛳️`

**Use it:** "Hey Siri, Ship Announcement." Recording starts right away; tap to
finish. Recordings are trimmed, volume-normalized and capped at 60 seconds.

## Variations

Add options to the end of the URL:

| URL ending | Effect |
|---|---|
| `/announce?targets=echos` | Echos only |
| `/announce?targets=local` | Local speakers only |
| `/announce?chime=Bell` | Use `chimes/Bell.*` instead of the default |
| `/announce?targets=echos&chime=Bell` | Both |

Duplicate the Shortcut once for each variation you want Siri to know by name.

## Where it works

The local URL only works **at home on Wi-Fi**, or away from home over your VPN
(e.g. Tailscale). If HA is publicly reachable (e.g. Nabu Casa), you can use the
public URL instead, so it works anywhere; the token protects it.

## Sharing with family

- Share it via ⋯ → **Share** → **Copy iCloud Link**. **The token is saved inside
  the Shortcut**, so share only with people you'd give it to.
- If a token leaks, delete and re-add the integration to get a new one.
  Settings are lost, so note them first.

## If it fails

| Result | Cause |
|---|---|
| `{"ok": false, "error": "bad token"}` | Header must be exactly `Authorization` = `Bearer <token>` |
| Times out | Phone isn't on the home network/VPN, or the local URL is wrong |
| `could not process audio` | Recording was empty or very short |
| `ok: true` but silence | See [Troubleshooting](troubleshooting.md). The upload worked; playback didn't. |
