"""Fleet report: where a Disney Cruise Line ship (followed or random) is today, and its weather.

Today's ports come from DisneyCruiseLineBlog.com's "Current Ship Locations"
page (fetched at most once a day and cached); weather and port coordinates
come from Open-Meteo (free, no key).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import html
import logging
import random
import re
import time
from typing import Any

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import METRIC_SYSTEM

from .const import FLEET_SOURCE_URL, USER_AGENT

_LOGGER = logging.getLogger(__name__)

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = aiohttp.ClientTimeout(total=15)
RETRY_AFTER = 1800  # seconds to wait after a failed page fetch

# Places a geocoder won't find (Disney's private islands) or confuses with
# somewhere else (Saint Thomas, France). Matched as substrings of the port name.
PORT_COORDS = {
    "castaway cay": (26.08, -77.54),
    "lookout cay": (24.62, -76.16),
    "lighthouse point": (24.62, -76.16),
    "port canaveral": (28.41, -80.62),
    "st. thomas": (18.34, -64.93),
    "st. croix": (17.75, -64.70),
    "tortola": (18.42, -64.62),
    "maarten": (18.02, -63.05),
    "st. kitts": (17.30, -62.72),
    "st. lucia": (14.01, -60.99),
    "antigua": (17.12, -61.85),
    "barbados": (13.10, -59.62),
    "grand cayman": (19.29, -81.38),
    "costa maya": (18.71, -87.71),
    "roatan": (16.32, -86.53),
    "aruba": (12.52, -70.03),
    "curacao": (12.11, -68.93),
    "curaçao": (12.11, -68.93),
    "bonaire": (12.15, -68.27),
}

# Open-Meteo weather codes → (day, night) phrase for "... degrees and ___".
SKY = {
    0: ("sunny", "clear"), 1: ("mostly sunny", "mostly clear"),
    2: ("partly cloudy", "partly cloudy"), 3: ("cloudy", "cloudy"),
    45: ("foggy",) * 2, 48: ("foggy",) * 2,
    51: ("drizzly",) * 2, 53: ("drizzly",) * 2, 55: ("drizzly",) * 2,
    56: ("drizzly",) * 2, 57: ("drizzly",) * 2,
    61: ("rainy",) * 2, 63: ("rainy",) * 2, 66: ("rainy",) * 2,
    80: ("showery",) * 2, 81: ("rainy",) * 2,
    65: ("pouring rain",) * 2, 67: ("pouring rain",) * 2, 82: ("pouring rain",) * 2,
    71: ("snowing",) * 2, 73: ("snowing",) * 2, 75: ("snowing",) * 2,
    77: ("snowing",) * 2, 85: ("snowing",) * 2, 86: ("snowing",) * 2,
    95: ("stormy",) * 2, 96: ("stormy",) * 2, 99: ("stormy",) * 2,
}


@dataclass
class ShipDay:
    """One ship's plans for one day."""

    ship: str                 # "Disney Wish"
    port: str | None          # "Nassau, Bahamas"; None when at sea
    sailing: str | None = None  # "3-Night Bahamian Cruise from Port Canaveral"
    night: int | None = None  # 1 = embarkation day
    next_port: str | None = None


# ---------------------------------------------------------------- parsing

def _text(fragment: str) -> str:
    """Tag-free, unescaped, whitespace-collapsed text; drops flag emoji."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    text = "".join(c for c in text if not 0x1F1E6 <= ord(c) <= 0x1F1FF)
    return " ".join(text.split())


def _is_sea(port: str) -> bool:
    return port.lower() in ("at sea", "sea day", "")


def parse_itineraries(page: str, today: date) -> list[ShipDay]:
    """Today's row from each ship's "Current Sailings" itinerary table."""
    days: list[ShipDay] = []
    for section in page.split('class="ships-current-location-ship-header">')[1:]:
        ship = _text(section.split("</div>", 1)[0])
        sub = re.search(r'ship-subheader">(.*?)</div>', section, re.S)
        rows = [
            (datetime.strptime(d, "%m/%d/%y").date(), _text(p))
            for d, p in re.findall(
                r'class="date-col">\s*\w+\s+(\d{1,2}/\d{1,2}/\d{2})\s*</div>\s*'
                r'<div class="port-col">(.*?)</div>', section, re.S)
        ]
        for i, (day, port) in enumerate(rows):
            if day != today:
                continue
            upcoming = (p for _, p in rows[i + 1:] if not _is_sea(p))
            days.append(ShipDay(
                ship=ship if ship.startswith("Disney") else f"Disney {ship}",
                port=None if _is_sea(port) else port,
                sailing=_text(sub.group(1)) if sub else None,
                night=i + 1,
                next_port=next(upcoming, None),
            ))
            break
    return days


def parse_widget(page: str, today: date) -> list[ShipDay]:
    """The "Scheduled Ports of Call" sidebar list (ship + port only)."""
    widget = page.split("Scheduled Ports of Call", 1)[-1]
    heading = re.search(r"class='date'>(.*?)</div>", widget)
    want = f"{today:%B} {today.day}"
    if not heading or not _text(heading.group(1)).startswith(want):
        return []
    days = []
    for ship, port in re.findall(
            r"class='ship'>(.*?)</div>\s*<div class='port(?:_short)?'>(.*?)</div>", widget, re.S):
        name, port = _text(ship), _text(port)
        if name:
            days.append(ShipDay(ship=f"Disney {name}", port=None if _is_sea(port) else port))
    return days


def parse_page(page: str, today: date) -> list[ShipDay]:
    """Itinerary rows (richer), plus any ship only listed in the sidebar widget."""
    days = parse_itineraries(page, today)
    known = {d.ship for d in days}
    return days + [d for d in parse_widget(page, today) if d.ship not in known]


# ---------------------------------------------------------------- wording

def _sailing_phrase(sailing: str, drop_from: bool = False) -> str:
    """"7-Night Eastern Caribbean Cruise from Port Canaveral" → "a 7-night Eastern Caribbean cruise from …"."""
    text = re.sub(r"(\d+)-Night", r"\1-night", sailing).replace(" Cruise", " cruise")
    if drop_from:
        text = re.sub(r"\s+from\s+.*$", "", text)
    lead = re.match(r"(\d+)", text)
    article = "an" if lead and lead.group(1) in ("8", "11", "18") else "a"
    return f"{article} {text}"


def _home_port(sailing: str | None) -> str | None:
    m = re.search(r"\bfrom\s+(.+)$", sailing or "")
    return m.group(1).strip() if m else None


def _time_phrase(hour: int) -> str:
    if hour == 0:
        return "just after midnight"
    if hour == 12:
        return "just after noon"
    h12 = hour % 12
    part = ("in the morning" if hour < 12 else "in the afternoon" if hour < 17
            else "in the evening" if hour < 21 else "at night")
    return f"{h12} {part}"


def _only(days: list[ShipDay], ship: str) -> list[ShipDay]:
    """The days for one ship, matched by name with or without "Disney"."""
    wanted = ship.lower().removeprefix("disney").strip()
    return [d for d in days if d.ship.lower().removeprefix("disney").strip() == wanted]


def describe(day: ShipDay, weather: dict[str, Any] | None) -> str:
    """The sentence(s) the Captain reads."""
    lead = "Meanwhile, elsewhere in the fleet,"
    if day.port is None:
        home = None if day.next_port else _home_port(day.sailing)
        text = f"{lead} the {day.ship} is enjoying a day at sea"
        if day.sailing:
            text += f" on {_sailing_phrase(day.sailing, drop_from=bool(home))}"
        if day.next_port:
            text += f", sailing toward {day.next_port}"
        elif home:
            text += f", heading home to {home}"
        return text + "."

    # "Nassau, Bahamas, on a ..." but "Castaway Cay on a ..."
    port = f"{day.port}," if "," in day.port else day.port
    if day.night == 1 and day.sailing:
        text = (f"{lead} the {day.ship} is in {day.port}, welcoming guests aboard for "
                f"{_sailing_phrase(day.sailing, drop_from=True)}.")
    elif day.sailing:
        text = f"{lead} the {day.ship} is visiting {port} on {_sailing_phrase(day.sailing)}."
    else:
        text = f"{lead} the {day.ship} is in {day.port} today."

    if weather:
        temp, sky = weather["temperature"], weather["conditions"]
        if weather.get("local_hour") is not None:
            text += f" It's {_time_phrase(weather['local_hour'])} there, {temp} degrees and {sky}."
        else:
            text += f" It's currently {temp} degrees and {sky} there."
    return text


# ---------------------------------------------------------------- fetching

class FleetReporter:
    """Fetches and caches today's fleet schedule; builds the report."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.enabled = False  # set by the switch entity
        self.ship: str | None = None  # followed ship ("wish"); set by the select entity
        self._schedule: tuple[date, list[ShipDay]] | None = None
        self._retry_at = 0.0
        self._coords: dict[str, tuple[float, float] | None] = {}
        self._lock = asyncio.Lock()

    @property
    def _session(self) -> aiohttp.ClientSession:
        return async_get_clientsession(self.hass)

    async def _get_json(self, url: str, params: dict[str, Any]) -> Any:
        async with self._session.get(url, params=params, timeout=TIMEOUT,
                                     headers={"User-Agent": USER_AGENT}) as resp:
            resp.raise_for_status()
            return await resp.json()

    async def async_schedule(self) -> list[ShipDay]:
        """Today's ships; fetched at most once per day (or every 30 min after a failure)."""
        today = dt_util.now().date()
        async with self._lock:
            if self._schedule and self._schedule[0] == today:
                return self._schedule[1]
            if time.monotonic() < self._retry_at:
                return []
            try:
                async with self._session.get(FLEET_SOURCE_URL, timeout=TIMEOUT,
                                             headers={"User-Agent": USER_AGENT}) as resp:
                    resp.raise_for_status()
                    page = await resp.text()
            except (aiohttp.ClientError, TimeoutError) as err:
                _LOGGER.warning("Could not fetch the fleet schedule: %s", err)
                self._retry_at = time.monotonic() + RETRY_AFTER
                return []
            days = await self.hass.async_add_executor_job(parse_page, page, today)
            if not days:
                _LOGGER.warning("No ships for %s found on %s; has the page layout changed?",
                                today, FLEET_SOURCE_URL)
                self._retry_at = time.monotonic() + RETRY_AFTER
                return []
            self._schedule = (today, days)
            _LOGGER.debug("Fleet schedule for %s: %s", today, days)
            return days

    async def _locate(self, port: str) -> tuple[float, float] | None:
        key = port.lower()
        if key in self._coords:
            return self._coords[key]
        coords = next((c for name, c in PORT_COORDS.items() if name in key), None)
        if coords is None:
            name, _, region = (p.strip() for p in port.partition(","))
            for query in dict.fromkeys((name, re.sub(r"^St\.?\s", "Saint ", name))):
                try:
                    data = await self._get_json(GEOCODE_URL, {"name": query, "count": 10,
                                                              "language": "en", "format": "json"})
                except (aiohttp.ClientError, TimeoutError) as err:
                    _LOGGER.warning("Geocoding %s failed: %s", port, err)
                    return None  # not cached; try again next time
                results = data.get("results") or []
                match = next((r for r in results if region and region.lower() in (
                    str(r.get("country", "")).lower(), str(r.get("admin1", "")).lower())), None)
                # With a region ("Cozumel, Mexico") only accept a result in it;
                # without one ("Singapore") take the best match.
                if match := match or (results[0] if results and not region else None):
                    coords = (match["latitude"], match["longitude"])
                    break
        if coords is None:
            _LOGGER.info("No coordinates found for port %s", port)
        self._coords[key] = coords
        return coords

    async def _weather(self, port: str) -> dict[str, Any] | None:
        if not (coords := await self._locate(port)):
            return None
        metric = self.hass.config.units is METRIC_SYSTEM
        try:
            data = await self._get_json(WEATHER_URL, {
                "latitude": coords[0], "longitude": coords[1],
                "current": "temperature_2m,weather_code,is_day",
                "temperature_unit": "celsius" if metric else "fahrenheit",
                "timezone": "auto",
            })
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.warning("Weather for %s failed: %s", port, err)
            return None
        current = data.get("current") or {}
        if current.get("temperature_2m") is None:
            return None
        day_night = SKY.get(current.get("weather_code"), ("pleasant", "pleasant"))
        weather = {
            "temperature": round(current["temperature_2m"]),
            "conditions": day_night[0 if current.get("is_day", 1) else 1],
            "local_hour": None,
        }
        # Mention the local time when the port is several time zones away.
        port_offset = data.get("utc_offset_seconds")
        home_offset = dt_util.now().utcoffset() or timedelta()
        if port_offset is not None and abs(port_offset - home_offset.total_seconds()) >= 3 * 3600:
            port_now = datetime.now(timezone.utc) + timedelta(seconds=port_offset)
            weather["local_hour"] = port_now.hour
        return weather

    async def async_report(self, ship: str | None = None) -> dict[str, Any]:
        """Describe the ship asked for, else the followed ship, else a random one
        (in-port ships are three times as likely)."""
        days = await self.async_schedule()
        if ship:
            days = _only(days, ship)
        elif self.ship and days:
            if followed := _only(days, self.ship):
                days = followed
            else:  # not listed today (dry dock, new name): any ship will do
                _LOGGER.info("Disney %s isn't on today's schedule; picking a random ship",
                             self.ship.title())
        if not days:
            return {"message": ""}
        day = random.choices(days, weights=[3 if d.port else 1 for d in days])[0]
        weather = await self._weather(day.port) if day.port else None
        return {
            "message": describe(day, weather),
            "ship": day.ship,
            "port": day.port,
            "at_sea": day.port is None,
            "sailing": day.sailing,
            "next_port": day.next_port,
            "temperature": weather and weather["temperature"],
            "conditions": weather and weather["conditions"],
        }
