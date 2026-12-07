"""Kol Shabbat calendar and text engine.

Pure Python: depends only on hdate and the bundled story file, never on
Home Assistant, so it can be tested on its own.

Rules:
- The announcement belongs to the coming Shabbat.  Its holy period starts with
  the candle lighting of the first holy day (Friday, or earlier when Friday is
  a festival) and ends with havdalah of the last holy day (Shabbat, or later
  when Sunday is a festival).
- The announcement time is candle lighting minus the chosen lead time.
"""

from __future__ import annotations

import contextvars
import datetime as dt
import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from hdate import HDateInfo, Location, Zmanim
from hdate.translator import set_language

DATA_FILE = Path(__file__).parent / "data" / "stories_he.json"

# hdate holiday name -> story key in the data file.
HOLIDAY_STORY = {
    "rosh_hashana_i": "rosh_hashana",
    "rosh_hashana_ii": "rosh_hashana",
    "yom_kippur": "yom_kippur",
    "sukkot": "sukkot",
    "sukkot_ii": "sukkot",
    "hol_hamoed_sukkot": "hol_hamoed_sukkot",
    "hoshana_raba": "hol_hamoed_sukkot",
    "shmini_atzeret": "shmini_atzeret",
    "simchat_torah": "shmini_atzeret",
    "pesach": "pesach",
    "pesach_ii": "pesach",
    "hol_hamoed_pesach": "hol_hamoed_pesach",
    "pesach_vii": "pesach_vii",
    "pesach_viii": "pesach_viii",
    "shavuot": "shavuot",
    "shavuot_ii": "shavuot",
}

# Combined parashot are read as two stories.
COMBOS = {
    "VAYAKHEL_PEKUDEI": ("VAYAKHEL", "PEKUDEI"),
    "TAZRIA_METZORA": ("TAZRIA", "METZORA"),
    "ACHREI_MOT_KEDOSHIM": ("ACHREI_MOT", "KEDOSHIM"),
    "BEHAR_BECHUKOTAI": ("BEHAR", "BECHUKOTAI"),
    "CHUKAT_BALAK": ("CHUKAT", "BALAK"),
    "MATOT_MASEI": ("MATOT", "MASEI"),
    "NITZAVIM_VAYEILECH": ("NITZAVIM", "VAYEILECH"),
}


@lru_cache(maxsize=1)
def load_data(path: str | None = None) -> dict:
    """Load the story file (cached)."""
    with open(path or DATA_FILE, encoding="utf-8") as fh:
        return json.load(fh)


@dataclass
class Settings:
    """Where the home is and how times are computed."""

    latitude: float
    longitude: float
    timezone: str
    elevation: float = 0.0  # meters; hdate's own default is Jerusalem's 754 m
    diaspora: bool = False
    candle_offset: int = 18  # minutes before sunset
    havdalah_offset: int = 0  # minutes after sunset; 0 = when three stars appear
    lead_minutes: int = 60  # announce this long before candle lighting

    def location(self) -> Location:
        return Location(
            name="home",
            latitude=self.latitude,
            longitude=self.longitude,
            timezone=self.timezone,
            altitude=self.elevation,
            diaspora=self.diaspora,
        )


@dataclass
class Plan:
    """Everything about one coming Shabbat."""

    shabbat: dt.date
    erev: dt.date  # day of candle lighting
    last_day: dt.date  # last holy day of the period
    candle_lighting: dt.datetime
    havdalah: dt.datetime | None
    announce_at: dt.datetime
    title: str
    parasha: str | None  # hdate parasha name, e.g. MIKETZ or MATOT_MASEI
    holiday_stories: list[str] = field(default_factory=list)
    special: list[str] = field(default_factory=list)
    has_chag: bool = False
    speech: str = ""  # text for the speaker, times in words
    display: str = ""  # same text with digital times, for phones and the UI
    title_en: str = ""  # English title, for an English interface

    @property
    def key(self) -> str:
        """Stable id of this Shabbat (used to remember it was played)."""
        return self.shabbat.isoformat()


def _info(day: dt.date, diaspora: bool) -> HDateInfo:
    return HDateInfo(day, diaspora)


def _is_holy(day: dt.date, diaspora: bool) -> bool:
    info = _info(day, diaspora)
    return bool(info.is_yom_tov) or day.weekday() == 5


def holy_period(shabbat: dt.date, diaspora: bool) -> tuple[dt.date, dt.date]:
    """Return (erev, last_day) of the holy period that contains this Shabbat."""
    erev = shabbat - dt.timedelta(days=1)
    while _is_holy(erev, diaspora):
        erev -= dt.timedelta(days=1)
    last = shabbat
    while _is_holy(last + dt.timedelta(days=1), diaspora):
        last += dt.timedelta(days=1)
    return erev, last


def _localize(value: dt.datetime | None, settings: Settings) -> dt.datetime | None:
    if value is None:
        return None
    from zoneinfo import ZoneInfo

    return value.astimezone(ZoneInfo(settings.timezone))


def candle_lighting(erev: dt.date, settings: Settings) -> dt.datetime:
    z = Zmanim(
        date=erev,
        location=settings.location(),
        candle_lighting_offset=settings.candle_offset,
        havdalah_offset=settings.havdalah_offset,
    )
    value = z.candle_lighting
    if value is None:  # should not happen on a weekday erev
        raise ValueError(f"no candle lighting on {erev}")
    return _localize(value, settings)


def havdalah(last_day: dt.date, settings: Settings) -> dt.datetime | None:
    z = Zmanim(
        date=last_day,
        location=settings.location(),
        candle_lighting_offset=settings.candle_offset,
        havdalah_offset=settings.havdalah_offset,
    )
    return _localize(z.havdalah, settings)


def upcoming_shabbat(now: dt.datetime, settings: Settings) -> dt.date:
    """The Shabbat whose candle lighting is still ahead of `now`."""
    today = now.date()
    shabbat = today + dt.timedelta(days=(5 - today.weekday()) % 7)
    for _ in range(3):
        erev, _last = holy_period(shabbat, settings.diaspora)
        if candle_lighting(erev, settings) > now:
            return shabbat
        shabbat += dt.timedelta(days=7)
    return shabbat


# ---------------------------------------------------------------- special days


def _month_key(day: dt.date, diaspora: bool) -> str:
    """Month that a Rosh Chodesh day belongs to (day 30 opens the next month)."""
    hd = _info(day, diaspora).hdate
    if hd.day == 30:
        hd = _info(day + dt.timedelta(days=1), diaspora).hdate
    return hd.month.name


def _find(start: dt.date, days: int, diaspora: bool, month: str, mday: int) -> dt.date | None:
    for i in range(days + 1):
        day = start + dt.timedelta(days=i)
        hd = _info(day, diaspora).hdate
        if hd.month.name == month and hd.day == mday:
            return day
    return None


def _adar(year_info) -> str:
    return "ADAR_II" if year_info.hdate.is_leap_year() else "ADAR"


def special_keys(shabbat: dt.date, parasha: str | None, diaspora: bool) -> list[tuple[str, dict]]:
    """Special-Shabbat lines, in the order they are said."""
    info = _info(shabbat, diaspora)
    hd = info.hdate
    month = hd.month.name
    names = {h.name for h in info.holidays}
    out: list[tuple[str, dict]] = []

    if "rosh_hashana_i" in names:
        out.append(("rosh_hashana_shabbat", {}))
    if month == "TISHREI" and 3 <= hd.day <= 9:
        out.append(("shuva", {}))
    if parasha == "BESHALACH":
        out.append(("shira", {}))
    if month == "NISAN" and 8 <= hd.day <= 14:
        out.append(("hagadol", {}))
    if parasha == "DEVARIM":
        out.append(("chazon", {}))
    if parasha == "VAETCHANAN":
        out.append(("nachamu", {}))

    adar = _adar(info)
    rc_adar = _find(shabbat, 6, diaspora, adar, 1)
    if rc_adar is not None:
        out.append(("shekalim", {}))
    purim = _find(shabbat + dt.timedelta(days=1), 6, diaspora, adar, 14)
    if purim is not None:
        out.append(("zachor", {}))
    nisan1 = _find(shabbat, 6, diaspora, "NISAN", 1)
    if nisan1 is not None:
        out.append(("hachodesh", {}))
    elif _find(shabbat + dt.timedelta(days=7), 6, diaspora, "NISAN", 1) is not None:
        out.append(("para", {}))

    if "chanukah" in names:
        out.append(("chanukah", {}))
    if "rosh_chodesh" in names:
        out.append(("rosh_chodesh", {"month": _month_key(shabbat, diaspora)}))
    elif hd.day not in (30, 1):
        rc_days = []
        for i in range(1, 8):
            day = shabbat + dt.timedelta(days=i)
            dhd = _info(day, diaspora).hdate
            if dhd.day in (30, 1):
                rc_days.append(day)
            elif rc_days:
                break
        if rc_days:
            m = _month_key(rc_days[-1], diaspora)
            if m != "TISHREI":
                out.append(("mevarchim", {"month": m, "rc_days": rc_days, "shabbat": shabbat}))

    if "tisha_bav" in {h.name for h in _info(shabbat + dt.timedelta(days=1), diaspora).holidays}:
        out.append(("tisha_bav", {}))
    return out


# ---------------------------------------------------------------- text


def time_words(value: dt.datetime, data: dict) -> str:
    t = data["templates"]
    hour = data["hours"][value.hour % 12]
    m = value.minute
    if m == 0:
        return t["time_exact"].format(hour=hour)
    if m == 15:
        return t["time_quarter"].format(hour=hour)
    if m == 30:
        return t["time_half"].format(hour=hour)
    if m <= 10:
        return t["time_minutes"].format(hour=hour, minutes=data["minutes"][m])
    return t["time_long"].format(hour=hour, minutes=data["minutes"][m])


def _days_words(days: list[dt.date], shabbat: dt.date, data: dict) -> str:
    t = data["templates"]
    if len(days) == 1:
        if days[0] == shabbat + dt.timedelta(days=7):
            return t["next_shabbat"]
        return data["weekdays"][days[0].weekday()]
    plain = data["weekdays_plain"]
    return t["two_days"].format(first=plain[days[0].weekday()], second=plain[days[1].weekday()])


def _special_line(key: str, params: dict, data: dict) -> str:
    text = data["special"][key]
    fill = {}
    if "month" in params:
        fill["month"] = data["months"][params["month"]]
    if "rc_days" in params:
        fill["days"] = _days_words(params["rc_days"], params["shabbat"], data)
    return text.format(**fill) if fill else text


def _holiday_story_key(name: str, diaspora: bool) -> str | None:
    key = HOLIDAY_STORY.get(name)
    if key == "shmini_atzeret" and diaspora:
        key = "shmini_atzeret_diaspora"
    return key


HOLIDAY_EN = {
    "rosh_hashana": "Rosh Hashana",
    "yom_kippur": "Yom Kippur",
    "sukkot": "Sukkot",
    "hol_hamoed_sukkot": "Chol HaMoed Sukkot",
    "shmini_atzeret": "Shmini Atzeret",
    "shmini_atzeret_diaspora": "Shmini Atzeret",
    "pesach": "Pesach",
    "hol_hamoed_pesach": "Chol HaMoed Pesach",
    "pesach_vii": "Pesach (seventh day)",
    "pesach_viii": "Pesach (eighth day)",
    "shavuot": "Shavuot",
}


def _english(obj) -> str:
    """hdate's English name, without changing the language for anyone else."""
    def run() -> str:
        set_language("en")
        return str(obj)
    return contextvars.copy_context().run(run)


def build_plan(shabbat: dt.date, settings: Settings, data: dict | None = None) -> Plan:
    """Compute times, choose the content and write the announcement."""
    data = data or load_data()
    diaspora = settings.diaspora
    erev, last = holy_period(shabbat, diaspora)
    candles = candle_lighting(erev, settings)
    end = havdalah(last, settings)

    info = _info(shabbat, diaspora)
    parasha = info.parasha_obj.name if info.parasha_obj.name != "NONE" else None

    # Festival stories: the Shabbat itself first, then other festival days of the period.
    shabbat_story = None
    for h in info.holidays:
        key = _holiday_story_key(h.name, diaspora)
        if key:
            shabbat_story = key
            break
    before: list[str] = []
    after: list[str] = []
    has_chag = False
    day = erev + dt.timedelta(days=1)
    while day <= last:
        dinfo = _info(day, diaspora)
        if dinfo.is_yom_tov:
            has_chag = True
        if day != shabbat and dinfo.is_yom_tov:
            for h in dinfo.holidays:
                key = _holiday_story_key(h.name, diaspora)
                if key and key not in before + after and key != shabbat_story:
                    (before if day < shabbat else after).append(key)
                    break
        day += dt.timedelta(days=1)

    stories: list[str] = []  # ("p:KEY" or "h:key")
    if shabbat_story:
        stories.append("h:" + shabbat_story)
        parasha_used = None
    else:
        parasha_used = parasha
        if parasha in COMBOS:
            stories += ["p:" + k for k in COMBOS[parasha]]
        elif parasha:
            stories.append("p:" + parasha)
        # Neighbouring festival days: only next to a single parasha (keeps it short).
        if parasha not in COMBOS:
            stories = ["h:" + k for k in before] + stories + ["h:" + k for k in after]

    special = special_keys(shabbat, parasha, diaspora)

    # Title for the UI.
    if shabbat_story:
        title = data["holidays"][shabbat_story]["name"]
    elif parasha in COMBOS:
        a, b = COMBOS[parasha]
        title = "פרשת {} {}".format(data["parashot"][a]["name"], data["parashot"][b]["name"])
    elif parasha:
        title = "פרשת " + data["parashot"][parasha]["name"]
    else:
        title = data["templates"]["greeting"].rstrip("!")
    if shabbat_story:
        title_en = HOLIDAY_EN.get(shabbat_story, "Shabbat Shalom")
    elif parasha:
        title_en = "Parashat " + _english(info.parasha_obj)
    else:
        title_en = "Shabbat Shalom"

    t = data["templates"]

    def compose(time_fmt) -> str:
        if has_chag:
            parts = [t["greeting_chag"]]
        elif shabbat_story and shabbat_story.startswith("hol_hamoed"):
            parts = [t["greeting_moed"]]
        else:
            parts = [t["greeting"]]
        parts += [_special_line(k, p, data) for k, p in special]
        if parasha_used in COMBOS:
            a, b = COMBOS[parasha_used]
            parts.append(t["double_intro"].format(
                first=data["parashot"][a]["name"], second=data["parashot"][b]["name"]))
        for s in stories:
            kind, key = s.split(":", 1)
            parts.append(data["parashot"][key]["text"] if kind == "p" else data["holidays"][key]["text"])
        parts.append(t["candles"].format(day=data["weekdays"][erev.weekday()], time=time_fmt(candles)))
        if end is not None:
            if last == shabbat:
                parts.append(t["havdalah_shabbat"].format(time=time_fmt(end)))
            else:
                parts.append(t["havdalah_chag"].format(
                    day=data["weekdays"][last.weekday()], time=time_fmt(end)))
        parts.append(t["closing_chag"] if has_chag else t["closing"])
        return " ".join(p.strip() for p in parts if p)

    return Plan(
        shabbat=shabbat,
        erev=erev,
        last_day=last,
        candle_lighting=candles,
        havdalah=end,
        announce_at=candles - dt.timedelta(minutes=settings.lead_minutes),
        title=title,
        parasha=parasha,
        holiday_stories=[s.split(":", 1)[1] for s in stories if s.startswith("h:")],
        special=[k for k, _ in special],
        has_chag=has_chag,
        speech=compose(lambda v: time_words(v, data)),
        display=compose(lambda v: v.strftime("%H:%M")),
        title_en=title_en,
    )


def next_plan(now: dt.datetime, settings: Settings, data: dict | None = None) -> Plan:
    """Plan for the Shabbat whose candle lighting is still ahead."""
    return build_plan(upcoming_shabbat(now, settings), settings, data)


def upcoming_plans(now: dt.datetime, settings: Settings, weeks: int = 6, data: dict | None = None) -> list[Plan]:
    first = upcoming_shabbat(now, settings)
    return [build_plan(first + dt.timedelta(days=7 * i), settings, data) for i in range(weeks)]
