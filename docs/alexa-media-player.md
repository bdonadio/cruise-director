# Alexa Media Player

[Alexa Media Player](https://github.com/alandtse/alexa_media_player) (AMP) is the
custom integration that lets Home Assistant send SSML (including our
`<audio src=…>` tag) to each Echo. It uses Amazon's unofficial app API, so it
breaks now and then; it's the most fragile piece of this setup.

## Install

1. **Home Assistant 2026.11+:** HACS is built in as the **Marketplace**.
   Older versions: install [HACS](https://hacs.xyz) first.
2. Search **Alexa Media Player** → Download → restart Home Assistant.
3. Settings → Devices & services → Add integration → **Alexa Media Player**.
   - Amazon region: `amazon.com` (US)
   - Log in with **the Amazon account your Echos are registered to**.
   - 2-step verification: use an authenticator app (OTP). AMP walks you through
     adding a secret so it can re-login on its own.

## Login fails with "There was a problem"

Known issue in AMP 5.20.0 and earlier
([#3667](https://github.com/alandtse/alexa_media_player/issues/3667)): Amazon
changed its login page. It's fixed in `alexapy` 1.35.0, but AMP 5.20.0 still
pins 1.34.0. **Check first whether a newer AMP release has the fix.** If not, the
manual workaround is:

1. Open the HA **Terminal** (Terminal & SSH add-on on HA OS, or
   `docker exec -it <ha-container> sh` on Docker).
2. Edit `/config/custom_components/alexa_media/manifest.json` and change
   `"alexapy==1.34.0"` to `"alexapy==1.35.0"`.
3. Restart Home Assistant, then add the integration again. HA installs the new
   alexapy the first time the integration is set up.

A Marketplace update of AMP overwrites this edit. That's fine once the new
release requires alexapy 1.35.0 or newer.

## Find your Echo entity IDs

Settings → Devices & services → Alexa Media Player → entities. You want the
`media_player.*` entity for **each individual Echo**, e.g.
`media_player.kitchen_echo_show`.

- **Don't use Alexa speaker groups / "Everywhere".** The `<audio>` tag fails on
  groups; list each device instead.
- An Echo that's offline is skipped; the others still play.

Quick test (Developer tools → Actions):

```yaml
action: notify.alexa_media
data:
  target: media_player.kitchen_echo_show
  message: "Testing one two three"
  data:
    type: tts
```
