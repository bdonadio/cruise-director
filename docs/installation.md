# Installation

Install and log in to [Alexa Media Player](alexa-media-player.md) first.

## 1. Install the integration

### HACS / Marketplace (recommended)

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bdonadio&repository=cruise-director&category=integration)

Or manually in HACS (called the **Marketplace** in Home Assistant 2026.11+):

1. ⋮ (top right) → **Custom repositories**
2. Repository: `https://github.com/bdonadio/cruise-director`, Type: **Integration** → Add
3. Search **Cruise Director** → **Download**
4. **Restart Home Assistant**

### Manual

Copy `custom_components/cruise_director/` from this repo into
`<config>/custom_components/`, then restart Home Assistant.

## 2. Add and configure it

**Settings → Devices & services → Add integration → Cruise Director**

| Field | What to enter |
|---|---|
| **Echo devices** | Each Echo that should announce (Alexa Media Player entities). Pick individual devices, not speaker groups. |
| **Local speakers** | Optional. Sonos, Cast or other speakers that support announcements. Leave empty for Echo-only. |
| **Text-to-speech for local speakers** | Optional. Any `tts.*` entity. Used only for text announcements on local speakers; Echos use Alexa's voice. If empty, the legacy `tts.google_translate_say` is used when available. |
| **Public URL** | HTTPS base URL Amazon can reach, e.g. `https://abcd1234.ui.nabu.casa` or `https://myhost.tailnet.ts.net`. Base only, no path. See [Public access](public-access.md). |
| **Local URL** | How your speakers reach HA on your network, e.g. `http://192.168.1.10:8123` |
| **Default chime** | Pick from your chimes. Until you upload one, only `default` (a generated three-note chime) is listed; come back here after [adding sounds](sounds.md). |
| **Alexa skill ID** | Optional. Fill in later if you set up the [Alexa skill](alexa-skill.md). |

If Home Assistant already has a text-to-speech engine (Piper, Amazon Polly,
ElevenLabs...), a second, optional **Voices** page follows; leave it on
**Alexa's own voice** to keep the default. See [Voices](voices.md).

After setup, a notification shows the **token** for the iPhone Shortcut. You can
always see it again under **Configure → iPhone Shortcut & Alexa skill info**,
along with the Shortcut URL and skill endpoint.

**Configure** opens a menu:

| Menu item | What's there |
|---|---|
| **Speakers & connection** | Everything in the table above |
| **Voices** | Captain and Cruise Director voices |
| **iPhone Shortcut & Alexa skill info** | Shortcut URL, token and skill endpoint (read-only) |

The integration creates **Media → My media → cruise_director** (with `chimes`
and `horns` folders) on first start; that's where you [upload sounds](sounds.md).

## 3. Make the public path reachable

See [Public access](public-access.md). Amazon must be able to fetch
`<public url>/api/cruise_director/public/...`.

## 4. Add sounds

See [Sounds](sounds.md). It works right away with the generated `default` chime.

## Test it

**Developer tools → Actions:**

```yaml
action: cruise_director.announce
data:
  message: This is a test of the ship announcement system.
  targets: echos
```

You should hear the chime, then Alexa reading the message. If not, see
[Troubleshooting](troubleshooting.md).

To watch what happens, enable debug logging (Settings → Devices & services →
Cruise Director → ⋮ → **Enable debug logging**), or add to `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.cruise_director: info
```

## Updating

HACS shows updates like any other integration. Restart Home Assistant after
updating.

## Removing

Delete the integration under Settings → Devices & services, remove it in HACS,
and delete the `cruise_director` folders in Media and in the config folder if
you don't want your sound files any more. Remove the public path from your tunnel/proxy.
