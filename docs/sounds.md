# Sounds: chimes and horns

No audio files are included in this repo. Bring your own.

```
data/
├── chimes/          # announcement chimes; filename stem = chime name
├── horns/           # noon outro pool; one picked at random each time
├── chimes-alexa/    # generated: Alexa-spec copies (safe to delete)
└── clips/           # generated: built announcements, auto-deleted after 15 min
```

## Chimes

- Put any audio file ffmpeg can read in `data/chimes/`, e.g.
  `data/chimes/Shipboard-Announcement-DCL.mp3`.
- Set `DEFAULT_CHIME=Shipboard-Announcement-DCL` (filename without extension) in
  `.env`, or pick per request with `?chime=<name>`.
- Names may contain only letters, digits, `-` and `_`.
- If nothing else exists, a three-note `default.mp3` is synthesized on first start.
- Keep chimes short (2–5 s).

## Horns (noon announcement)

- Put the files in `data/horns/`. Any filename works, including spaces.
- Each noon run picks one at random. Add or remove files any time; no restart
  is needed.
- The Disney Cruise Line horn tunes ("When You Wish Upon a Star", "A Pirate's
  Life for Me", "Be Our Guest"…) are available as a free ringtone collection
  from DisneyCruiseLineBlog.com.
- Any folder under `data/` works as an outro pool: `{"outro": "<folder>"}` on
  `/announce/text`.

## Format conversion (automatic)

Alexa only plays MP3s that are **48 kbps, 16/22.05/24 kHz**, ≤240 s total per
response, from trusted HTTPS. The container converts every chime and horn to
24 kHz mono 48 kbps the first time it's used. It caches the result in
`chimes-alexa/` and rebuilds when the source file is newer.

Conversion strips **embedded album art and ID3 tags**. Ringtone MP3s often
carry a cover image, and Alexa refuses to play an MP3 that contains one (the
Echo says the file couldn't be found or played), while Sonos ignores it.
