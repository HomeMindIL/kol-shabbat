"""The weekly schedule: compute, prepare the audio, announce."""

from __future__ import annotations

import datetime as dt
import io
import logging
import re
from collections.abc import Callable
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.components.tts import async_get_media_source_audio
from homeassistant.components.tts.media_source import generate_media_source_id
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_time,
    async_track_time_change,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import engine
from .const import (
    CONF_PHONES,
    CONF_SPEAKERS,
    CONF_VOICE,
    CONF_VOLUME,
    CONF_VOLUME_MODE,
    CONF_VOLUMES,
    DEFAULT_VOICE,
    DEFAULT_VOLUME,
    DOMAIN,
    LAST_CALL_MINUTES,
    PREPARE_HOUR,
    RETRY_MINUTES,
    TTS_LANGUAGE,
    VOLUME_EACH,
)
from .helpers import WEEKDAYS_EN, WEEKDAYS_HE, build_settings, gemini_tts_entity
from .player import play_on_speakers, send_to_phones

_LOGGER = logging.getLogger(__name__)
NOTIFICATION_ID = f"{DOMAIN}_problem"
_SECRET = re.compile(r"AIza[0-9A-Za-z_\-]{20,}|((?:key|token|api_key|access_token)=)[^&\s\"']+", re.IGNORECASE)


def _redact(text: str) -> str:
    """Hide API keys or tokens that an error message might carry (it is shown in the UI and the log)."""
    return _SECRET.sub(lambda m: (m.group(1) or "") + "***", text)


def _audio_seconds(extension: str, data: bytes) -> float:
    """Length of the audio file; falls back to an estimate from the size."""
    try:
        import mutagen  # noqa: PLC0415 - shipped with the tts integration

        info = mutagen.File(io.BytesIO(data))
        if info is not None and info.info and info.info.length:
            return float(info.info.length)
    except Exception:  # noqa: BLE001
        pass
    return max(10.0, len(data) / 16000)


class KolShabbatManager:
    """Owns the plan for the coming Shabbat and its timers."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.plan: engine.Plan | None = None
        self.upcoming: list[engine.Plan] = []
        self.enabled = True
        self.played: dict[str, str] = {}
        self.audio_status = "pending"  # pending / ready / quota / error / missing_voice
        self.audio_error: str | None = None
        self.last_announcement: str | None = None
        self._audio_key: str | None = None
        self._audio_seconds = 30.0
        self._timers: list[CALLBACK_TYPE] = []
        self._daily: CALLBACK_TYPE | None = None
        self._listeners: list[Callable[[], None]] = []
        self._busy = False

    # ------------------------------------------------------------ lifecycle

    async def async_start(self) -> None:
        stored = await self.store.async_load() or {}
        self.enabled = stored.get("enabled", True)
        self.played = stored.get("played", {})
        self.last_announcement = stored.get("last_announcement")
        self._daily = async_track_time_change(self.hass, self._daily_refresh, hour=0, minute=5, second=0)
        await self.async_refresh()

    async def async_stop(self) -> None:
        self._cancel_timers()
        if self._daily:
            self._daily()
            self._daily = None

    def add_listener(self, update: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    def _notify(self) -> None:
        for update in list(self._listeners):
            update()

    async def _save(self) -> None:
        # Keep only the last few weeks.
        keep = dict(sorted(self.played.items())[-10:])
        self.played = keep
        await self.store.async_save({
            "enabled": self.enabled,
            "played": keep,
            "last_announcement": self.last_announcement,
        })

    # ------------------------------------------------------------ options

    @property
    def options(self) -> dict[str, Any]:
        return dict(self.entry.options)

    def volumes(self) -> dict[str, float]:
        opts = self.options
        same = int(opts.get(CONF_VOLUME, DEFAULT_VOLUME))
        each = opts.get(CONF_VOLUMES) or {}
        out = {}
        for player in opts.get(CONF_SPEAKERS, []):
            value = each.get(player, same) if opts.get(CONF_VOLUME_MODE) == VOLUME_EACH else same
            out[player] = max(0.0, min(1.0, int(value) / 100))
        return out

    # ------------------------------------------------------------ schedule

    @callback
    def _daily_refresh(self, _now: dt.datetime) -> None:
        self.hass.async_create_task(self.async_refresh())

    def _cancel_timers(self) -> None:
        for cancel in self._timers:
            cancel()
        self._timers.clear()

    async def async_refresh(self) -> None:
        """Recompute the coming Shabbat and (re)arm the timers."""
        settings = build_settings(self.hass, self.options)
        now = dt_util.now()
        plans = await self.hass.async_add_executor_job(engine.upcoming_plans, now, settings, 6)
        self.plan = plans[0]
        self.upcoming = plans
        if self._audio_key != self._text_key():
            self.audio_status = "pending"
        self._cancel_timers()
        plan = self.plan
        prepare_at = dt_util.as_local(
            dt.datetime.combine(plan.erev - dt.timedelta(days=1), dt.time(PREPARE_HOUR), tzinfo=now.tzinfo)
        )
        if self.audio_status != "ready":
            if now < prepare_at:
                self._timers.append(async_track_point_in_time(self.hass, self._timer_prepare, prepare_at))
            else:
                self._timers.append(async_call_later(self.hass, 5, self._timer_prepare))
        if now < plan.announce_at:
            self._timers.append(async_track_point_in_time(self.hass, self._timer_announce, plan.announce_at))
        elif self._may_still_play(now) and plan.key not in self.played and self.enabled:
            _LOGGER.info("Missed the announcement time; announcing now (before candle lighting)")
            self._timers.append(async_call_later(self.hass, 10, self._timer_announce))
        self._timers.append(async_track_point_in_time(
            self.hass, self._timer_next_week, plan.candle_lighting + dt.timedelta(minutes=1)))
        self._notify()

    def _may_still_play(self, now: dt.datetime) -> bool:
        assert self.plan
        return now < self.plan.candle_lighting - dt.timedelta(minutes=LAST_CALL_MINUTES)

    @callback
    def _timer_prepare(self, _now: dt.datetime) -> None:
        self.hass.async_create_task(self.async_prepare(retry=True))

    @callback
    def _timer_announce(self, _now: dt.datetime) -> None:
        self.hass.async_create_task(self.async_announce())

    @callback
    def _timer_next_week(self, _now: dt.datetime) -> None:
        self.hass.async_create_task(self.async_refresh())

    # ------------------------------------------------------------ audio

    def _voice(self) -> str:
        return str(self.options.get(CONF_VOICE) or DEFAULT_VOICE)

    def _text_key(self) -> str | None:
        if not self.plan:
            return None
        return f"{self.plan.key}|{self._voice()}|{hash(self.plan.speech)}"

    def media_source_id(self) -> str | None:
        engine_id = gemini_tts_entity(self.hass)
        if engine_id is None or self.plan is None:
            return None
        return generate_media_source_id(
            self.hass,
            self.plan.speech,
            engine=engine_id,
            language=TTS_LANGUAGE,
            options={"voice": self._voice()},
            cache=True,
        )

    async def async_prepare(self, retry: bool = False, at_play: bool = False) -> bool:
        """Create the audio once and keep it in the Home Assistant TTS cache."""
        if self.plan is None:
            return False
        if self.audio_status == "ready" and self._audio_key == self._text_key():
            return True
        try:
            media_id = self.media_source_id()
        except Exception as err:  # noqa: BLE001 - Gemini set up but not loaded
            _LOGGER.warning("Google Gemini text-to-speech is not available: %s", _redact(str(err)))
            media_id = None
        if media_id is None:
            self.audio_status = "missing_voice"
            self.audio_error = "Google Gemini text-to-speech is not set up"
            self._problem(self.audio_error, at_play)
            self._notify()
            return False
        try:
            extension, data = await async_get_media_source_audio(self.hass, media_id)
        except Exception as err:  # noqa: BLE001 - quota, network, key...
            text = _redact(str(err))
            quota = "429" in text or "RESOURCE_EXHAUSTED" in text or "quota" in text.lower()
            self.audio_status = "quota" if quota else "error"
            self.audio_error = text[:250]
            _LOGGER.warning("Could not create the Kol Shabbat audio: %s", text)
            if retry and dt_util.now() < self.plan.announce_at - dt.timedelta(minutes=RETRY_MINUTES / 4):
                self._timers.append(async_call_later(self.hass, RETRY_MINUTES * 60, self._timer_prepare))
            else:
                self._problem(self.audio_error, at_play)
            self._notify()
            return False
        self._audio_seconds = await self.hass.async_add_executor_job(_audio_seconds, extension, data)
        self._audio_key = self._text_key()
        self.audio_status = "ready"
        self.audio_error = None
        persistent_notification.async_dismiss(self.hass, NOTIFICATION_ID)
        self._notify()
        return True

    def _problem(self, reason: str, at_play: bool = False) -> None:
        he = (self.hass.config.language or "").startswith("he")
        when = ""
        if self.plan:
            local = dt_util.as_local(self.plan.announce_at)
            when = f"{(WEEKDAYS_HE if he else WEEKDAYS_EN)[local.weekday()]} {local:%H:%M}"
        phones = at_play and bool(self.options.get(CONF_PHONES))
        if self.audio_status == "quota":
            if he:
                msg = ("הקול של השבוע עוד לא נוצר: המכסה היומית החינמית של גוגל ג׳מיני נגמרה. "
                       "היא מתחדשת בכל יום בסביבות 10:00 בבוקר. "
                       f"ננסה שוב לבד לפני ההכרזה ({when}). לא צריך לעשות כלום.")
            else:
                msg = ("This week's voice was not created yet: the free daily Google Gemini quota is used up. "
                       "It renews every day around midnight Pacific time (10:00 in Israel). "
                       f"Kol Shabbat will try again by itself before the announcement ({when}). Nothing to do.")
        elif self.audio_status == "missing_voice":
            msg = (
                "הקול לא נוצר: האינטגרציה של גוגל ג׳מיני לא נמצאה. הוסיפו אותה בהגדרות ← מכשירים ושירותים."
                if he else
                "The voice could not be created: the Google Gemini integration was not found. "
                "Add it in Settings → Devices & services."
            )
        else:
            msg = f"הקול לא נוצר. הסיבה מגוגל: {reason}" if he else f"The voice could not be created. Google said: {reason}"
        if phones:
            msg += " הטלפונים קיבלו את הטקסט." if he else " Phones got the text."
        persistent_notification.async_create(self.hass, msg, "קול שבת" if he else "Kol Shabbat", NOTIFICATION_ID)

    # ------------------------------------------------------------ announce

    async def async_set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        await self._save()
        await self.async_refresh()

    async def async_announce(self, manual: bool = False) -> None:
        """Play the announcement now (scheduled, or from the button)."""
        if self.plan is None or self._busy:
            return
        plan = self.plan
        now = dt_util.now()
        if not manual:
            if not self.enabled or plan.key in self.played:
                return
            if not self._may_still_play(now):
                _LOGGER.info("Too close to candle lighting; skipping this week's announcement")
                return
        self._busy = True
        try:
            opts = self.options
            phones = opts.get(CONF_PHONES, [])
            speakers = opts.get(CONF_SPEAKERS, [])
            if phones:
                await send_to_phones(self.hass, phones, plan.title, plan.display)
            if speakers:
                ready = await self.async_prepare(at_play=True)
                media_id = self.media_source_id() if ready else None
                if media_id:
                    await play_on_speakers(self.hass, speakers, media_id, self.volumes(), self._audio_seconds)
            if not manual:
                self.played[plan.key] = now.isoformat()
            self.last_announcement = now.isoformat()
            await self._save()
        finally:
            self._busy = False
            self._notify()
