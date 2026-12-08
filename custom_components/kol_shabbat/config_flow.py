"""Setup in two steps: when to announce, and where to play."""

from __future__ import annotations

import datetime as dt
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util

from . import engine
from .const import (
    CONF_ADVANCED,
    CONF_CANDLE_OFFSET,
    CONF_DIASPORA,
    CONF_HAVDALAH_OFFSET,
    CONF_LEAD,
    CONF_PHONES,
    CONF_SPEAKERS,
    CONF_VOICE,
    CONF_VOLUME,
    CONF_VOLUME_MODE,
    CONF_VOLUMES,
    DEFAULT_LEAD,
    DEFAULT_VOICE,
    DEFAULT_VOLUME,
    DOMAIN,
    LEAD_CHOICES,
    VOLUME_EACH,
)
from .helpers import (
    build_settings,
    default_calendar,
    gemini_tts_entity,
    phone_services,
    speaker_candidates,
)

WEEKDAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAYS_HE = ["יום שני", "יום שלישי", "יום רביעי", "יום חמישי", "יום שישי", "שבת", "יום ראשון"]


def _hebrew(hass: HomeAssistant) -> bool:
    return (hass.config.language or "").startswith("he")


class _Steps:
    """Steps shared by the setup and the options flow."""

    hass: HomeAssistant
    _opts: dict[str, Any]

    async def _when_form(self, step_id: str, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        opts = self._opts
        base = default_calendar(self.hass)
        adv = opts.get(CONF_ADVANCED) or {}
        settings = build_settings(self.hass, opts)
        plan = await self.hass.async_add_executor_job(engine.next_plan, dt_util.now(), settings)
        candle = plan.candle_lighting
        he = _hebrew(self.hass)
        day = (WEEKDAYS_HE if he else WEEKDAYS_EN)[candle.weekday()]
        labels = []
        for minutes in LEAD_CHOICES:
            at = (candle - dt.timedelta(minutes=minutes)).strftime("%H:%M")
            text = f"{minutes} דקות לפני · ההכרזה ב־{at}" if he else f"{minutes} min before · announces at {at}"
            labels.append(selector.SelectOptionDict(value=str(minutes), label=text))
        schema = vol.Schema({
            vol.Required(CONF_LEAD, default=str(opts.get(CONF_LEAD, DEFAULT_LEAD))): selector.SelectSelector(
                selector.SelectSelectorConfig(options=labels, mode=selector.SelectSelectorMode.LIST)
            ),
            vol.Required(CONF_ADVANCED): section(
                vol.Schema({
                    vol.Required(CONF_CANDLE_OFFSET, default=int(adv.get(CONF_CANDLE_OFFSET, base[CONF_CANDLE_OFFSET]))):
                        selector.NumberSelector(selector.NumberSelectorConfig(
                            min=0, max=60, step=1, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX)),
                    vol.Required(CONF_HAVDALAH_OFFSET, default=int(adv.get(CONF_HAVDALAH_OFFSET, base[CONF_HAVDALAH_OFFSET]))):
                        selector.NumberSelector(selector.NumberSelectorConfig(
                            min=0, max=90, step=1, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX)),
                    vol.Required(CONF_DIASPORA, default=bool(adv.get(CONF_DIASPORA, base[CONF_DIASPORA]))):
                        selector.BooleanSelector(),
                    vol.Required(CONF_VOICE, default=str(opts.get(CONF_VOICE, DEFAULT_VOICE))):
                        selector.TextSelector(),
                }),
                {"collapsed": True},
            ),
        })
        return self.async_show_form(  # type: ignore[attr-defined]
            step_id=step_id,
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "candle": candle.strftime("%H:%M"),
                "day": day,
                "title": plan.title if _hebrew(self.hass) else (plan.title_en or plan.title),
                "voice": self._voice_line(),
            },
        )

    def _voice_line(self) -> str:
        """Tell the user which voice will be used (the check itself is silent)."""
        found = gemini_tts_entity(self.hass) is not None
        if _hebrew(self.hass):
            return ("הקול: גוגל ג׳מיני נמצא ✓ – צריך הקראה אחת בשבוע (יש כעשר חינמיות ביום)." if found
                    else "הקול: גוגל ג׳מיני לא נמצא. בלעדיו יישלחו רק התראות לטלפון.")
        return ("Voice: Google Gemini found ✓ – needs one reading a week (about ten are free per day)." if found
                else "Voice: Google Gemini not found. Without it only phone notifications are sent.")

    def _save_when(self, user_input: dict[str, Any]) -> None:
        adv = dict(user_input.get(CONF_ADVANCED) or {})
        voice = str(adv.pop(CONF_VOICE, DEFAULT_VOICE)).strip().lower() or DEFAULT_VOICE
        self._opts[CONF_LEAD] = int(user_input[CONF_LEAD])
        self._opts[CONF_VOICE] = voice
        self._opts[CONF_ADVANCED] = {
            CONF_CANDLE_OFFSET: int(adv[CONF_CANDLE_OFFSET]),
            CONF_HAVDALAH_OFFSET: int(adv[CONF_HAVDALAH_OFFSET]),
            CONF_DIASPORA: bool(adv[CONF_DIASPORA]),
        }

    def _where_form(self, step_id: str, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        opts = self._opts
        speakers, preselect, unsupported = speaker_candidates(self.hass)
        phones = phone_services(self.hass)
        default_speakers = opts.get(CONF_SPEAKERS, preselect)
        default_phones = opts.get(CONF_PHONES, [] if speakers else list(phones))
        picker = selector.EntitySelectorConfig(domain="media_player", multiple=True)
        if speakers:
            picker["include_entities"] = sorted(set(speakers) | set(default_speakers))
        fields: dict[Any, Any] = {
            vol.Optional(CONF_SPEAKERS, default=default_speakers): selector.EntitySelector(picker),
        }
        if phones:
            fields[vol.Optional(CONF_PHONES, default=[p for p in default_phones if p in phones])] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[selector.SelectOptionDict(value=k, label=v) for k, v in phones.items()],
                    multiple=True,
                    mode=selector.SelectSelectorMode.LIST,
                )
            )
        schema = vol.Schema(fields)
        return self.async_show_form(  # type: ignore[attr-defined]
            step_id=step_id,
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "found": str(len(speakers)),
                "phones": str(len(phones)),
                "left_out": self._left_out_text(speakers, preselect),
                "not_supported": self._not_supported_text(unsupported),
            },
        )

    def _not_supported_text(self, unsupported: list[str]) -> str:
        """Name players that look like speakers but cannot play the announcement."""
        if not unsupported:
            return ""
        names = []
        for entity_id in unsupported:
            state = self.hass.states.get(entity_id)
            names.append(state.name if state else entity_id)
        joined = ", ".join(names)
        if _hebrew(self.hass):
            return (f"לא נתמכים, כי הם לא יודעים לנגן קובץ קול (למשל רמקולי אלכסה ומגברים): {joined}. "
                    "הטלפון יכול לקבל את הטקסט במקומם.")
        return (f"Not supported, because they cannot play an audio file (for example Alexa speakers and "
                f"amplifiers): {joined}. A phone notification can get the text instead.")

    def _left_out_text(self, speakers: list[str], preselect: list[str]) -> str:
        """Name the speakers that were found but not pre-selected."""
        names = []
        for entity_id in speakers:
            if entity_id in preselect:
                continue
            state = self.hass.states.get(entity_id)
            names.append(state.name if state else entity_id)
        if not names:
            return ""
        joined = ", ".join(names)
        if _hebrew(self.hass):
            return f"לא סומנו מראש, כי הם בחדרי שינה: {joined}. אפשר להוסיף אותם ברשימה."
        return f"Not pre-selected because they are in bedrooms: {joined}. You can add them in the list."

    def _check_where(self, user_input: dict[str, Any]) -> dict[str, str]:
        if not user_input.get(CONF_SPEAKERS) and not user_input.get(CONF_PHONES):
            return {"base": "nothing_selected"}
        return {}

    def _save_where(self, user_input: dict[str, Any]) -> None:
        self._opts[CONF_SPEAKERS] = list(user_input.get(CONF_SPEAKERS, []))
        self._opts[CONF_PHONES] = list(user_input.get(CONF_PHONES, []))
        self._opts[CONF_VOLUME_MODE] = VOLUME_EACH  # one slider per speaker on the next screen

    def _volume_names(self) -> dict[str, str]:
        """Field label (speaker name) -> entity id."""
        names: dict[str, str] = {}
        for entity_id in self._opts.get(CONF_SPEAKERS, []):
            state = self.hass.states.get(entity_id)
            name = state.name if state else entity_id
            while name in names:
                name += " "
            names[name] = entity_id
        return names

    def _volumes_form(self, step_id: str) -> ConfigFlowResult:
        current = self._opts.get(CONF_VOLUMES) or {}
        same = int(self._opts.get(CONF_VOLUME, DEFAULT_VOLUME))  # older entries: the old shared value
        fields = {}
        for name, entity_id in self._volume_names().items():
            fields[vol.Required(name, default=int(current.get(entity_id, same)))] = selector.NumberSelector(
                selector.NumberSelectorConfig(min=5, max=100, step=5, unit_of_measurement="%",
                                              mode=selector.NumberSelectorMode.SLIDER)
            )
        return self.async_show_form(step_id=step_id, data_schema=vol.Schema(fields))  # type: ignore[attr-defined]

    def _save_volumes(self, user_input: dict[str, Any]) -> None:
        names = self._volume_names()
        self._opts[CONF_VOLUMES] = {names[k]: int(v) for k, v in user_input.items() if k in names}

    def _needs_volumes(self) -> bool:
        return bool(self._opts.get(CONF_SPEAKERS))


class KolShabbatConfigFlow(_Steps, ConfigFlow, domain=DOMAIN):
    """Install flow."""

    VERSION = 1

    def __init__(self) -> None:
        self._opts: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> KolShabbatOptionsFlow:
        return KolShabbatOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if gemini_tts_entity(self.hass) is None:
            return await self.async_step_gemini()
        return await self.async_step_when()

    async def async_step_gemini(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Shown only when Google Gemini is missing. Submit = check again."""
        if user_input is not None and gemini_tts_entity(self.hass) is not None:
            return await self.async_step_when()
        errors = {"base": "gemini_still_missing"} if user_input is not None else None
        return self.async_show_form(step_id="gemini", data_schema=vol.Schema({}), errors=errors)

    async def async_step_when(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._save_when(user_input)
            return await self.async_step_where()
        return await self._when_form("when")

    async def async_step_where(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            errors = self._check_where(user_input)
            if errors:
                return self._where_form("where", errors)
            self._save_where(user_input)
            if self._needs_volumes():
                return await self.async_step_volumes()
            return self._finish()
        return self._where_form("where")

    async def async_step_volumes(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._save_volumes(user_input)
            return self._finish()
        return self._volumes_form("volumes")

    def _finish(self) -> ConfigFlowResult:
        title = "קול שבת" if _hebrew(self.hass) else "Kol Shabbat"
        return self.async_create_entry(title=title, data={}, options=self._opts)


class KolShabbatOptionsFlow(_Steps, OptionsFlow):
    """Change the settings later (same steps)."""

    @property
    def _opts(self) -> dict[str, Any]:  # type: ignore[override]
        if not hasattr(self, "_draft"):
            self._draft = dict(self.config_entry.options)
        return self._draft

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._save_when(user_input)
            return await self.async_step_where()
        return await self._when_form("init")

    async def async_step_where(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            errors = self._check_where(user_input)
            if errors:
                return self._where_form("where", errors)
            self._save_where(user_input)
            if self._needs_volumes():
                return await self.async_step_volumes()
            return self.async_create_entry(data=self._opts)
        return self._where_form("where")

    async def async_step_volumes(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._save_volumes(user_input)
            return self.async_create_entry(data=self._opts)
        return self._volumes_form("volumes")
