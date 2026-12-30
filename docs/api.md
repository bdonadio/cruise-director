# Actions & HTTP API

## Action: `cruise_director.announce`

Chime → message → optional outro, on Echos and/or local speakers. Returns right
away; playback continues in the background. Announcements are queued, so
back-to-back calls don't overlap.

| Field | Required | Description |
|---|---|---|
| `message` | yes | Text to announce (up to 1000 characters) |
| `chime` | no | Chime name (filename without extension in the `chimes` folder). Defaults to the configured chime |
| `outro` | no | Sound folder (e.g. `horns`) to pick a random sound from, played after the message |
| `targets` | no | `all` (default: speakers and [phones](phones.md)), `speakers`, `echos`, `local` or `phones` |
| `role` | no | `director` (default) or `captain`: which [voice](voices.md) reads it |
| `voice` | no | Override the role's voice for this call, e.g. `Brian`. Only when the role uses a text-to-speech engine |

```yaml
action: cruise_director.announce
data:
  message: The pool deck is now closed. Please make your way to the main theater.
  chime: Bell
  outro: horns
  targets: echos
```

Ideas:
- Washer or dryer done → "Laundry service has completed your order."
- Doorbell → "A guest has arrived at the gangway."
- Bedtime → "The ship will be docking at Dreamland shortly."

## Action: `cruise_director.fleet_report`

Returns a sentence about where a Disney Cruise Line ship (the **Fleet report
ship** setting, or a random one) is today, with
the weather in port. Empty when the **Fleet report** switch is off. See
[Fleet report](fleet-report.md) for the fields and data sources.

```yaml
action: cruise_director.fleet_report
data:
  ship: Wish        # optional
response_variable: fleet
```

## HTTP API

For the iPhone Shortcut and other tools. Authenticate with
`Authorization: Bearer <token>`, using the token shown in **Configure** or any
Home Assistant long-lived access token.

### `POST /api/cruise_director/announce`: voice recording

Body: the raw audio file, in any format ffmpeg reads (iPhone `.m4a`, `.wav`, `.mp3`).

| Query | Default | |
|---|---|---|
| `targets` | `all` | `all`, `speakers`, `echos`, `local`, `phones` |
| `chime` | configured default | chime name |

```sh
curl -X POST "http://homeassistant.local:8123/api/cruise_director/announce?targets=echos" \
  -H "Authorization: Bearer $TOKEN" --data-binary @message.m4a
```

Response: `{"ok": true, "targets": "echos"}`. The clip is built before the response is sent, and playback starts right after.

### `POST /api/cruise_director/announce/text`: text

JSON body `{"message", "chime", "outro", "targets"}`, or a plain-text body (the
message). Query parameters work too.

```sh
curl -X POST http://homeassistant.local:8123/api/cruise_director/announce/text \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"message": "Dinner is served", "outro": "horns"}'
```

### Errors

| Status | Body | Meaning |
|---|---|---|
| 400 | `empty body` / `need message; targets all\|echos\|local\|phones\|speakers` / `targets must be all\|echos\|local\|phones\|speakers` | Nothing uploaded, missing message, or bad `targets` |
| 401 | `bad token` | Wrong or missing token (counts as a failed login) |
| 422 | `could not process audio` | ffmpeg couldn't read the recording |
| 503 | | The integration isn't set up |
