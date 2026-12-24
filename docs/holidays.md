# Holiday announcements

A holiday character speaks on every Echo and local speaker at a set time, on
the same day every year:

> *"Ho ho ho! This is Santa, calling from my sleigh. The reindeer are fed and
> we're heading your way. Time for all good boys and girls to get to bed. I can
> only stop at houses where everyone's asleep!"*

## Add one

**Settings → Devices & services → Cruise Director → Add holiday announcement**
(the ⋮ menu or the button on the integration page).

1. **Start from** a ready-made character, or a blank one:

   | Preset | When |
   |---|---|
   | Santa: Christmas Eve midday | Dec 24, 12:01 PM |
   | Santa: Christmas Eve | Dec 24, 8:00 PM |
   | Santa: Christmas morning | Dec 25, 7:00 AM |
   | Father Time: New Year's Eve | Dec 31, 11:59 PM |
   | Cupid: Valentine's Day | Feb 14, 8:00 AM |
   | Leprechaun: St. Patrick's Day | Mar 17, 8:00 AM |
   | Uncle Sam: Fourth of July | Jul 4, 9:00 AM |
   | Ghost: Halloween | Oct 31, 6:00 PM |

2. **Details:** name, date, time, message, chime, outro folder, whether to
   also send it to [phones and tablets](phones.md), and voice engine. Everything from the preset can be changed.
3. **Voice:** the character's voice from the engine you picked (skipped for
   Alexa's own voice).

To change one later, open it on the integration page and choose
**Reconfigure**. To stop it, delete it.

Holidays without a fixed date (Easter, Thanksgiving...) need their date
updated each year.

## Try it

Each holiday has a **Play now** button (`button.<name>_play_now`) on its
device. It plays the announcement right away, whatever the date.

## Character voices

Any [text-to-speech engine](voices.md) works. **ElevenLabs** has the most
convincing characters:

1. Set up the **ElevenLabs** integration in Home Assistant with your API key
   (Settings → Devices & services → Add integration).
2. On elevenlabs.io, find a voice in the **Voice Library** (search "Santa",
   "old wizard", "pirate"...) and **add it to My Voices**. Home Assistant only
   lists voices in My Voices.
3. Reload the ElevenLabs integration so it sees the new voice, then pick
   ElevenLabs and the voice in the holiday's settings.

A few short holiday messages a year fit easily in ElevenLabs' free tier, but
check whether your plan allows Voice Library voices through the API.

If the voice fails, the announcement is read in Alexa's voice instead and a
"*name* voice failed" issue appears under **Settings → System → Repairs**.

## Sound effects

- **Chime:** for Santa, put a sleigh-bells sound in your chimes folder
  (Media → My media → cruise_director → chimes) and pick it.
- **Outro:** create a folder such as `santa` next to `chimes` and `horns`, put
  a "ho ho ho" laugh in it, and pick it as the outro folder. With several
  files, one is picked at random each time.

Royalty-free clips are easy to find (Pixabay, for example). See
[Sounds](sounds.md).

## Templates

Messages can use Home Assistant templates:

```
Ho ho ho! It's {{ states('sensor.outdoor_temperature') | round }} degrees
outside, perfect weather for reindeer!
```

If a template has an error, the message is read as written and a warning is
logged.
