"""Config and options flow for Cruise Director."""

from __future__ import annotations

import secrets
from typing import Any

import voluptuous as vol

from homeassistant.components import tts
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
    ROLES,
)
from .director import list_sounds, sound_roots
from .voices import ALEXA, list_engines, list_voices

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

    def __init__(self) -> None:
        self._options: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        # Voices page only when there's an engine to pick; otherwise it would
        # just offer Alexa's own voice.
        has_engines = bool(list_engines(self.hass))
        if user_input is not None:
            errors = _validate(user_input)
            if not errors:
                self._options = user_input
                if has_engines:
                    return await self.async_step_voices()
                return self._create()
        suggested = user_input or _guess_urls(self.hass)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(_schema(await _chimes(self.hass)), suggested),
            errors=errors,
            description_placeholders=_placeholders(),
            last_step=not has_engines,
        )

    async def async_step_voices(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Optional second page: voices, defaulting to Alexa's own."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate_voices(self.hass, user_input)
            if not errors:
                self._options = {**self._options, **user_input}
                return self._create()
        return self.async_show_form(
            step_id="voices",
            data_schema=self.add_suggested_values_to_schema(
                _voices_schema(self.hass, user_input or {}), user_input or {}),
            errors=errors,
        )

    def _create(self) -> ConfigFlowResult:
        return self.async_create_entry(
            title="Cruise Director",
            data={CONF_TOKEN: secrets.token_urlsafe(24)},
            options=self._options,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return CruiseDirectorOptionsFlow()


def _voices_schema(hass: HomeAssistant, opts: dict[str, Any]) -> vol.Schema:
    engines = [selector.SelectOptionDict(value=ALEXA, label="Alexa's own voice")] + [
        selector.SelectOptionDict(value=e, label=label) for e, label in list_engines(hass)]
    fields: dict[Any, Any] = {}
    for role in ROLES:
        voices = list_voices(hass, opts.get(f"{role}_engine"), opts.get(f"{role}_language"))
        fields[vol.Required(f"{role}_engine", default=ALEXA)] = selector.SelectSelector(
            selector.SelectSelectorConfig(options=engines, custom_value=True,
                                          mode=selector.SelectSelectorMode.DROPDOWN))
        fields[vol.Optional(f"{role}_voice")] = selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=[selector.SelectOptionDict(value=v, label=label) for v, label in voices],
                custom_value=True, mode=selector.SelectSelectorMode.DROPDOWN))
        fields[vol.Optional(f"{role}_language")] = str
    return vol.Schema(fields)


def _validate_voices(hass: HomeAssistant, user_input: dict[str, Any]) -> dict[str, str]:
    errors = {}
    for role in ROLES:
        engine = (user_input.get(f"{role}_engine") or ALEXA).strip()
        user_input[f"{role}_engine"] = engine
        for key in (f"{role}_voice", f"{role}_language"):
            user_input[key] = (user_input.get(key) or "").strip()
        if engine != ALEXA and tts.async_resolve_engine(hass, engine) is None:
            errors[f"{role}_engine"] = "unknown_engine"
    return errors


class CruiseDirectorOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="init", menu_options=["settings", "voices", "info"])

    async def async_step_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Speakers, URLs, chime and skill ID."""
        errors: dict[str, str] = {}
        current = dict(self.config_entry.options)
        if user_input is not None:
            errors = _validate(user_input)
            if not errors:
                return self.async_create_entry(data={**current, **user_input})
        return self.async_show_form(
            step_id="settings",
            data_schema=self.add_suggested_values_to_schema(
                _schema(await _chimes(self.hass, current.get(CONF_DEFAULT_CHIME))),
                user_input or current),
            errors=errors,
        )

    async def async_step_voices(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Which voice the Captain and the Cruise Director use."""
        errors: dict[str, str] = {}
        current = dict(self.config_entry.options)
        if user_input is not None:
            errors = _validate_voices(self.hass, user_input)
            if not errors:
                return self.async_create_entry(data={**current, **user_input})
        return self.async_show_form(
            step_id="voices",
            data_schema=self.add_suggested_values_to_schema(
                _voices_schema(self.hass, current), user_input or current),
            errors=errors,
        )

    async def async_step_info(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Read-only: Shortcut URL and token, Alexa skill endpoint."""
        if user_input is not None:
            # Unchanged options: Home Assistant doesn't reload the entry.
            return self.async_create_entry(data=dict(self.config_entry.options))
        return self.async_show_form(
            step_id="info",
            data_schema=vol.Schema({}),
            description_placeholders=_placeholders(self.config_entry.data[CONF_TOKEN]),
        )
