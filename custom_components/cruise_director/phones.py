"""Phones and tablets: announcements as Companion app notifications.

iPhone/iPad: a time-sensitive notification with the text, and the spoken clip
attached (long-press to play). Android: the Companion app speaks the text with
the device's own voice.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.util import slugify

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Phone:
    name: str
    service: str  # notify.<service>
    android: bool


def resolve(hass: HomeAssistant, device_ids: list[str]) -> list[Phone]:
    """Companion app devices → their notify actions (renaming a device in HA doesn't matter)."""
    registry = dr.async_get(hass)
    phones = []
    for device_id in device_ids:
        if not (device := registry.async_get(device_id)):
            _LOGGER.warning("Phone %s is no longer in Home Assistant", device_id)
            continue
        for entry_id in device.config_entries:
            entry = hass.config_entries.async_get_entry(entry_id)
            if entry and entry.domain == "mobile_app" and entry.data.get("device_name"):
                service = f"mobile_app_{slugify(entry.data['device_name'])}"
                android = str(entry.data.get("os_name", "")).lower() == "android"
                phones.append(Phone(device.name_by_user or device.name or service, service, android))
                break
    return phones


async def async_notify(hass: HomeAssistant, phones: list[Phone], title: str,
                       text: str | None, clip_url: str | None) -> None:
    """Send one announcement to each phone. text None = a recording (no words to show)."""
    for phone in phones:
        if not hass.services.has_service("notify", phone.service):
            _LOGGER.warning("notify.%s not found; is the Companion app still set up on %s?",
                            phone.service, phone.name)
            continue
        if phone.android:
            if text:
                data = {"message": "TTS", "data": {"tts_text": text, "media_stream": "music_stream"}}
            else:
                data = {"title": title, "message": "New voice announcement"}
        else:
            push: dict = {"interruption-level": "time-sensitive", "sound": "default"}
            data = {"title": title, "message": text or "New voice announcement. Press and hold to play.",
                    "data": {"push": push, "group": "cruise_director"}}
            if clip_url:
                data["data"]["attachment"] = {"url": clip_url}
        try:
            await hass.services.async_call("notify", phone.service, data, blocking=True)
        except Exception:  # noqa: BLE001 - one phone failing shouldn't stop the rest
            _LOGGER.exception("Notification to %s failed", phone.name)
