"""Discovery helpers: home settings, the Gemini voice, speakers and phones."""

from __future__ import annotations

import math
from typing import Any

from homeassistant.const import CONF_ELEVATION, CONF_LATITUDE, CONF_LONGITUDE, CONF_TIME_ZONE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import slugify

from .const import (
    BEDROOM_WORDS,
    CONF_ADVANCED,
    CONF_CANDLE_OFFSET,
    CONF_DIASPORA,
    CONF_HAVDALAH_OFFSET,
    CONF_LEAD,
    DEFAULT_LEAD,
    GEMINI_DOMAIN,
    JEWISH_CALENDAR_DOMAIN,
    NOT_SPEAKER_PLATFORMS,
)
from .engine import Settings

JERUSALEM = (31.778, 35.235)
WEEKDAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAYS_HE = ["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"]


def _jewish_calendar_entry(hass: HomeAssistant):
    for entry in hass.config_entries.async_entries(JEWISH_CALENDAR_DOMAIN):
        if not entry.disabled_by:
            return entry
    return None


def _near_jerusalem(lat: float, lon: float) -> bool:
    return math.hypot(lat - JERUSALEM[0], lon - JERUSALEM[1]) < 0.12


def default_calendar(hass: HomeAssistant) -> dict[str, Any]:
    """Home location and calendar defaults.

    Uses the Jewish Calendar integration's settings when it is set up,
    otherwise the Home Assistant home location.  Jerusalem lights candles
    40 minutes before sunset by custom; elsewhere the default is 18.
    """
    entry = _jewish_calendar_entry(hass)
    if entry is not None:
        lat = entry.data.get(CONF_LATITUDE, hass.config.latitude)
        lon = entry.data.get(CONF_LONGITUDE, hass.config.longitude)
        return {
            CONF_LATITUDE: lat,
            CONF_LONGITUDE: lon,
            CONF_TIME_ZONE: entry.data.get(CONF_TIME_ZONE, hass.config.time_zone),
            CONF_ELEVATION: entry.data.get(CONF_ELEVATION, hass.config.elevation),
            CONF_DIASPORA: bool(entry.data.get("diaspora", False)),
            CONF_CANDLE_OFFSET: int(entry.options.get("candle_lighting_minutes_before_sunset", 18)),
            CONF_HAVDALAH_OFFSET: int(entry.options.get("havdalah_minutes_after_sunset", 0)),
            "source": "jewish_calendar",
        }
    lat, lon = hass.config.latitude, hass.config.longitude
    country = hass.config.country
    return {
        CONF_LATITUDE: lat,
        CONF_LONGITUDE: lon,
        CONF_TIME_ZONE: hass.config.time_zone,
        CONF_ELEVATION: hass.config.elevation,
        CONF_DIASPORA: country not in (None, "IL"),
        CONF_CANDLE_OFFSET: 40 if _near_jerusalem(lat, lon) else 18,
        CONF_HAVDALAH_OFFSET: 0,
        "source": "home",
    }


def build_settings(hass: HomeAssistant, options: dict[str, Any]) -> Settings:
    """Engine settings from the entry options on top of the defaults."""
    base = default_calendar(hass)
    adv = options.get(CONF_ADVANCED) or {}
    return Settings(
        latitude=float(base[CONF_LATITUDE]),
        longitude=float(base[CONF_LONGITUDE]),
        timezone=str(base[CONF_TIME_ZONE]),
        elevation=float(base[CONF_ELEVATION] or 0),
        diaspora=bool(adv.get(CONF_DIASPORA, base[CONF_DIASPORA])),
        candle_offset=int(adv.get(CONF_CANDLE_OFFSET, base[CONF_CANDLE_OFFSET])),
        havdalah_offset=int(adv.get(CONF_HAVDALAH_OFFSET, base[CONF_HAVDALAH_OFFSET])),
        lead_minutes=int(options.get(CONF_LEAD, DEFAULT_LEAD)),
    )


def gemini_tts_entity(hass: HomeAssistant) -> str | None:
    """The text-to-speech entity of the Google Gemini integration, if any."""
    registry = er.async_get(hass)
    for entity in registry.entities.values():
        if entity.domain == "tts" and entity.platform == GEMINI_DOMAIN and not entity.disabled_by:
            return entity.entity_id
    return None


def _area_name(hass: HomeAssistant, entity: er.RegistryEntry) -> str:
    area_id = entity.area_id
    if area_id is None and entity.device_id:
        device = dr.async_get(hass).async_get(entity.device_id)
        area_id = device.area_id if device else None
    if area_id is None:
        return ""
    area = ar.async_get(hass).async_get_area(area_id)
    return f"{area_id} {area.name}" if area else area_id


def speaker_candidates(hass: HomeAssistant) -> tuple[list[str], list[str]]:
    """Return (all speakers, the ones to pre-select).

    Speakers are media players that are not TVs or streaming remotes.
    Bedrooms and kids' rooms are offered but not pre-selected.
    """
    registry = er.async_get(hass)
    speakers: list[str] = []
    preselect: list[str] = []
    for entity in registry.entities.values():
        if entity.domain != "media_player" or entity.disabled_by or entity.hidden_by:
            continue
        if entity.platform in NOT_SPEAKER_PLATFORMS:
            continue
        state = hass.states.get(entity.entity_id)
        device_class = entity.device_class or entity.original_device_class
        if device_class == "tv" or (state and state.attributes.get("device_class") == "tv"):
            continue
        speakers.append(entity.entity_id)
        area = _area_name(hass, entity).lower()
        if not any(word in area or word in entity.entity_id for word in BEDROOM_WORDS):
            preselect.append(entity.entity_id)
    speakers.sort()
    preselect.sort()
    return speakers, preselect


def phone_services(hass: HomeAssistant) -> dict[str, str]:
    """notify service name -> phone name, for phones with the companion app."""
    services = hass.services.async_services().get("notify", {})
    names: dict[str, str] = {}
    for entry in hass.config_entries.async_entries("mobile_app"):
        device_name = entry.data.get("device_name")
        if not device_name:
            continue
        service = f"mobile_app_{slugify(device_name)}"
        if service in services:
            names[service] = device_name
    for service in services:
        if service.startswith("mobile_app_") and service not in names:
            names[service] = service.removeprefix("mobile_app_").replace("_", " ")
    return dict(sorted(names.items(), key=lambda kv: kv[1].lower()))


def is_sonos(hass: HomeAssistant, entity_id: str) -> bool:
    entity = er.async_get(hass).async_get(entity_id)
    return bool(entity and entity.platform == "sonos")
