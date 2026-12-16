# Alexa Media Player

[Alexa Media Player](https://github.com/alandtse/alexa_media_player) (AMP) is the
community integration that lets Home Assistant send messages, including our
`<audio>` tags, to each Echo. Cruise Director uses its `notify.alexa_media`
action.

It uses Amazon's unofficial app API, so it's the most fragile piece: when Amazon
changes its login or API, AMP needs an update. Keep it current.

## Install

1. HACS / Marketplace → search **Alexa Media Player** → **Download** → restart HA.
2. **Settings → Devices & services → Add integration → Alexa Media Player**
   - Amazon region: e.g. `amazon.com`
   - Sign in with **the Amazon account your Echos are registered to**
   - 2-step verification: AMP asks for an authenticator-app (OTP) secret so it
     can sign in again by itself later. Follow its prompts.
3. AMP creates a `media_player.*` entity for each Echo.

## Pick your Echos

In Cruise Director's setup, the **Echo devices** list only shows AMP entities.

- Choose **individual Echos**. Custom audio doesn't play on Alexa speaker
  groups or "Everywhere".
- An offline Echo is skipped; the rest still play.

## Quick test (before Cruise Director)

**Developer tools → Actions:**

```yaml
action: notify.alexa_media
data:
  target: media_player.kitchen_echo
  message: Testing one two three
  data:
    type: tts
```

If the Echo speaks, AMP is working.

## If login fails

AMP's [issue tracker](https://github.com/alandtse/alexa_media_player/issues) is
the first stop. Search for your exact error message. Login problems usually
follow an Amazon change and are fixed in a new AMP or `alexapy` release.

*Example from late 2026:* AMP 5.20.0 failed at amazon.com with "There was a
problem" ([#3667](https://github.com/alandtse/alexa_media_player/issues/3667)).
The fix was in `alexapy` 1.35.0 before an AMP release required it. The
workaround was to edit `config/custom_components/alexa_media/manifest.json`,
change `"alexapy==1.34.0"` to `"alexapy==1.35.0"`, restart, then add the
integration. Only do this kind of edit when the issue tracker confirms the fix,
and note that the next AMP update overwrites it.

## Debugging what an Echo heard

AMP exposes `last_called_summary` on each Echo's `media_player` entity: the
transcription of the last thing said to it. Check it in **Developer tools →
States** when an Alexa voice command doesn't do what you expect.
