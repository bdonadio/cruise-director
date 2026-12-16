# Sounds: chimes and horns

**No audio is included.** Bring your own files and put them in Home Assistant's
config folder:

```
config/cruise_director/
├── chimes/   chimes played before every announcement
└── horns/    sounds picked at random for the noon update (outro)
```

Ways to get files there: the **File editor** or **Studio Code Server** add-ons,
the **Samba share** add-on (`\\homeassistant\config`), SSH/SCP, or your Docker
host's filesystem.

## Chimes

- Any audio format ffmpeg can read (MP3, M4A, WAV…). Keep it short, 2–5 seconds.
- The **chime name** is the filename without extension, e.g.
  `chimes/Shipboard-Announcement.mp3` → `Shipboard-Announcement`.
- Names may use letters, digits, `-` and `_` only (no spaces).
- Set the default under **Configure → Default chime**. Pick a different one per
  announcement with `chime:` on the action or `?chime=` on the Shortcut URL.
- `default` is a three-note chime the integration generates if it's missing.

## Horns / outros

- Drop any number of files in `horns/`. Any filename works, including spaces.
- Each announcement with `outro: horns` picks one at random. Add or remove
  files any time; no restart needed.
- **Any folder** under `config/cruise_director/` works as an outro pool, e.g.
  `fanfares/` → `outro: fanfares`.

### Where to find cruise-style sounds

- Search for "cruise ship announcement chime" or "ship horn" on free sound-effect
  sites like freesound.org (check each file's license).
- Disney Cruise Line fans share the ships' horn tunes ("When You Wish Upon a
  Star", "A Pirate's Life for Me", "Be Our Guest"…) as ringtone downloads. These
  are recordings of copyrighted music, fine for your own home but **don't
  redistribute them**, including in forks of this repo.
- Or record your own.

## Format (automatic)

Alexa plays only MP3 at 48 kbps and 16/22.05/24 kHz. Every chime and outro is
converted to that the first time it's used, cached in `config/cruise_director/.alexa/`,
and rebuilt when you replace the source file. Embedded album art and tags are
stripped, because Alexa rejects MP3s containing a cover image.

Total audio per Alexa response must be under 240 seconds. That matters only for
very long recordings plus long outros.
