"""Play the announcement on speakers and send it to phones.

Every speaker goes back to what it was doing, at its previous volume.
- Sonos: snapshot, group the chosen rooms, play, then restore the snapshot.
- Other players: announce mode when the player supports it, otherwise the
  previous volume is restored after playing.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.const import ATTR_ENTITY_ID, ATTR_SUPPORTED_FEATURES, STATE_PLAYING
from homeassistant.core import HomeAssistant

from .helpers import is_sonos

_LOGGER = logging.getLogger(__name__)

TAIL_SECONDS = 3
MAX_EXTRA_WAIT = 20


async def _call(hass: HomeAssistant, domain: str, service: str, data: dict[str, Any]) -> bool:
    try:
        await hass.services.async_call(domain, service, data, blocking=True)
    except Exception as err:  # noqa: BLE001 - one speaker must not stop the others
        _LOGGER.warning("%s.%s failed for %s: %s", domain, service, data.get(ATTR_ENTITY_ID), err)
        return False
    return True


async def _wait_until_done(hass: HomeAssistant, entity_id: str, seconds: float) -> None:
    """Wait for the audio length, then until the player stops playing it."""
    await asyncio.sleep(seconds + TAIL_SECONDS)
    for _ in range(MAX_EXTRA_WAIT):
        state = hass.states.get(entity_id)
        if state is None or state.state != STATE_PLAYING:
            return
        content = str(state.attributes.get("media_content_id", ""))
        if "tts" not in content:
            return
        await asyncio.sleep(1)


async def _play_sonos(
    hass: HomeAssistant, players: list[str], media_id: str, volumes: dict[str, float], seconds: float
) -> None:
    leader, others = players[0], players[1:]
    await _call(hass, "sonos", "snapshot", {ATTR_ENTITY_ID: players, "with_group": True})
    try:
        await _call(hass, "media_player", "unjoin", {ATTR_ENTITY_ID: players})
        if others:
            await _call(hass, "media_player", "join", {ATTR_ENTITY_ID: leader, "group_members": others})
        for player in players:
            await _call(hass, "media_player", "volume_set",
                        {ATTR_ENTITY_ID: player, "volume_level": volumes[player]})
        await _call(hass, "media_player", "play_media", {
            ATTR_ENTITY_ID: leader,
            "media_content_id": media_id,
            "media_content_type": "music",
        })
        await _wait_until_done(hass, leader, seconds)
    finally:
        await _call(hass, "sonos", "restore", {ATTR_ENTITY_ID: players, "with_group": True})


async def _play_other(hass: HomeAssistant, player: str, media_id: str, volume: float, seconds: float) -> None:
    state = hass.states.get(player)
    features = int(state.attributes.get(ATTR_SUPPORTED_FEATURES, 0)) if state else 0
    announce = bool(features & MediaPlayerEntityFeature.MEDIA_ANNOUNCE)
    previous = state.attributes.get("volume_level") if state else None
    await _call(hass, "media_player", "volume_set", {ATTR_ENTITY_ID: player, "volume_level": volume})
    data: dict[str, Any] = {
        ATTR_ENTITY_ID: player,
        "media_content_id": media_id,
        "media_content_type": "music",
    }
    if announce:
        data["announce"] = True
    try:
        await _call(hass, "media_player", "play_media", data)
        await _wait_until_done(hass, player, seconds)
    finally:
        if previous is not None:
            await _call(hass, "media_player", "volume_set",
                        {ATTR_ENTITY_ID: player, "volume_level": previous})


async def play_on_speakers(
    hass: HomeAssistant, players: list[str], media_id: str, volumes: dict[str, float], seconds: float
) -> list[str]:
    """Play on all chosen speakers at once.  Returns the players that were used."""
    available = [p for p in players if (s := hass.states.get(p)) and s.state != "unavailable"]
    if not available:
        return []
    sonos = [p for p in available if is_sonos(hass, p)]
    other = [p for p in available if p not in sonos]
    jobs = []
    if sonos:
        jobs.append(_play_sonos(hass, sonos, media_id, volumes, seconds))
    jobs += [_play_other(hass, p, media_id, volumes[p], seconds) for p in other]
    await asyncio.gather(*jobs)
    return available


async def send_to_phones(hass: HomeAssistant, services: list[str], title: str, message: str) -> list[str]:
    sent = []
    for service in services:
        if not hass.services.has_service("notify", service):
            _LOGGER.warning("Phone notify service %s not found", service)
            continue
        if await _call(hass, "notify", service, {"title": title, "message": message}):
            sent.append(service)
    return sent
