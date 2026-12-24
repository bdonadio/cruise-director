"""Announcement voices: speak text with any Home Assistant text-to-speech engine.

Each role (Captain, Cruise Director) can use a TTS engine and voice. With no
engine set, Echos use Alexa's own voice (plain SSML text) as before.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from homeassistant.components import tts
from homeassistant.core import HomeAssistant

from .const import ROLES

_LOGGER = logging.getLogger(__name__)

# Amazon Polly needs the language to match the voice, and doesn't list its
# voices to Home Assistant. English voices outside en-US:
ALEXA = "alexa"  # engine value meaning "Alexa's own voice"
POLLY_ENGINE = "amazon_polly"
# Suggestions for the voice dropdown (Polly doesn't report its voices).
POLLY_GENERATIVE_EN = [
    "Brian", "Amy", "Matthew", "Ruth", "Stephen", "Joanna", "Danielle", "Salli",
    "Tiffany", "Kenneth", "Nate", "Russell", "Curtis", "Olivia",
]
POLLY_LANGUAGES = {
    "Amy": "en-GB", "Arthur": "en-GB", "Brian": "en-GB", "Emma": "en-GB",
    "Geraint": "en-GB-WLS", "Niamh": "en-IE", "Aria": "en-NZ", "Ayanda": "en-ZA",
    "Curtis": "en-AU", "Nicole": "en-AU", "Olivia": "en-AU", "Russell": "en-AU",
    "Aditi": "en-IN", "Arjun": "en-IN", "Kajal": "en-IN", "Raveena": "en-IN",
    "Jasmine": "en-SG",
}


@dataclass(frozen=True)
class Speaker:
    """A one-off voice, e.g. a holiday character, instead of a role's voice."""

    key: str  # for the Repairs issue id
    name: str  # shown in the Repairs issue, e.g. "Santa: Christmas Eve"
    engine: str | None
    voice: str | None = None
    language: str | None = None


def list_engines(hass: HomeAssistant) -> list[tuple[str, str]]:
    """(engine id, label) for every TTS engine: tts.* entities and legacy platforms."""
    engines: list[tuple[str, str]] = []
    try:
        from homeassistant.components.tts.const import DATA_COMPONENT, DATA_TTS_MANAGER  # noqa: PLC0415

        for entity in hass.data[DATA_COMPONENT].entities:
            # entity.name is often just "Text to speech"; the friendly name
            # includes the integration/device, e.g. "ElevenLabs Text to speech".
            state = hass.states.get(entity.entity_id)
            name = state.attributes.get("friendly_name") if state else None
            engines.append((entity.entity_id, f"{name or entity.entity_id} ({entity.entity_id})"))
        for engine_id, provider in hass.data[DATA_TTS_MANAGER].providers.items():
            if not provider.has_entity:
                engines.append((engine_id, f"{provider.name} ({engine_id})"))
    except (ImportError, KeyError, AttributeError) as err:
        _LOGGER.debug("Could not list TTS engines: %s", err)
    return engines


def _language(hass: HomeAssistant, engine: str, voice: str | None, language: str | None) -> str | None:
    # Polly rejects any language but the voice's own, so for voices we know,
    # theirs wins over the setting (e.g. Ruth with en-GB would always fail).
    if engine == POLLY_ENGINE and voice:
        if voice in POLLY_LANGUAGES:
            return POLLY_LANGUAGES[voice]
        if voice in POLLY_GENERATIVE_EN:
            return "en-US"
        return language or "en-US"
    return language or None  # None = the engine's default


def list_voices(hass: HomeAssistant, engine: str | None, language: str | None) -> list[tuple[str, str]]:
    """(voice id, label) the engine reports; for Polly, its English generative voices."""
    if engine == POLLY_ENGINE:
        return [(v, f"{v} ({POLLY_LANGUAGES.get(v, 'en-US')})") for v in POLLY_GENERATIVE_EN]
    if not engine or engine == ALEXA or not (instance := tts.get_engine_instance(hass, engine)):
        return []
    lang = language or instance.default_language or hass.config.language
    try:
        voices = instance.async_get_supported_voices(lang) or []
    except Exception:  # noqa: BLE001 - optional nicety; free text still works
        return []
    return [(v.voice_id, v.name) for v in voices]


def role_settings(opts: dict[str, Any], role: str) -> tuple[str | None, str | None, str | None]:
    """(engine, voice, language) configured for a role; engine None = Alexa's voice."""
    if role not in ROLES:
        role = ROLES[-1]
    engine = opts.get(f"{role}_engine")
    return (None if engine in (None, "", ALEXA) else engine,
            opts.get(f"{role}_voice") or None, opts.get(f"{role}_language") or None)


async def async_speak(hass: HomeAssistant, message: str, engine: str,
                      voice: str | None, language: str | None) -> bytes:
    """Audio bytes for message. Raises on any engine error."""
    lang = _language(hass, engine, voice, language)
    media_id = tts.generate_media_source_id(
        hass, message, engine=engine, language=lang,
        options={"voice": voice} if voice else None, cache=False)
    _ext, audio = await tts.async_get_media_source_audio(hass, media_id)
    if not audio:
        raise ValueError("engine returned no audio")
    return audio
