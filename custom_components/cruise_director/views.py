"""HTTP endpoints.

Public (expose only PUBLIC_PATH to the internet; Amazon must reach it):
  GET  /api/cruise_director/public/clips/<id>.mp3     built voice clips (random ids, auto-deleted)
  GET  /api/cruise_director/public/sounds/<name>.mp3  Alexa-spec chimes / outros
  POST /api/cruise_director/public/alexa              Alexa skill (Amazon-signed requests only)

Private (iPhone Shortcut; integration token or a Home Assistant access token):
  POST /api/cruise_director/announce        raw audio body ?chime=&targets=
  POST /api/cruise_director/announce/text   JSON {message, chime, targets, outro} or plain text
"""

from __future__ import annotations

import json
import logging
import secrets
from http import HTTPStatus

from aiohttp import web

from homeassistant.components.http import KEY_AUTHENTICATED, HomeAssistantView
from homeassistant.components.http.ban import process_wrong_login
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import KEY_HASS

from . import alexa_skill
from .const import API_PATH, CONF_SKILL_ID, CONF_TOKEN, DOMAIN, PUBLIC_PATH, TARGETS
from .director import CruiseDirector

_LOGGER = logging.getLogger(__name__)


def _director(hass: HomeAssistant) -> CruiseDirector | None:
    return hass.data.get(DOMAIN)


class PublicAudioView(HomeAssistantView):
    url = PUBLIC_PATH + "/{kind}/{filename}"
    name = "api:cruise_director:public_audio"
    requires_auth = False

    async def get(self, request: web.Request, kind: str, filename: str) -> web.StreamResponse:
        director = _director(request.app[KEY_HASS])
        path = director and await director.hass.async_add_executor_job(
            director.public_file, kind, filename)
        if not path:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        return web.FileResponse(path, headers={"Content-Type": "audio/mpeg",
                                               "Cache-Control": "no-store"})


class AlexaSkillView(HomeAssistantView):
    url = PUBLIC_PATH + "/alexa"
    name = "api:cruise_director:alexa"
    requires_auth = False

    async def post(self, request: web.Request) -> web.Response:
        hass = request.app[KEY_HASS]
        director = _director(hass)
        if director is None:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        body = await request.content.read(64 * 1024 + 1)
        if not body or len(body) > 64 * 1024:
            return web.Response(status=HTTPStatus.BAD_REQUEST)
        try:
            req = await hass.async_add_executor_job(
                alexa_skill.verify_request, request.headers, body,
                director.opts.get(CONF_SKILL_ID, "").strip())
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Rejected Alexa request: %s", err)
            return web.Response(status=HTTPStatus.BAD_REQUEST)

        def announce(message: str) -> None:
            director.entry.async_create_background_task(
                hass, director.async_announce_text(message), "cruise_director_alexa")

        try:
            return self.json(alexa_skill.handle(req, announce))
        except Exception:
            _LOGGER.exception("Alexa skill handler failed")
            return self.json({"version": "1.0", "response": {
                "outputSpeech": {"type": "PlainText", "text": "Sorry, the announcement failed."},
                "shouldEndSession": True}})


class _PrivateView(HomeAssistantView):
    requires_auth = False  # checked below: integration token OR a Home Assistant token

    async def _authorize(self, request: web.Request) -> CruiseDirector | web.Response:
        director = _director(request.app[KEY_HASS])
        if director is None:
            return web.Response(status=HTTPStatus.SERVICE_UNAVAILABLE)
        if request.get(KEY_AUTHENTICATED):
            return director
        supplied = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if supplied and secrets.compare_digest(supplied, director.entry.data[CONF_TOKEN]):
            return director
        await process_wrong_login(request)
        return self.json({"ok": False, "error": "bad token"}, HTTPStatus.UNAUTHORIZED)


class AnnounceClipView(_PrivateView):
    url = API_PATH + "/announce"
    name = "api:cruise_director:announce"

    async def post(self, request: web.Request) -> web.Response:
        director = await self._authorize(request)
        if isinstance(director, web.Response):
            return director
        targets = request.query.get("targets", "all")
        if targets not in TARGETS:
            return self.json({"ok": False, "error": "targets must be " + "|".join(TARGETS)}, 400)
        body = await request.read()
        if not body:
            return self.json({"ok": False, "error": "empty body"}, 400)
        try:
            clip_id = await director.build_clip(body, request.query.get("chime"))
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Could not process recording: %s", err)
            return self.json({"ok": False, "error": "could not process audio"}, 422)
        director.entry.async_create_background_task(
            director.hass, director.async_play_clip(clip_id, targets), "cruise_director_clip")
        return self.json({"ok": True, "targets": targets})


class AnnounceTextView(_PrivateView):
    url = API_PATH + "/announce/text"
    name = "api:cruise_director:announce_text"

    async def post(self, request: web.Request) -> web.Response:
        director = await self._authorize(request)
        if isinstance(director, web.Response):
            return director
        raw = (await request.content.read(16 * 1024)).decode("utf-8", "replace")
        try:
            data = json.loads(raw) if raw.lstrip().startswith("{") else {"message": raw}
        except json.JSONDecodeError:
            data = {"message": raw}
        q = request.query
        message = str(data.get("message", "")).strip()
        targets = data.get("targets") or q.get("targets", "all")
        if not message or targets not in TARGETS:
            return self.json({"ok": False, "error": "need message; targets " + "|".join(TARGETS)}, 400)
        director.entry.async_create_background_task(
            director.hass,
            director.async_announce_text(message, data.get("chime") or q.get("chime"),
                                         targets, data.get("outro") or q.get("outro")),
            "cruise_director_text")
        return self.json({"ok": True})

