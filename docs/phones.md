# Phones and tablets

Announcements can also go to phones and tablets with the
[Home Assistant Companion app](https://companion.home-assistant.io/):

| Device | What happens |
|---|---|
| **iPhone / iPad** | A time-sensitive notification with the announcement text. When the announcement uses a [text-to-speech voice](voices.md) (or is an iPhone Shortcut recording), the audio is attached: **press and hold** the notification to play it. Works away from home too, through the public path |
| **Android** | The Companion app **speaks the text aloud** with the device's own voice (media volume). Recordings show as a notification |

Apple doesn't let any app play sound automatically when a notification
arrives, which is why iPhones get a playable attachment rather than audio.

## Pick devices

**Settings → Devices & services → Cruise Director → Configure → Speakers &
connection → Phones and tablets.** The list shows every device with the
Companion app; renaming a device in Home Assistant doesn't matter.

## Which announcements go to phones

| `targets` | Echos | Local speakers | Phones |
|---|---|---|---|
| `all` (default) | ✓ | ✓ | ✓ |
| `speakers` | ✓ | ✓ | |
| `echos` | ✓ | | |
| `local` | | ✓ | |
| `phones` | | | ✓ |

So once phones are picked, everything that uses the default, including the
Alexa skill, the iPhone Shortcut and the noon update, reaches them too. To
keep an automation off the phones, give it `targets: speakers`:

```yaml
action: cruise_director.announce
data:
  message: Dinner is served.
  targets: speakers
```

[Holiday announcements](holidays.md) go to phones only when their **Also send
to phones and tablets** box is ticked.

## Notes

- Attached audio expires after 15 minutes. A phone that was offline longer
  still gets the text.
- Notifications are grouped under "cruise_director" on iPhone.
- If a phone is removed from the Companion app, a warning is logged and the
  other devices still get the announcement.
