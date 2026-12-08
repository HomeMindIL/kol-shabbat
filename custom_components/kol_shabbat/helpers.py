"""Discovery helpers: home settings, the Gemini voice, speakers and phones."""

from __future__ import annotations

import math
import re
from typing import Any

from homeassistant.components.media_player import MediaPlayerEntityFeature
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
    NO_AUDIO_FILE_PLATFORMS,
    NOT_SPEAKER_PLATFORMS,
    TV_WORDS,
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


def _is_homepod(hass: HomeAssistant, entity: er.RegistryEntry) -> bool:
    """HomePods come through the Apple TV integration; real Apple TVs do not count."""
    if not entity.device_id:
        return False
    device = dr.async_get(hass).async_get(entity.device_id)
    return bool(device and "homepod" in f"{device.model or ''} {device.name or ''}".lower())


def _looks_like_tv(hass: HomeAssistant, entity: er.RegistryEntry) -> bool:
    """Google Cast TVs and dongles do not say they are TVs; judge by name and model."""
    state = hass.states.get(entity.entity_id)
    text = f"{entity.entity_id} {entity.original_name or ''} {state.name if state else ''}"
    if entity.device_id and (device := dr.async_get(hass).async_get(entity.device_id)):
        text += f" {device.name or ''} {device.model or ''}"
    words = re.split(r"[^a-z0-9]+", text.lower())
    return any(word in TV_WORDS for word in words)


def _features(hass: HomeAssistant, entity: er.RegistryEntry) -> int | None:
    """Supported features, or None when Home Assistant does not know yet."""
    state = hass.states.get(entity.entity_id)
    if state is not None and state.state not in ("unavailable", "unknown"):
        value = state.attributes.get("supported_features")
        if value is not None:
            return int(value)
    return int(entity.supported_features) if entity.supported_features else None


def speaker_candidates(hass: HomeAssistant) -> tuple[list[str], list[str], list[str]]:
    """Return (speakers, the ones to pre-select, players that cannot play audio files).

    Speakers are media players that can play an audio file and are not TVs or
    streaming boxes.  Bedrooms and kids' rooms are offered but not pre-selected.
    Players such as Alexa (Echo) devices and amplifiers that cannot play a file
    are returned separately, so the setup screen can say they are not supported.
    """
    registry = er.async_get(hass)
    speakers: list[str] = []
    preselect: list[str] = []
    unsupported: list[str] = []
    for entity in registry.entities.values():
        if entity.domain != "media_player" or entity.disabled_by or entity.hidden_by:
            continue
        if entity.platform in NOT_SPEAKER_PLATFORMS and not (
            entity.platform == "apple_tv" and _is_homepod(hass, entity)
        ):
            continue
        state = hass.states.get(entity.entity_id)
        device_class = entity.device_class or entity.original_device_class
        if device_class == "tv" or (state and state.attributes.get("device_class") == "tv"):
            continue
        features = _features(hass, entity)
        if entity.platform in NO_AUDIO_FILE_PLATFORMS or (
            features is not None and not features & MediaPlayerEntityFeature.PLAY_MEDIA
        ):
            unsupported.append(entity.entity_id)
            continue
        speakers.append(entity.entity_id)
        area = _area_name(hass, entity).lower()
        if any(word in area or word in entity.entity_id for word in BEDROOM_WORDS):
            continue
        if entity.platform == "cast" and _looks_like_tv(hass, entity):
            continue
        preselect.append(entity.entity_id)
    return sorted(speakers), sorted(preselect), sorted(unsupported)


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
