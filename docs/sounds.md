# Sounds: chimes and horns

**No audio is included.** You add your own:

| Folder | What it's for |
|---|---|
| `chimes` | Played before every announcement. Pick the default in **Configure**. |
| `horns` | Outro pool for the noon update; one is picked at random each time. |

## Uploading (works on every install, no add-ons)

1. Sidebar → **Media** → **My media** → open **cruise_director**. The
   integration creates it, with `chimes` and `horns` inside, on first start.
2. Open **chimes** (or **horns**) → **Upload** (top right) → choose your files.
   Works from a phone or a computer.
3. For a new chime, go to **Settings → Devices & services → Cruise Director →
   Configure → Speakers & connection** and pick it in **Default chime**.

New horns are picked up immediately; no restart or reload needed.

> **Docker (Home Assistant Container) users:** HA's Media folder is `/media`
> inside the container. Mount a host folder there (e.g. `- ./media:/media`), or
> anything uploaded through the Media panel is lost when the container is
> recreated. Alternatively, use the config folder (below), which is already
> persistent.

### Alternative: the config folder

The integration also reads `config/cruise_director/chimes/` and
`config/cruise_director/horns/`. Copy files there with the **Samba share**,
**Studio Code Server** or **File editor** add-ons, SSH, or your Docker host's
filesystem. If the same name exists in both places, the config folder wins.

## Names

- The **sound name** is the filename without its extension:
  `Shipboard Announcement.mp3` → `Shipboard Announcement`. Spaces are fine.
- Any format ffmpeg reads: MP3, M4A, WAV, etc.
- Keep chimes short (2–5 seconds). Horns are typically 5–20 seconds.
- `default` is a three-note chime the integration generates if missing.

## Your own outro pools

Any folder next to `chimes` and `horns` works as an outro pool, e.g. create
`fanfares`, upload sounds, and use `outro: fanfares` on
`cruise_director.announce`.

## Where to find cruise-style sounds

- **Disney Cruise Line horn tunes:** [DisneyCruiseLineBlog.com](https://disneycruiselineblog.com)
  has posted free ringtone recordings of the ships' horns ("When You Wish Upon a
  Star", "Do You Want to Build a Snowman?", the Star Wars Day at Sea horn and
  more). Search the site for "ringtone". These are recordings of copyrighted
  music made aboard the ships: fine for your own home, but **don't redistribute
  them**, including in forks of this repo.
- **Generic chimes and ship horns:** free sound-effect sites such as
  [freesound.org](https://freesound.org). Check each file's license.
- **Record your own** with the iPhone Voice Memos app, then upload the `.m4a`.

## Format (automatic)

Alexa plays only MP3 at 48 kbps and 16/22.05/24 kHz. Every chime and outro is
converted to that the first time it's used, cached in
`config/cruise_director/.alexa/`, and rebuilt when you replace the source file.
Embedded album art and tags are stripped, because Alexa rejects MP3s that contain
a cover image, which is common in ringtone downloads.

Total audio per Alexa response must be under 240 seconds. That matters only for
very long recordings plus long outros.
