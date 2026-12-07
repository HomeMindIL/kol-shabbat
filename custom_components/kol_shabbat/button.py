"""Button: play this week's announcement now."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KolShabbatConfigEntry
from .entity import KolShabbatEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: KolShabbatConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([PlayNowButton(entry.runtime_data, "play_now")])


class PlayNowButton(KolShabbatEntity, ButtonEntity):
    _attr_icon = "mdi:play-circle-outline"

    async def async_press(self) -> None:
        await self.manager.async_announce(manual=True)
