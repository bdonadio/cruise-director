"""Announcement engine: audio conversion, clip building and playback."""

from __future__ import annotations

import asyncio
import logging
import random
import re
import secrets
import tempfile
import time
from pathlib import Path
from typing import Any

from homeassistant.components.ffmpeg import get_ffmpeg_manager
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from .const import (
    CLIP_TTL,
    CONF_DEFAULT_CHIME,
    CONF_ECHO_TARGETS,
    CONF_LOCAL_TARGETS,
    CONF_PHONE_TARGETS,
    CONF_LOCAL_URL,
    CONF_PUBLIC_URL,
    CONF_TTS_ENTITY,
    DEFAULT_CHIME,
    DOMAIN,
    DEFAULT_ROLE,
    MAX_SECONDS,
    MAX_TEXT,
    MAX_TTS_SECONDS,
    PUBLIC_PATH,
)
from .fleet import FleetReporter
from .phones import async_notify, resolve
from .voices import ALEXA, Speaker, async_speak, role_settings

_LOGGER = logging.getLogger(__name__)

NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
ALEXA_FMT = ["-ac", "1", "-ar", "24000", "-codec:a", "libmp3lame", "-b:a", "48k"]
# Drop cover art and tags: Alexa refuses MP3s with an embedded picture.
STRIP = ["-map_metadata", "-1", "-id3v2_version", "0"]


def _describe_error(err: Exception) -> str:
    """Readable one-liner; HA errors often stringify as a bare translation key."""
    text = str(err) or type(err).__name__
    if isinstance(err, HomeAssistantError) and err.translation_key and text == err.translation_key:
        text = err.translation_key.replace("_", " ")
        if err.translation_placeholders:
            text += " (" + ", ".join(f"{k}: {v}" for k, v in err.translation_placeholders.items()) + ")"
    return text[:300].replace("<", "(").replace(">", ")")


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", name)[:48]


def _valid_name(name: str | None) -> bool:
    """Sound/folder names come from users and filenames: allow spaces etc., never paths."""
    return bool(name) and len(name) <= 100 and not name.startswith(".") and not any(
        c in name for c in "/\\\0")


def sound_roots(hass: HomeAssistant) -> list[Path]:
    """Folders holding chimes/ and outro folders: the config folder, then Media."""
    roots = [Path(hass.config.path(DOMAIN))]
    if media := hass.config.media_dirs.get("local"):
        roots.append(Path(media) / DOMAIN)
    return roots


def list_folders(roots: list[Path]) -> list[str]:
    """Outro folders (every sound folder except chimes)."""
    names = set()
    for root in roots:
        if root.is_dir():
            names.update(p.name for p in root.iterdir()
                         if p.is_dir() and not p.name.startswith(".") and p.name != "chimes")
    return sorted(names, key=str.lower)


def list_sounds(roots: list[Path], folder: str) -> list[str]:
    """Sorted, de-duplicated sound names (filename without extension) in a folder."""
    names = set()
    for root in roots:
        d = root / folder
        if d.is_dir():
            names.update(p.stem for p in d.iterdir() if p.is_file() and not p.name.startswith("."))
    return sorted(names, key=str.lower)


class CruiseDirector:
    """Builds announcements and plays them on Echos and local speakers."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.roots = sound_roots(hass)
        self.root = self.roots[0]  # config/cruise_director: generated files live here
        self.chimes = self.root / "chimes"
        self.cache = self.root / ".alexa"  # Alexa-spec copies of chimes/outros
        self.clips = self.root / ".clips"
        ffmpeg = get_ffmpeg_manager(hass).binary
        self.ffmpeg = ffmpeg
        self.ffprobe = str(Path(ffmpeg).with_name("ffprobe"))
        self._lock = asyncio.Lock()
        self.fleet = FleetReporter(hass)

    # ---- options -------------------------------------------------------

    @property
    def opts(self) -> dict[str, Any]:
        return self.entry.options

    def _url(self, base_key: str, kind: str, filename: str) -> str:
        base = (self.opts.get(base_key) or "").rstrip("/")
        return f"{base}{PUBLIC_PATH}/{kind}/{filename}"

    # ---- files ---------------------------------------------------------

    async def async_setup(self) -> None:
        await self.hass.async_add_executor_job(self._make_dirs)
        if await self.hass.async_add_executor_job(self._find, "chimes", DEFAULT_CHIME) is None:
            await self._synth_default_chime()

    def _make_dirs(self) -> None:
        for d in (self.cache, self.clips):
            d.mkdir(parents=True, exist_ok=True)
        for root in self.roots:
            for sub in ("chimes", "horns"):
                try:
                    (root / sub).mkdir(parents=True, exist_ok=True)
                except OSError as err:  # e.g. read-only media folder
                    _LOGGER.warning("Could not create %s: %s", root / sub, err)

    def _files(self, folder: str) -> list[Path]:
        if not _valid_name(folder):
            return []
        return [p for root in self.roots if (root / folder).is_dir()
                for p in (root / folder).iterdir()
                if p.is_file() and not p.name.startswith(".")]

    def _find(self, folder: str, name: str) -> Path | None:
        if not _valid_name(name):
            return None
        return next((p for p in self._files(folder) if p.stem == name), None)

    def _pick(self, folder: str) -> Path | None:
        files = self._files(folder)
        return random.choice(files) if files else None

    def resolve_chime(self, name: str | None) -> Path:
        for candidate in (name, self.opts.get(CONF_DEFAULT_CHIME), DEFAULT_CHIME):
            if candidate and (path := self._find("chimes", candidate)):
                return path
        raise HomeAssistantError("No chime found in cruise_director/chimes")

    def cleanup_clips(self) -> None:
        cutoff = time.time() - CLIP_TTL
        for clip in self.clips.glob("*.mp3"):
            try:
                if clip.stat().st_mtime < cutoff:
                    clip.unlink()
            except FileNotFoundError:
                pass

    def public_file(self, kind: str, filename: str) -> Path | None:
        """Path for a public audio URL, or None. Only generated files are served."""
        folder = {"clips": self.clips, "sounds": self.cache}.get(kind)
        if folder is None or not filename.endswith(".mp3") or not NAME_RE.match(filename[:-4]):
            return None
        path = folder / filename
        return path if path.is_file() else None

    # ---- ffmpeg --------------------------------------------------------

    async def _run(self, *args: str) -> str:
        proc = await asyncio.create_subprocess_exec(
            *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        try:
            out, err = await asyncio.wait_for(proc.communicate(), 60)
        except TimeoutError:
            proc.kill()
            raise HomeAssistantError(f"{Path(args[0]).name} timed out") from None
        if proc.returncode:
            raise HomeAssistantError(f"{Path(args[0]).name} failed: {err.decode(errors='replace')[-300:]}")
        return out.decode()

    async def _duration(self, path: Path) -> float:
        out = await self._run(self.ffprobe, "-v", "error", "-show_entries", "format=duration",
                              "-of", "csv=p=0", str(path))
        return float(out.strip() or 0)

    async def _synth_default_chime(self) -> None:
        notes = [(1046.5, 0.0), (830.6, 0.45), (659.3, 0.9)]  # C6, G#5, E5
        expr = "+".join(
            f"0.3*sin(2*PI*{f}*(t-{d}))*exp(-3.5*(t-{d}))*gte(t,{d})" for f, d in notes
        )
        await self._run(self.ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-f", "lavfi",
                        "-i", f"aevalsrc='{expr}':s=24000:d=2.4", *ALEXA_FMT,
                        str(self.chimes / f"{DEFAULT_CHIME}.mp3"))
        _LOGGER.info("Generated default chime")

    async def alexa_copy(self, src: Path, prefix: str) -> tuple[str, float]:
        """Alexa-spec copy of a sound file (cached by mtime). Returns (filename, seconds)."""
        out = self.cache / f"{prefix}-{_safe(src.stem)}.mp3"

        def stale() -> bool:
            return not out.exists() or out.stat().st_mtime < src.stat().st_mtime

        if await self.hass.async_add_executor_job(stale):
            await self._run(self.ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-i", str(src),
                            "-map", "0:a:0", "-vn", *STRIP, *ALEXA_FMT, str(out))
        return out.name, await self._duration(out)

    async def build_clip(self, recording: bytes, chime_name: str | None,
                         max_seconds: int = MAX_SECONDS) -> str:
        """chime + 0.3s gap + trimmed/normalized recording -> Alexa-spec clip. Returns clip id."""
        chime = await self.hass.async_add_executor_job(self.resolve_chime, chime_name)
        clip_id = secrets.token_urlsafe(24)
        out = self.clips / f"{clip_id}.mp3"
        fmt = "aresample=24000,aformat=sample_fmts=fltp:channel_layouts=mono"
        trim = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.1"
        graph = (
            f"[0:a]{fmt}[c];"
            f"anullsrc=r=24000:cl=mono,atrim=duration=0.3[g];"
            f"[1:a]{fmt},highpass=f=80,{trim},areverse,{trim},areverse,"
            f"atrim=duration={max_seconds},loudnorm=I=-16:TP=-1.5[v];"
            f"[c][g][v]concat=n=3:v=0:a=1,alimiter=limit=0.95[out]"
        )

        def write_tmp() -> str:
            with tempfile.NamedTemporaryFile(dir=self.clips, suffix=".upload", delete=False) as tmp:
                tmp.write(recording)
                return tmp.name

        tmp = await self.hass.async_add_executor_job(write_tmp)
        try:
            await self._run(self.ffmpeg, "-nostdin", "-loglevel", "error", "-y",
                            "-i", str(chime), "-i", tmp, "-filter_complex", graph,
                            "-map", "[out]", *STRIP, *ALEXA_FMT, str(out))
        finally:
            await self.hass.async_add_executor_job(Path(tmp).unlink)
        return clip_id

    # ---- playback ------------------------------------------------------

    def _targets(self, which: str) -> tuple[list[str], list[str], list[str]]:
        echos = self.opts.get(CONF_ECHO_TARGETS, []) if which in ("all", "speakers", "echos") else []
        local = self.opts.get(CONF_LOCAL_TARGETS, []) if which in ("all", "speakers", "local") else []
        phones = self.opts.get(CONF_PHONE_TARGETS, []) if which in ("all", "phones") else []
        return list(echos), list(local), list(phones)

    async def _notify_phones(self, phones: list[str], title: str, text: str | None,
                             clip_name: str | None) -> None:
        if not phones:
            return
        clip_url = self._url(CONF_PUBLIC_URL, "clips", clip_name) if clip_name else None
        await async_notify(self.hass, resolve(self.hass, phones), title, text, clip_url)

    async def _echo_say(self, echos: list[str], ssml: str) -> None:
        if not echos:
            return
        if not self.hass.services.has_service("notify", "alexa_media"):
            _LOGGER.warning("notify.alexa_media not available; is Alexa Media Player set up?")
            return
        try:
            await self.hass.services.async_call(
                "notify", "alexa_media",
                {"target": echos, "message": ssml, "data": {"type": "tts"}},
                blocking=True,
            )
        except Exception:  # noqa: BLE001 - one failing speaker set shouldn't stop the rest
            _LOGGER.exception("Echo announcement failed")

    async def _local_play(self, local: list[str], url: str) -> None:
        try:
            await self.hass.services.async_call(
                "media_player", "play_media",
                {"entity_id": local, "media_content_id": url,
                 "media_content_type": "music", "announce": True},
                blocking=True,
            )
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Local speaker playback failed")

    async def _local_tts(self, local: list[str], message: str) -> None:
        try:
            if tts_entity := self.opts.get(CONF_TTS_ENTITY):
                await self.hass.services.async_call(
                    "tts", "speak",
                    {"entity_id": tts_entity, "media_player_entity_id": local, "message": message},
                    blocking=True,
                )
            elif self.hass.services.has_service("tts", "google_translate_say"):
                await self.hass.services.async_call(
                    "tts", "google_translate_say", {"entity_id": local, "message": message},
                    blocking=True,
                )
            else:
                _LOGGER.warning("No TTS configured for local speakers; skipping spoken text")
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Local TTS failed")

    async def _play_spoken(self, clip_id: str, echos: list[str], local: list[str],
                           outro: str | None) -> None:
        """A chime+speech clip, then the optional outro."""
        name = f"{clip_id}.mp3"
        outro_file = None
        if outro and (src := await self.hass.async_add_executor_job(self._pick, outro)):
            outro_file, _ = await self.alexa_copy(src, outro)
        ssml = f"<audio src='{self._url(CONF_PUBLIC_URL, 'clips', name)}'/>"
        if outro_file:
            ssml += f" <audio src='{self._url(CONF_PUBLIC_URL, 'sounds', outro_file)}'/>"

        async def local_sequence() -> None:
            await self._local_play(local, self._url(CONF_LOCAL_URL, "clips", name))
            if outro_file:
                await asyncio.sleep(await self._duration(self.clips / name) + 0.5)
                await self._local_play(local, self._url(CONF_LOCAL_URL, "sounds", outro_file))

        async with self._lock:
            await asyncio.gather(
                self._echo_say(echos, ssml),
                local_sequence() if local else asyncio.sleep(0),
            )

    async def async_play_clip(self, clip_id: str, targets: str = "all") -> None:
        echos, local, phones = self._targets(targets)
        name = f"{clip_id}.mp3"
        async with self._lock:
            await asyncio.gather(
                self._echo_say(echos, f"<audio src='{self._url(CONF_PUBLIC_URL, 'clips', name)}'/>"),
                self._local_play(local, self._url(CONF_LOCAL_URL, "clips", name)) if local else asyncio.sleep(0),
                self._notify_phones(phones, "Cruise Director", None, name),
            )
        _LOGGER.info("Played clip %s (targets=%s)", clip_id, targets)

    async def _spoken_clip(self, message: str, chime: str | None, role: str,
                           voice: str | None, speaker: Speaker | None = None) -> str | None:
        """Chime + TTS speech as one clip, if the role uses a TTS engine. None = use Alexa's voice.

        speaker (a holiday character) replaces the role's engine and voice.
        """
        if speaker:
            engine = None if speaker.engine in (None, "", ALEXA) else speaker.engine
            role_voice, language = speaker.voice, speaker.language
            issue_id, label = f"voice_failed_{speaker.key}", speaker.name
        else:
            engine, role_voice, language = role_settings(self.opts, role)
            issue_id = f"voice_failed_{role}"
            label = "Captain" if role == "captain" else "Cruise Director"
        if not engine:
            return None
        try:
            audio = await async_speak(self.hass, message, engine, voice or role_voice, language)
        except Exception as err:  # noqa: BLE001 - fall back rather than stay silent
            _LOGGER.warning("Speaking with %s (voice %s) failed, using Alexa's voice: %s",
                            engine, voice or role_voice, err)
            # Shows under Settings → Repairs until the voice works again.
            ir.async_create_issue(
                self.hass, DOMAIN, issue_id, is_fixable=False, is_persistent=False,
                severity=ir.IssueSeverity.WARNING, translation_key="voice_failed",
                translation_placeholders={
                    "role": label,
                    "engine": engine, "voice": voice or role_voice or "default",
                    "error": _describe_error(err),
                    "time": dt_util.now().strftime("%Y-%m-%d %H:%M"),
                })
            return None
        ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        try:
            return await self.build_clip(audio, chime, MAX_TTS_SECONDS)
        except HomeAssistantError as err:
            _LOGGER.warning("Could not convert %s audio, using Alexa's voice: %s", engine, err)
            return None

    async def async_announce_text(self, message: str, chime: str | None = None,
                                  targets: str = "all", outro: str | None = None,
                                  role: str = DEFAULT_ROLE, voice: str | None = None,
                                  speaker: Speaker | None = None) -> None:
        message = " ".join(message.split())[:MAX_TEXT]
        if not message:
            raise HomeAssistantError("Empty announcement")
        echos, local, phones = self._targets(targets)
        title = speaker.name if speaker else ("Captain" if role == "captain" else "Cruise Director")
        if clip_id := await self._spoken_clip(message, chime, role, voice, speaker):
            await asyncio.gather(self._play_spoken(clip_id, echos, local, outro),
                                 self._notify_phones(phones, title, message, f"{clip_id}.mp3"))
            _LOGGER.info("Announced as %s (clip %s, outro=%s, targets=%s): %s",
                         role, clip_id, outro, targets, message)
            return
        chime_path = await self.hass.async_add_executor_job(self.resolve_chime, chime)
        chime_file, chime_secs = await self.alexa_copy(chime_path, "chime")
        outro_file = None
        if outro and (src := await self.hass.async_add_executor_job(self._pick, outro)):
            outro_file, _ = await self.alexa_copy(src, outro)

        safe = message.replace("&", " and ").replace("<", " ").replace(">", " ")
        ssml = f"<audio src='{self._url(CONF_PUBLIC_URL, 'sounds', chime_file)}'/> {safe}"
        if outro_file:
            ssml += f" <audio src='{self._url(CONF_PUBLIC_URL, 'sounds', outro_file)}'/>"

        async def local_sequence() -> None:
            await self._local_play(local, self._url(CONF_LOCAL_URL, "sounds", chime_file))
            await asyncio.sleep(chime_secs + 0.3)
            await self._local_tts(local, message)
            if outro_file:
                # No end-of-speech event in announce mode; estimate ~2.6 words/sec
                await asyncio.sleep(round(len(message.split()) / 2.6) + 2)
                await self._local_play(local, self._url(CONF_LOCAL_URL, "sounds", outro_file))

        async with self._lock:
            await asyncio.gather(
                self._echo_say(echos, ssml),
                local_sequence() if local else asyncio.sleep(0),
                self._notify_phones(phones, title, message, None),
            )
        _LOGGER.info("Announced (chime=%s outro=%s targets=%s): %s",
                     chime_file, outro_file, targets, message)
