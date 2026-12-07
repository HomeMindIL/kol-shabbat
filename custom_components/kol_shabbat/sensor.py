"""Sensors: next announcement, this week's portion, candle lighting, havdalah."""

from __future__ import annotations

from typing import Any

import datetime as dt

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KolShabbatConfigEntry
from .entity import KolShabbatEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: KolShabbatConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    m = entry.runtime_data
    async_add_entities([
        NextAnnouncementSensor(m, "next_announcement"),
        PortionSensor(m, "portion"),
        CandleSensor(m, "candle_lighting"),
        HavdalahSensor(m, "havdalah"),
        VoiceSensor(m, "voice"),
    ])


WEEKDAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAYS_HE = ["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"]


def day_time(hass: HomeAssistant, value: dt.datetime | None) -> str | None:
    """'Friday 16:19' (or in Hebrew), shown instead of 'in 3 days'."""
    if value is None:
        return None
    names = WEEKDAYS_HE if (hass.config.language or "").startswith("he") else WEEKDAYS_EN
    return f"{names[value.weekday()]} {value.strftime('%H:%M')}"


class NextAnnouncementSensor(KolShabbatEntity, SensorEntity):
    _attr_icon = "mdi:bullhorn-variant"

    @property
    def native_value(self):
        p = self.manager.plan
        return day_time(self.hass, p.announce_at) if p and self.manager.enabled else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        m = self.manager
        p = m.plan
        if p is None:
            return {}
        return {
            "timestamp": p.announce_at.isoformat(),
            "shabbat": p.shabbat.isoformat(),
            "title": p.title,
            "audio": m.audio_status,
            "audio_error": m.audio_error,
            "played_this_week": p.key in m.played,
            "last_announcement": m.last_announcement,
            "upcoming": [
                {
                    "shabbat": u.shabbat.isoformat(),
                    "title": u.title,
                    "announce_at": u.announce_at.isoformat(),
                    "candle_lighting": u.candle_lighting.isoformat(),
                    "havdalah": u.havdalah.isoformat() if u.havdalah else None,
                }
                for u in m.upcoming
            ],
        }


class PortionSensor(KolShabbatEntity, SensorEntity):
    _attr_icon = "mdi:book-open-page-variant"

    @property
    def native_value(self):
        p = self.manager.plan
        return p.title if p else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        p = self.manager.plan
        if p is None:
            return {}
        return {
            "text": p.display,
            "parasha": p.parasha,
            "holiday": p.holiday_stories,
            "special": p.special,
            "festival": p.has_chag,
        }


class CandleSensor(KolShabbatEntity, SensorEntity):
    _attr_icon = "mdi:candle"

    @property
    def native_value(self):
        p = self.manager.plan
        return day_time(self.hass, p.candle_lighting) if p else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        p = self.manager.plan
        return {"timestamp": p.candle_lighting.isoformat()} if p else {}


class HavdalahSensor(KolShabbatEntity, SensorEntity):
    _attr_icon = "mdi:weather-night"

    @property
    def native_value(self):
        p = self.manager.plan
        return day_time(self.hass, p.havdalah) if p and p.havdalah else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        p = self.manager.plan
        return {"timestamp": p.havdalah.isoformat()} if p and p.havdalah else {}


class VoiceSensor(KolShabbatEntity, SensorEntity):
    """Is this week's audio ready?"""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["pending", "ready", "quota", "error", "missing_voice"]
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:account-voice"

    @property
    def native_value(self):
        return self.manager.audio_status

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"error": self.manager.audio_error}
