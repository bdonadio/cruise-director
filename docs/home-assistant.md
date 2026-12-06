# Home Assistant package

Everything HA-side is in one package file:
[`homeassistant/cruise_director.yaml`](../homeassistant/cruise_director.yaml).

| Piece | Purpose |
|---|---|
| `script.cruise_director_play` | Plays a recorded clip (iPhone Shortcut) on Echos + local speakers |
| `script.cruise_director_say` | Text announcement: chime → spoken text → optional outro (horn) |
| `automation` **Cruise Director Webhook** | Receives announcements from the container, calls one of the scripts |
| `automation` **Cruise Director Noon Announcement** | Daily Captain's update + random horn |
| `rest_command.cruise_director_announce_text` | Lets HA send text announcements to the container |

## Install

1. **Enable packages** in `configuration.yaml` (skip if you already have this):
   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```
2. Copy `cruise_director.yaml` to `<config>/packages/`.
3. Add to `secrets.yaml`:
   ```yaml
   cruise_director_webhook_id: cruise_director_<random>   # = HA_WEBHOOK_ID in .env
   cruise_director_auth: "Bearer <ANNOUNCE_TOKEN>"         # = ANNOUNCE_TOKEN in .env
   ```
4. Edit the package (search for `EDIT`):
   - `echo_targets` and `local_targets` in **both** scripts. Use
     `local_targets: []` if you have no Sonos/Cast speakers.
   - The weather entity `w:` in the noon automation (any `weather.*` entity).
   - Optional: the noon wording, or the trigger time (11:59:20 starts early so
     the horn lands near 12:00).
5. **Restart Home Assistant.** A YAML reload isn't enough the first time because
   `rest_command` is new. Developer tools → YAML → Check configuration first.

## Home Assistant OS / different host

The package assumes the container runs **on the same host** as HA (both on host
networking), so:

- `rest_command` posts to `http://127.0.0.1:8095`. If the container is on
  another machine, change it to `http://<docker-host-ip>:8095`.
- The webhook trigger is `local_only: true`, which accepts any LAN address,
  so `HA_URL=http://<ha-ip>:8123` in `.env` works.

## Test

Developer tools → Actions:

```yaml
action: rest_command.cruise_director_announce_text
data:
  message: This is a test of the ship announcement system.
  outro: horns
```

The container logs should show `text announcement (...)`, followed by Amazon
fetching `/chimes/...` from `127.0.0.1` (via the tunnel), and the LAN speakers
fetching from their own IP.

## Notes

- Local (Sonos/Cast) text uses `tts.google_translate_say`. Swap in any TTS you
  prefer.
- Sonos announce mode has no "finished speaking" event, so the horn after
  local TTS waits an estimated ~2.6 words/second.
- The scripts run `mode: queued`, so back-to-back announcements wait their turn.
