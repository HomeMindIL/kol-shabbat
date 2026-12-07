"""Tests for the pure-Python engine (no Home Assistant needed)."""

import datetime as dt
import importlib.util
import re
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from hdate import HDateInfo
from hdate.parasha import Parasha

ENGINE = Path(__file__).parents[1] / "custom_components" / "kol_shabbat" / "engine.py"
spec = importlib.util.spec_from_file_location("kol_shabbat_engine", ENGINE)
engine = importlib.util.module_from_spec(spec)
sys.modules["kol_shabbat_engine"] = engine
spec.loader.exec_module(engine)

TZ = "Asia/Jerusalem"
ISRAEL = engine.Settings(latitude=32.0853, longitude=34.7818, timezone=TZ, diaspora=False, candle_offset=20)
NYC = engine.Settings(latitude=40.7128, longitude=-74.006, timezone="America/New_York", diaspora=True)
DATA = engine.load_data()
HEBREW = re.compile(r"[\u0590-\u05FF]")
LATIN = re.compile(r"[A-Za-z]")


def saturdays(start: dt.date, end: dt.date):
    day = start + dt.timedelta(days=(5 - start.weekday()) % 7)
    while day <= end:
        yield day
        day += dt.timedelta(days=7)


def plan(day: str, settings=ISRAEL):
    return engine.build_plan(dt.date.fromisoformat(day), settings)


# ------------------------------------------------------------------ data file


def test_every_parasha_has_a_story():
    names = {p.name for p in Parasha} - {"NONE"}
    for name in names:
        if name in engine.COMBOS:
            for part in engine.COMBOS[name]:
                assert part in DATA["parashot"], part
        else:
            assert name in DATA["parashot"], name
    assert len(DATA["parashot"]) == 54


def test_stories_shape():
    for key, story in DATA["parashot"].items():
        words = len(story["text"].split())
        assert 40 <= words <= 60, (key, words)
        assert story["text"].startswith("פרשת " + story["name"] + "."), key
        assert not LATIN.search(story["text"]), key
        assert re.match(r"^(Genesis|Exodus|Leviticus|Numbers|Deuteronomy) \d+:\d+-\d+:\d+$", story["ref"]), key
    for key, story in DATA["holidays"].items():
        assert 35 <= len(story["text"].split()) <= 60, key
    assert set(engine.HOLIDAY_STORY.values()) <= set(DATA["holidays"])


def test_minutes_words():
    assert len(DATA["minutes"]) == 60
    assert DATA["minutes"][21] == "עשרים ואחת"
    assert DATA["minutes"][40] == "ארבעים"


# ------------------------------------------------------------------ times


@pytest.mark.parametrize(
    "hh,mm,expected",
    [
        (16, 20, "ארבע ועשרים"),
        (17, 5, "חמש וחמש דקות"),
        (16, 15, "ארבע ורבע"),
        (18, 30, "שש וחצי"),
        (19, 0, "שבע"),
        (17, 21, "חמש ועשרים ואחת"),
        (12, 45, "שתים עשרה וארבעים וחמש"),
    ],
)
def test_time_words(hh, mm, expected):
    assert engine.time_words(dt.datetime(2026, 1, 1, hh, mm), DATA) == expected


def test_announce_time_and_order():
    p = plan("2026-12-12")
    assert p.erev == dt.date(2026, 12, 11)
    assert p.announce_at == p.candle_lighting - dt.timedelta(minutes=60)
    assert p.candle_lighting < p.havdalah
    assert p.candle_lighting.tzinfo is not None
    assert str(p.candle_lighting.tzinfo) == TZ
    # Winter in Tel Aviv: candles between 16:00 and 16:40.
    assert dt.time(16, 0) <= p.candle_lighting.time() <= dt.time(16, 40)


def test_upcoming_shabbat_rolls_after_candle_lighting():
    p = plan("2026-12-12")
    before = p.candle_lighting - dt.timedelta(minutes=1)
    after = p.candle_lighting + dt.timedelta(minutes=1)
    assert engine.upcoming_shabbat(before, ISRAEL) == dt.date(2026, 12, 12)
    assert engine.upcoming_shabbat(after, ISRAEL) == dt.date(2026, 12, 19)
    sunday = dt.datetime(2026, 12, 13, 9, 0, tzinfo=ZoneInfo(TZ))
    assert engine.upcoming_shabbat(sunday, ISRAEL) == dt.date(2026, 12, 19)


# ------------------------------------------------------------------ whole years


@pytest.mark.parametrize("settings", [ISRAEL, NYC], ids=["israel", "diaspora"])
def test_six_years_build(settings):
    for sat in saturdays(dt.date(2025, 1, 1), dt.date(2030, 12, 31)):
        p = engine.build_plan(sat, settings)
        assert p.announce_at < p.candle_lighting
        assert p.havdalah is not None and p.havdalah > p.candle_lighting, sat
        assert (p.shabbat - p.erev).days in (1, 2, 3), sat
        assert not re.search(r"\d", p.speech), (sat, p.speech)
        assert re.search(r"\d\d:\d\d", p.display)
        assert not LATIN.search(p.speech), sat
        assert "{" not in p.speech and "}" not in p.speech, sat
        words = len(p.speech.split())
        assert 15 <= words <= 175, (sat, words)
        assert p.title


def _hebrew_year_shabbatot(year: int, settings):
    start = HDateInfo(dt.date(2000, 1, 1)).hdate.replace(year=year, month=engine_months("TISHREI"), day=1).to_gdate()
    end = HDateInfo(dt.date(2000, 1, 1)).hdate.replace(year=year + 1, month=engine_months("TISHREI"), day=1).to_gdate()
    return [engine.build_plan(s, settings) for s in saturdays(start, end - dt.timedelta(days=1))]


def engine_months(name):
    from hdate.hebrew_date import Months

    return Months[name]


@pytest.mark.parametrize("year", [5786, 5787, 5788, 5789, 5790])
@pytest.mark.parametrize("settings", [ISRAEL, NYC], ids=["israel", "diaspora"])
def test_special_shabbatot_once_a_year(year, settings):
    plans = _hebrew_year_shabbatot(year, settings)
    counts = {}
    for p in plans:
        for k in p.special:
            counts[k] = counts.get(k, 0) + 1
    for key in ("shuva", "shira", "hagadol", "chazon", "nachamu", "shekalim", "zachor", "para", "hachodesh"):
        assert counts.get(key) == 1, (year, key, counts)
    leap = HDateInfo(plans[0].shabbat).hdate.is_leap_year()
    assert counts.get("mevarchim") == (12 if leap else 11), (year, counts)
    assert 1 <= counts.get("chanukah", 0) <= 2


# ------------------------------------------------------------------ festivals


def test_rosh_hashana_on_shabbat():
    p = plan("2026-09-12")
    assert p.holiday_stories == ["rosh_hashana"]
    assert "rosh_hashana_shabbat" in p.special
    assert p.has_chag and p.speech.startswith("שבת שלום וחג שמח!")
    assert p.last_day == dt.date(2026, 9, 13)  # second day of Rosh Hashana
    assert "צאת השבת והחג ביום ראשון" in p.speech


def test_three_day_block():
    # Rosh Hashana Thursday-Friday 2024, then Shabbat Shuva.
    p = plan("2024-10-05")
    assert p.erev == dt.date(2024, 10, 2)
    assert "shuva" in p.special
    assert p.holiday_stories == ["rosh_hashana"]
    assert "הדלקת הנרות ביום רביעי" in p.speech
    assert p.speech.index("ראש השנה.") < p.speech.index("פרשת ")


def test_sukkot_and_shmini_atzeret():
    assert plan("2026-09-26").holiday_stories == ["sukkot"]
    israel = plan("2026-10-03")
    assert israel.holiday_stories == ["shmini_atzeret"]
    diaspora = plan("2026-10-03", NYC)
    assert diaspora.holiday_stories == ["shmini_atzeret_diaspora"]
    assert diaspora.last_day == dt.date(2026, 10, 4)  # Simchat Torah on Sunday


def test_chol_hamoed_greeting():
    p = plan("2025-10-11")
    assert p.holiday_stories == ["hol_hamoed_sukkot"]
    assert p.speech.startswith("שבת שלום ומועדים לשמחה!")
    assert not p.has_chag


def test_yom_kippur_on_shabbat():
    assert plan("2024-10-12").holiday_stories == ["yom_kippur"]


def test_pesach_on_sunday_adds_story_after_parasha():
    p = plan("2025-04-12")
    assert "hagadol" in p.special
    assert p.holiday_stories == ["pesach"]
    assert p.parasha is not None
    assert p.speech.index("פרשת ") < p.speech.index("חג הפסח.")
    assert p.last_day == dt.date(2025, 4, 13)


def test_pesach_on_shabbat():
    p = plan("2029-03-31")
    assert p.holiday_stories == ["pesach"]


def test_shavuot_second_day_diaspora():
    assert plan("2026-05-23", NYC).holiday_stories == ["shavuot"]


# ------------------------------------------------------------------ combos and lines


def test_double_parasha():
    p = plan("2025-07-26")
    assert p.parasha == "MATOT_MASEI"
    assert "שתי פרשות" in p.speech
    assert "פרשת מטות." in p.speech and "פרשת מסעי." in p.speech
    assert "rosh_chodesh" in p.special
    assert "mevarchim" not in p.special
    assert "ראש חודש אב" in p.speech


def test_tisha_bav_postponed():
    p = plan("2025-08-02")
    assert "chazon" in p.special and "tisha_bav" in p.special


def test_mevarchim_line_names_the_days():
    plans = _hebrew_year_shabbatot(5787, ISRAEL)
    lines = [p.speech for p in plans if "mevarchim" in p.special]
    assert all("ראש החודש יחול" in s for s in lines)
    assert any("בימים" in s for s in lines)  # some months have two days


def test_chanukah_reminder():
    plans = _hebrew_year_shabbatot(5787, ISRAEL)
    assert any("נרות החנוכה" in p.speech for p in plans)


def test_elevation_is_used_not_jerusalem_default():
    """hdate's Location defaults to Jerusalem's 754 m; sea-level homes set sunset minutes earlier."""
    low = engine.Settings(latitude=32.0853, longitude=34.7818, timezone=TZ, elevation=0)
    high = engine.Settings(latitude=32.0853, longitude=34.7818, timezone=TZ, elevation=754)
    a = engine.build_plan(dt.date(2026, 12, 12), low)
    b = engine.build_plan(dt.date(2026, 12, 12), high)
    assert a.candle_lighting.strftime("%H:%M") == "16:19"
    assert a.havdalah.strftime("%H:%M") == "17:17"
    assert b.candle_lighting > a.candle_lighting


def test_english_title():
    settings = engine.Settings(latitude=32.0853, longitude=34.7818, timezone=TZ)
    assert engine.build_plan(dt.date(2026, 12, 12), settings).title_en == "Parashat Miketz"
    expected = {
        dt.date(2027, 4, 24): "Chol HaMoed Pesach",
        dt.date(2027, 7, 31): "Parashat Matot-Masei",
        dt.date(2027, 10, 2): "Rosh Hashana",
        dt.date(2027, 10, 23): "Shmini Atzeret",
    }
    for day, title in expected.items():
        assert engine.build_plan(day, settings).title_en == title
