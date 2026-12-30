"""Which ship the fleet report follows: one ship every day, or a random one."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN, FLEET_RANDOM, FLEET_SHIPS
from .director import CruiseDirector


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([FleetShipSelect(hass.data[DOMAIN], entry)])


class FleetShipSelect(SelectEntity, RestoreEntity):
    """The ship cruise_director.fleet_report describes when no ship is given."""

    _attr_has_entity_name = True
    _attr_translation_key = "fleet_ship"
    _attr_options = [FLEET_RANDOM, *FLEET_SHIPS]

    def __init__(self, director: CruiseDirector, entry: ConfigEntry) -> None:
        self._fleet = director.fleet
        self._attr_unique_id = f"{entry.entry_id}_fleet_ship"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Cruise Director",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None and last.state in FLEET_SHIPS:
            self._fleet.ship = last.state

    @property
    def current_option(self) -> str:
        return self._fleet.ship or FLEET_RANDOM

    async def async_select_option(self, option: str) -> None:
        self._fleet.ship = None if option == FLEET_RANDOM else option
        self.async_write_ha_state()
