"""Kol Shabbat: the weekly Torah portion, read aloud before Shabbat."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .manager import KolShabbatManager

PLATFORMS = [Platform.BUTTON, Platform.SENSOR, Platform.SWITCH]

type KolShabbatConfigEntry = ConfigEntry[KolShabbatManager]


async def async_setup_entry(hass: HomeAssistant, entry: KolShabbatConfigEntry) -> bool:
    manager = KolShabbatManager(hass, entry)
    await manager.async_start()
    entry.runtime_data = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    return True


async def _options_updated(hass: HomeAssistant, entry: KolShabbatConfigEntry) -> None:
    await entry.runtime_data.async_refresh()


async def async_unload_entry(hass: HomeAssistant, entry: KolShabbatConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_stop()
    return unloaded
