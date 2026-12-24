"""A "Play now" button for each holiday announcement, to try it out."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .holidays import SUBENTRY_HOLIDAY, async_play


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    for subentry in entry.subentries.values():
        if subentry.subentry_type == SUBENTRY_HOLIDAY:
            async_add_entities([HolidayPlayButton(subentry)],
                               config_subentry_id=subentry.subentry_id)


class HolidayPlayButton(ButtonEntity):
    """Plays the holiday announcement now on every speaker, whatever the date."""

    _attr_has_entity_name = True
    _attr_translation_key = "play_holiday"

    def __init__(self, subentry: ConfigSubentry) -> None:
        self._subentry = subentry
        self._attr_unique_id = f"{subentry.subentry_id}_play"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, subentry.subentry_id)},
            name=subentry.title,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_press(self) -> None:
        await async_play(self.hass, self._subentry)
