"""Sensors: next announcement, this week's portion, candle lighting, havdalah."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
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
    ])


class NextAnnouncementSensor(KolShabbatEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:bullhorn-variant"

    @property
    def native_value(self):
        p = self.manager.plan
        return p.announce_at if p and self.manager.enabled else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        m = self.manager
        p = m.plan
        if p is None:
            return {}
        return {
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
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:candle"

    @property
    def native_value(self):
        p = self.manager.plan
        return p.candle_lighting if p else None


class HavdalahSensor(KolShabbatEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:weather-night"

    @property
    def native_value(self):
        p = self.manager.plan
        return p.havdalah if p else None
