# Troubleshooting

Turn on logging first (Settings → Devices & services → Cruise Director → ⋮ →
**Enable debug logging**), or add this to `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.cruise_director: info
```

A good announcement logs `Announced (chime=… outro=… targets=…): <message>`.

## Echos are silent

Work through these in order:

1. **Does AMP work?** Try the plain `notify.alexa_media` test in
   [Alexa Media Player](alexa-media-player.md#quick-test-before-cruise-director).
   If that's silent too, AMP is logged out or broken. Check its integration page
   and Repairs.
2. **Can Amazon reach your public URL?** From a phone on cellular, open
   `https://<public url>/api/cruise_director/public/sounds/nope.mp3`. You should
   get a plain **404** from Home Assistant. Timeouts or tunnel error pages mean
   Amazon can't reach it. See [Public access](public-access.md).
3. **Is the Public URL in Configure → Speakers & connection correct?** It must be the base URL only
   (`https://host`), HTTPS, and the same host that works in step 2.
4. **Speaker groups?** Use individual Echos in **Echo devices**.

## Echo says "Sorry, I'm having trouble…", "file not found", or plays the text but skips a sound

Amazon reached the URL but didn't like the audio:

- **Bad certificate:** self-signed or expired. It must be from a public CA.
- **Stale converted file:** delete `config/cruise_director/.alexa/` and try again.
  Files are reconverted on the next use.
- **Very long audio:** more than 240 s total per announcement.

## Works on Sonos/Cast but not Echo

Local speakers fetch from your **local URL**, and Echos from your **public URL**,
so this almost always means a public-access problem (see above).

## Local speakers silent

- Check the **Local URL** in Configure → Speakers & connection: the speakers must be able to reach it.
  Use HA's IP address, not `homeassistant.local`, if a speaker can't resolve
  mDNS names.
- Check that the speaker supports `announce: true` (Sonos and Cast do).
- Text announcements on local speakers need a TTS: set one in Configure, or have
  Google Translate TTS set up.

## Alexa skill

| Symptom | Fix |
|---|---|
| Alexa does its built-in Announcement instead | Invocation name collides; see [Alexa skill → Changing the name](alexa-skill.md#changing-the-name) |
| "There was a problem with the requested skill's response" | Endpoint URL wrong, or the public path isn't reachable. Check HA logs for `Rejected Alexa request` |
| Log: `unexpected skill id` | Skill ID in Configure doesn't match the console |
| Log: `stale timestamp` | Home Assistant's clock is off by more than 150 s |
| Log: `missing/invalid signature headers` | Not from Amazon. Scanners and manual tests show this; it's harmless |
| Alexa+ answers by itself | See [Alexa caveats](alexa-skill.md#alexa-caveats) |

## iPhone Shortcut

See the table at the end of [iPhone Shortcut](iphone-shortcut.md#if-it-fails).

## Noon horn timing

- **Echos:** the horn plays right after the speech; adjust the start time in the
  automation.
- **Local speakers:** timing is estimated at ~2.6 words per second, so there may
  be a short gap or overlap.

## Getting help

Open an issue with:
- your HA version and install type
- the AMP version
- your public access method
- the relevant log lines, with URLs and tokens removed
