# Troubleshooting

Start with the container logs: `docker logs -f cruise-director`.

A healthy text announcement looks like:

```
text announcement (chime=… outro=horns-… targets=all): Good afternoon…
127.0.0.1    "POST /announce/text" 200
192.168.x.y  "GET /chimes/<chime>.mp3" 200     ← Sonos (LAN)
127.0.0.1    "GET /chimes/<chime>.mp3" 200     ← Amazon, via the tunnel (one per Echo)
127.0.0.1    "GET /chimes/horns-….mp3" 200
```

| Symptom | Likely cause |
|---|---|
| Echos silent, **no** `127.0.0.1 GET` lines | Amazon can't reach the public URL: check `tailscale funnel status`, the policy `funnel` attr, and test the URL from cellular. Or AMP is logged out (HA → Repairs / AMP integration). |
| Echo says "Simon says…", "sorry, there was a problem", or "file not found" **after** a `200` GET | Audio format: wrong bitrate/sample rate, or embedded album art. Delete `data/chimes-alexa/*` to regenerate with the current converter. |
| Works on Sonos, not Echo | The same two causes as above. Sonos tolerates both. |
| Plays on some Echos, not others | Offline device, or a speaker **group** in `echo_targets`. List individual devices. |
| Alexa does the built-in Announcement instead of the skill | Invocation name collides with a built-in feature. See [alexa-skill.md](alexa-skill.md). |
| "open cruise director" → Alexa+ answers itself | See the Alexa+ caveats in [alexa-skill.md](alexa-skill.md). Check `last_called_summary`. |
| `rejected /alexa request: unexpected skill id` | `ALEXA_SKILL_ID` in `.env` doesn't match the console. |
| `rejected /alexa request: stale timestamp` | Host clock off by more than 150 s. Fix NTP. |
| Shortcut gets `401 bad token` | Header must be `Authorization: Bearer <token>` exactly. |
| Shortcut times out away from home | The private port isn't public. Connect Tailscale/VPN. |
| `home assistant: …` 502 from `/announce` | Wrong `HA_URL`/`HA_WEBHOOK_ID`, or the webhook automation is disabled. |
| AMP login "There was a problem" | See [alexa-media-player.md](alexa-media-player.md). |
| Noon horn plays early/late on Sonos | Local horn timing is estimated from word count. Adjust the `2.6` in `cruise_director_say`. |

Public-port 404s for `/`, `/index.php`, etc. are internet scanners and are expected.
