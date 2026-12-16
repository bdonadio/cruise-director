"""Config and options flow for Cruise Director."""

from __future__ import annotations

import secrets
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .const import (
    API_PATH,
    CONF_DEFAULT_CHIME,
    CONF_ECHO_TARGETS,
    CONF_LOCAL_TARGETS,
    CONF_LOCAL_URL,
    CONF_PUBLIC_URL,
    CONF_SKILL_ID,
    CONF_TOKEN,
    CONF_TTS_ENTITY,
    DEFAULT_CHIME,
    DOMAIN,
    PUBLIC_PATH,
)
from .director import list_sounds, sound_roots

URL = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.URL))


def _schema(chimes: list[str]) -> vol.Schema:
    return vol.Schema({
        vol.Optional(CONF_ECHO_TARGETS, default=[]): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="media_player", integration="alexa_media",
                                          multiple=True)),
        vol.Optional(CONF_LOCAL_TARGETS, default=[]): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="media_player", multiple=True)),
        vol.Optional(CONF_TTS_ENTITY): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="tts")),
        vol.Required(CONF_PUBLIC_URL): URL,
        vol.Required(CONF_LOCAL_URL): URL,
        vol.Required(CONF_DEFAULT_CHIME, default=DEFAULT_CHIME): selector.SelectSelector(
            selector.SelectSelectorConfig(options=chimes, custom_value=True,
                                          mode=selector.SelectSelectorMode.DROPDOWN)),
        vol.Optional(CONF_SKILL_ID, default=""): str,
    })


async def _chimes(hass: HomeAssistant, current: str | None = None) -> list[str]:
    names = await hass.async_add_executor_job(list_sounds, sound_roots(hass), "chimes")
    return sorted({*names, DEFAULT_CHIME, *([current] if current else [])}, key=str.lower)


def _guess_urls(hass: HomeAssistant) -> dict[str, str]:
    guesses = {}
    for key, kwargs in ((CONF_PUBLIC_URL, {"allow_internal": False}),
                        (CONF_LOCAL_URL, {"allow_external": False, "allow_cloud": False})):
        try:
            guesses[key] = get_url(hass, **kwargs)
        except NoURLAvailableError:
            pass
    return guesses


def _validate(user_input: dict[str, Any]) -> dict[str, str]:
    errors = {}
    for key in (CONF_PUBLIC_URL, CONF_LOCAL_URL):
        url = user_input[key].strip().rstrip("/")
        if not url.startswith(("http://", "https://")) or "/api/" in url:
            errors[key] = "bad_url"
        user_input[key] = url
    if not user_input[CONF_PUBLIC_URL].startswith("https://"):
        errors[CONF_PUBLIC_URL] = "public_https"
    user_input[CONF_DEFAULT_CHIME] = user_input[CONF_DEFAULT_CHIME].strip() or DEFAULT_CHIME
    user_input[CONF_SKILL_ID] = user_input.get(CONF_SKILL_ID, "").strip()
    return errors


def _placeholders(token: str = "(created when you finish)") -> dict[str, str]:
    return {"public_path": f"{PUBLIC_PATH}/", "alexa_path": f"{PUBLIC_PATH}/alexa",
            "announce_path": f"{API_PATH}/announce", "token": token}


class CruiseDirectorConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(user_input)
            if not errors:
                return self.async_create_entry(
                    title="Cruise Director",
                    data={CONF_TOKEN: secrets.token_urlsafe(24)},
                    options=user_input,
                )
        suggested = user_input or _guess_urls(self.hass)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(_schema(await _chimes(self.hass)), suggested),
            errors=errors,
            description_placeholders=_placeholders(),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return CruiseDirectorOptionsFlow()


class CruiseDirectorOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(user_input)
            if not errors:
                return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _schema(await _chimes(self.hass, self.config_entry.options.get(CONF_DEFAULT_CHIME))),
                user_input or dict(self.config_entry.options)),
            errors=errors,
            description_placeholders=_placeholders(self.config_entry.data[CONF_TOKEN]),
        )
