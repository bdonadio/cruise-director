"""Fleet report on/off switch."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .director import CruiseDirector


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([FleetReportSwitch(hass.data[DOMAIN], entry)])


class FleetReportSwitch(SwitchEntity, RestoreEntity):
    """Whether cruise_director.fleet_report returns a ship update (off by default)."""

    _attr_has_entity_name = True
    _attr_translation_key = "fleet_report"

    def __init__(self, director: CruiseDirector, entry: ConfigEntry) -> None:
        self._fleet = director.fleet
        self._attr_unique_id = f"{entry.entry_id}_fleet_report"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Cruise Director",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self._fleet.enabled = last.state == STATE_ON

    @property
    def is_on(self) -> bool:
        return self._fleet.enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._fleet.enabled = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._fleet.enabled = False
        self.async_write_ha_state()
