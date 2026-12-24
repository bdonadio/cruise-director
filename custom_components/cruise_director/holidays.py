"""Holiday announcements: a character (Santa...) speaks at a set time on a set day each year.

Each holiday is a config subentry of the Cruise Director entry, added from the
integration page. Data keys are the CONF_* constants below.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import TemplateError
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.template import Template
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .voices import Speaker

_LOGGER = logging.getLogger(__name__)

SUBENTRY_HOLIDAY = "holiday"

CONF_PRESET = "preset"
CONF_MONTH = "month"
CONF_DAY = "day"
CONF_TIME = "time"
CONF_MESSAGE = "message"
CONF_CHIME = "chime"
CONF_OUTRO = "outro"
CONF_PHONES = "phones"
CONF_ENGINE = "engine"
CONF_VOICE = "voice"
CONF_LANGUAGE = "language"

BLANK = "blank"
# Starting points; everything is editable. Fixed dates only: holidays that
# move (Easter, Thanksgiving) start blank and need their date set each year.
PRESETS: dict[str, dict[str, Any]] = {
    "christmas_eve": {
        "title": "Santa: Christmas Eve", CONF_MONTH: "12", CONF_DAY: 24, CONF_TIME: "20:00:00",
        CONF_MESSAGE: "Ho ho ho! This is Santa, calling from my sleigh. The reindeer are fed "
                      "and we're heading your way. Time for all good boys and girls to get to "
                      "bed. I can only stop at houses where everyone's asleep!",
    },
    "christmas_eve_midday": {
        "title": "Santa: Christmas Eve midday", CONF_MONTH: "12", CONF_DAY: 24,
        CONF_TIME: "12:01:00",
        CONF_MESSAGE: "Ho ho ho! Santa here, checking in from the North Pole. It's Christmas "
                      "Eve, and the elves are loading the very last presents onto my sleigh "
                      "right now. I checked my list twice, and you've all been very good this "
                      "year! Rudolph's nose is glowing bright, and the reindeer are stretching "
                      "their legs for the big trip. Just a few more hours until takeoff! Be "
                      "extra good today, and I'll see you tonight. Well, you won't see me. "
                      "You'll be fast asleep!",
    },
    "christmas_morning": {
        "title": "Santa: Christmas morning", CONF_MONTH: "12", CONF_DAY: 25, CONF_TIME: "07:00:00",
        CONF_MESSAGE: "Ho ho ho! Merry Christmas! Santa here. I made it down your chimney last "
                      "night, and I think you'll find something under the tree. Thank you for "
                      "the cookies!",
    },
    "new_years_eve": {
        "title": "Father Time: New Year's Eve", CONF_MONTH: "12", CONF_DAY: 31,
        CONF_TIME: "23:59:00",
        CONF_MESSAGE: "Good evening, everyone. Father Time here. The old year has just one "
                      "minute left, so find someone you love and get ready to count down. "
                      "Happy New Year!",
    },
    "valentines": {
        "title": "Cupid: Valentine's Day", CONF_MONTH: "2", CONF_DAY: 14, CONF_TIME: "08:00:00",
        CONF_MESSAGE: "Hello, lovebirds! It's Cupid. My arrows have been very busy this "
                      "morning. Happy Valentine's Day, and don't forget to tell someone how "
                      "much they mean to you.",
    },
    "st_patricks": {
        "title": "Leprechaun: St. Patrick's Day", CONF_MONTH: "3", CONF_DAY: 17,
        CONF_TIME: "08:00:00",
        CONF_MESSAGE: "Top of the morning to you! A wee leprechaun here. I've hidden a bit of "
                      "luck around this house, so keep your eyes open. And anyone not wearing "
                      "green had better watch out for pinches!",
    },
    "fourth_of_july": {
        "title": "Uncle Sam: Fourth of July", CONF_MONTH: "7", CONF_DAY: 4, CONF_TIME: "09:00:00",
        CONF_MESSAGE: "Good morning, America! Uncle Sam here, wishing you a happy Fourth of "
                      "July. Enjoy the cookout, stay safe around the fireworks, and have a "
                      "star-spangled day!",
    },
    "halloween": {
        "title": "Ghost: Halloween", CONF_MONTH: "10", CONF_DAY: 31, CONF_TIME: "18:00:00",
        CONF_MESSAGE: "Greetings, mortals. The sun has set, and the spirits are "
                      "stirring. Trick-or-treaters will be arriving soon, so have your candy "
                      "ready. Or else. Mwa ha ha ha!",
    },
}


def valid_date(month: str | int, day: int) -> bool:
    try:
        datetime(2024, int(month), int(day))  # leap year: Feb 29 is allowed
    except (TypeError, ValueError):
        return False
    return True


def speaker(subentry: ConfigSubentry) -> Speaker:
    data = subentry.data
    return Speaker(key=f"holiday_{subentry.subentry_id}", name=subentry.title,
                   engine=data.get(CONF_ENGINE) or None, voice=data.get(CONF_VOICE) or None,
                   language=data.get(CONF_LANGUAGE) or None)


async def async_play(hass: HomeAssistant, subentry: ConfigSubentry) -> None:
    """Announce a holiday now on the speakers, and the phones if it says so."""
    from .director import CruiseDirector  # noqa: PLC0415 - avoid an import cycle

    director: CruiseDirector = hass.data[DOMAIN]
    data = subentry.data
    message = data.get(CONF_MESSAGE, "")
    try:  # messages may use templates, e.g. {{ states('sensor.outdoor_temperature') }}
        message = Template(message, hass).async_render(parse_result=False)
    except TemplateError as err:
        _LOGGER.warning("Template error in %s, reading it as written: %s", subentry.title, err)
    targets = "all" if data.get(CONF_PHONES) else "speakers"
    await director.async_announce_text(message, data.get(CONF_CHIME) or None, targets,
                                       data.get(CONF_OUTRO) or None, speaker=speaker(subentry))


@callback
def async_schedule(hass: HomeAssistant, entry: ConfigEntry) -> list[Callable[[], None]]:
    """Timers for every holiday subentry; returns their cancel callbacks."""
    unsubs = []
    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_HOLIDAY:
            continue
        try:
            hour, minute, second = (int(x) for x in subentry.data[CONF_TIME].split(":"))
        except (KeyError, ValueError):
            _LOGGER.warning("Holiday %s has no valid time; skipping", subentry.title)
            continue

        @callback
        def fire(now: datetime, subentry: ConfigSubentry = subentry) -> None:
            local = dt_util.as_local(now)
            if (local.month, local.day) != (int(subentry.data[CONF_MONTH]),
                                            int(subentry.data[CONF_DAY])):
                return
            _LOGGER.info("Holiday announcement: %s", subentry.title)
            entry.async_create_background_task(hass, async_play(hass, subentry),
                                               f"cruise_director_holiday_{subentry.subentry_id}")

        unsubs.append(async_track_time_change(hass, fire, hour=hour, minute=minute, second=second))
    return unsubs
