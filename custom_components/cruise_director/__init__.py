"""Cruise Director: Disney-cruise-style announcements on Echos and local speakers."""

from __future__ import annotations

from datetime import timedelta

import voluptuous as vol

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.typing import ConfigType

from .const import API_PATH, CONF_TOKEN, DEFAULT_ROLE, DOMAIN, PUBLIC_PATH, ROLES, TARGETS
from .director import CruiseDirector
from .holidays import async_schedule
from .views import AlexaSkillView, AnnounceClipView, AnnounceTextView, PublicAudioView

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.BUTTON, Platform.SELECT, Platform.SWITCH]

ANNOUNCE_SCHEMA = vol.Schema({
    vol.Required("message"): cv.string,
    vol.Optional("chime"): cv.string,
    vol.Optional("outro"): cv.string,
    vol.Optional("targets", default="all"): vol.In(TARGETS),
    vol.Optional("role", default=DEFAULT_ROLE): vol.In(ROLES),
    vol.Optional("voice"): cv.string,
})
FLEET_SCHEMA = vol.Schema({vol.Optional("ship"): cv.string})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register HTTP views and actions once; they look up the active entry at call time."""
    for view in (PublicAudioView, AlexaSkillView, AnnounceClipView, AnnounceTextView):
        hass.http.register_view(view())

    async def announce(call: ServiceCall) -> None:
        director: CruiseDirector | None = hass.data.get(DOMAIN)
        if director is None:
            raise ServiceValidationError("Cruise Director is not set up")
        # Validate chime/message up front so errors surface in the caller,
        # then play in the background (local speakers can take a while).
        await hass.async_add_executor_job(director.resolve_chime, call.data.get("chime"))
        director.entry.async_create_background_task(
            hass,
            director.async_announce_text(call.data["message"], call.data.get("chime"),
                                         call.data["targets"], call.data.get("outro"),
                                         call.data["role"], call.data.get("voice")),
            "cruise_director_announce")

    hass.services.async_register(DOMAIN, "announce", announce, schema=ANNOUNCE_SCHEMA)

    async def fleet_report(call: ServiceCall) -> ServiceResponse:
        director: CruiseDirector | None = hass.data.get(DOMAIN)
        if director is None:
            raise ServiceValidationError("Cruise Director is not set up")
        # An empty message (switch off, or no data today) lets automations
        # append the result unconditionally.
        if not director.fleet.enabled:
            return {"enabled": False, "message": ""}
        return {"enabled": True, **await director.fleet.async_report(call.data.get("ship"))}

    hass.services.async_register(DOMAIN, "fleet_report", fleet_report, schema=FLEET_SCHEMA,
                                 supports_response=SupportsResponse.ONLY)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    director = CruiseDirector(hass, entry)
    await director.async_setup()
    hass.data[DOMAIN] = director
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def cleanup(_now) -> None:
        await hass.async_add_executor_job(director.cleanup_clips)

    entry.async_on_unload(async_track_time_interval(hass, cleanup, timedelta(minutes=1)))
    for unsub in async_schedule(hass, entry):
        entry.async_on_unload(unsub)
    if not entry.data.get("welcomed"):
        persistent_notification.async_create(
            hass,
            "Cruise Director is set up.\n\n"
            "- Sounds: upload them in **Media → My media → cruise_director → chimes / horns**"
            f" (or put them in `{director.root}/chimes/` and `horns/`)\n"
            f"- Expose **only** `{PUBLIC_PATH}/` publicly (Amazon must reach it)\n"
            f"- Alexa skill endpoint: `<public url>{PUBLIC_PATH}/alexa`\n"
            f"- iPhone Shortcut: POST to `<local url>{API_PATH}/announce`\n"
            f"- Shortcut token: `{entry.data[CONF_TOKEN]}`\n\n"
            "The token is also shown under the integration's **Configure** dialog.",
            title="Cruise Director",
            notification_id=f"{DOMAIN}_welcome",
        )
        hass.config_entries.async_update_entry(entry, data={**entry.data, "welcomed": True})
    # Added after the welcome update so that update doesn't trigger a reload.
    # Adding, editing or removing a holiday also lands here and reloads.
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data.pop(DOMAIN, None)
    return unloaded


async def _reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
