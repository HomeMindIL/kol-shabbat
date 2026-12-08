"""Home Assistant tests: setup flow, entities, phone push."""

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant import config_entries  # noqa: E402
from homeassistant.core import HomeAssistant, ServiceCall  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from homeassistant.helpers import entity_registry as er  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402

from custom_components.kol_shabbat.const import DOMAIN  # noqa: E402


@pytest.fixture
async def home(hass: HomeAssistant):
    hass.config.latitude = 32.0853
    hass.config.longitude = 34.7818
    await hass.config.async_set_time_zone("Asia/Jerusalem")
    hass.config.country = "IL"
    return hass


def add_gemini(hass: HomeAssistant) -> str:
    entry = er.async_get(hass).async_get_or_create("tts", "google_generative_ai_conversation", "gemini_tts")
    return entry.entity_id


def add_phone(hass: HomeAssistant, calls: list):
    async def handler(call: ServiceCall):
        calls.append(call.data)

    hass.services.async_register("notify", "mobile_app_test_phone", handler)


async def test_flow_asks_for_gemini_when_missing(home):
    result = await home.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "gemini"
    result = await home.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["errors"] == {"base": "gemini_still_missing"}
    add_gemini(home)
    result = await home.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["step_id"] == "when"


async def test_full_flow_creates_entry(home):
    add_gemini(home)
    calls: list = []
    add_phone(home, calls)
    result = await home.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["step_id"] == "when"
    assert result["description_placeholders"]["candle"].count(":") == 1
    result = await home.config_entries.flow.async_configure(result["flow_id"], {
        "lead_minutes": "30",
        "advanced": {"candle_offset": 20, "havdalah_offset": 0, "diaspora": False, "voice": "Sulafat"},
    })
    assert result["step_id"] == "where"
    # Nothing chosen -> error.
    bad = await home.config_entries.flow.async_configure(result["flow_id"], {
        "speakers": [], "phones": []})
    assert bad["errors"] == {"base": "nothing_selected"}
    result = await home.config_entries.flow.async_configure(result["flow_id"], {
        "speakers": [], "phones": ["mobile_app_test_phone"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    opts = result["options"]
    assert opts["lead_minutes"] == 30
    assert opts["voice"] == "sulafat"
    assert opts["advanced"]["candle_offset"] == 20
    assert opts["phones"] == ["mobile_app_test_phone"]
    await home.async_block_till_done()

    states = {s.entity_id: s for s in home.states.async_all() if s.entity_id.split(".")[1].startswith("kol_shabbat")}
    assert any(e.startswith("sensor.") and "next_announcement" in e for e in states), list(states)
    portion = next(s for e, s in states.items() if "portion" in e or "this_week" in e)
    assert "text" in portion.attributes and portion.attributes["text"].startswith("שבת שלום")

    # Play now: the phone gets the text even without a voice.
    button = next(e for e in states if e.startswith("button."))
    await home.services.async_call("button", "press", {"entity_id": button}, blocking=True)
    await home.async_block_till_done()
    assert calls and calls[0]["message"].startswith("שבת שלום")
    assert calls[0]["title"] == portion.state


async def test_single_instance(home):
    MockConfigEntry(domain=DOMAIN, options={"phones": ["x"]}).add_to_hass(home)
    result = await home.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT


async def test_switch_turns_schedule_off(home):
    add_gemini(home)
    entry = MockConfigEntry(domain=DOMAIN, options={"phones": [], "speakers": [], "lead_minutes": 60})
    entry.add_to_hass(home)
    assert await home.config_entries.async_setup(entry.entry_id)
    await home.async_block_till_done()
    switch = next(s.entity_id for s in home.states.async_all("switch"))
    assert home.states.get(switch).state == "on"
    await home.services.async_call("switch", "turn_off", {"entity_id": switch}, blocking=True)
    assert home.states.get(switch).state == "off"
    sensor = next(s for s in home.states.async_all("sensor") if "upcoming" in s.attributes)
    assert sensor.state == "unknown"
    assert len(sensor.attributes["upcoming"]) == 6
    assert await home.config_entries.async_unload(entry.entry_id)


async def test_options_flow(home):
    add_gemini(home)
    entry = MockConfigEntry(domain=DOMAIN, options={"phones": [], "speakers": ["media_player.x"], "lead_minutes": 60})
    entry.add_to_hass(home)
    assert await home.config_entries.async_setup(entry.entry_id)
    await home.async_block_till_done()
    result = await home.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "init"
    result = await home.config_entries.options.async_configure(result["flow_id"], {
        "lead_minutes": "90",
        "advanced": {"candle_offset": 18, "havdalah_offset": 0, "diaspora": False, "voice": "sulafat"},
    })
    assert result["step_id"] == "where"
    assert [str(k) for k in result["data_schema"].schema] == ["speakers"]  # no phone app -> no phone field
    result = await home.config_entries.options.async_configure(result["flow_id"], {
        "speakers": ["media_player.x"]})
    assert result["step_id"] == "volumes"  # speakers chosen -> one slider each, no "same/each" choice
    result = await home.config_entries.options.async_configure(result["flow_id"], {"media_player.x": 55})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["lead_minutes"] == 90
    assert entry.options["volumes"] == {"media_player.x": 55}
    await home.async_block_till_done()


# ---------------------------------------------------------------- schedule and playback

import datetime as dt  # noqa: E402
from unittest.mock import AsyncMock, patch  # noqa: E402

from homeassistant.util import dt as dt_util  # noqa: E402
from pytest_homeassistant_custom_component.common import async_fire_time_changed  # noqa: E402

FRIDAY_CANDLES = dt.datetime(2026, 12, 11, 16, 17, tzinfo=dt.timezone(dt.timedelta(hours=2)))  # Tel Aviv, offset 20


async def _setup(hass, options, freezer, at):
    freezer.move_to(at)
    entry = MockConfigEntry(domain=DOMAIN, options={"lead_minutes": 60, "speakers": [], "phones": [],
                                                    "advanced": {"candle_offset": 20}, **options})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_announces_on_time_once(home, freezer):
    calls: list = []
    add_phone(home, calls)
    entry = await _setup(home, {"phones": ["mobile_app_test_phone"]}, freezer,
                         FRIDAY_CANDLES - dt.timedelta(hours=2))
    plan = entry.runtime_data.plan
    assert plan.candle_lighting == FRIDAY_CANDLES
    assert calls == []
    freezer.move_to(plan.announce_at + dt.timedelta(seconds=1))
    async_fire_time_changed(home)
    await home.async_block_till_done()
    assert len(calls) == 1
    # A restart in the same window does not repeat it.
    await home.config_entries.async_reload(entry.entry_id)
    freezer.tick(dt.timedelta(seconds=30))
    async_fire_time_changed(home)
    await home.async_block_till_done()
    assert len(calls) == 1


async def test_catch_up_before_candles_only(home, freezer):
    calls: list = []
    add_phone(home, calls)
    # Home Assistant was off at announce time and comes back 20 minutes before candle lighting.
    await _setup(home, {"phones": ["mobile_app_test_phone"]}, freezer, FRIDAY_CANDLES - dt.timedelta(minutes=20))
    freezer.tick(dt.timedelta(seconds=15))
    async_fire_time_changed(home)
    await home.async_block_till_done()
    assert len(calls) == 1


async def test_never_after_candle_lighting(home, freezer):
    calls: list = []
    add_phone(home, calls)
    entry = await _setup(home, {"phones": ["mobile_app_test_phone"]}, freezer,
                         FRIDAY_CANDLES - dt.timedelta(minutes=1))
    freezer.tick(dt.timedelta(seconds=15))
    async_fire_time_changed(home)
    await home.async_block_till_done()
    assert calls == []
    # After candle lighting the plan moves to next week.
    freezer.move_to(FRIDAY_CANDLES + dt.timedelta(minutes=2))
    async_fire_time_changed(home)
    await home.async_block_till_done()
    assert entry.runtime_data.plan.shabbat == dt.date(2026, 12, 19)


async def test_speaker_volume_is_restored(home, freezer):
    home.states.async_set("media_player.kitchen", "playing",
                          {"volume_level": 0.2, "supported_features": 0, "friendly_name": "Kitchen"})
    entry = await _setup(home, {"speakers": ["media_player.kitchen"], "volume": 40}, freezer,
                         FRIDAY_CANDLES - dt.timedelta(hours=5))
    manager = entry.runtime_data
    recorded = AsyncMock(return_value=True)
    with (
        patch.object(manager, "media_source_id", return_value="media-source://tts/test"),
        patch("custom_components.kol_shabbat.manager.async_get_media_source_audio",
              AsyncMock(return_value=("mp3", b"0" * 400000))),
        patch("custom_components.kol_shabbat.player._call", recorded),
        patch("custom_components.kol_shabbat.player.asyncio.sleep", AsyncMock()),
    ):
        await manager.async_announce(manual=True)
    steps = [(c.args[2], c.args[3]) for c in recorded.call_args_list]
    services = [s for s, _ in steps]
    assert services == ["volume_set", "play_media", "volume_set"]
    assert steps[0][1]["volume_level"] == 0.4
    assert steps[1][1]["media_content_id"] == "media-source://tts/test"
    assert steps[2][1]["volume_level"] == 0.2
    assert manager.audio_status == "ready"
    assert manager.plan.key not in manager.played  # manual play does not cancel Friday's


async def test_sonos_snapshot_group_restore(home, freezer):
    for name in ("living", "dining"):
        home.states.async_set(f"media_player.{name}", "paused", {"volume_level": 0.3, "supported_features": 0})
    entry = await _setup(home, {"speakers": ["media_player.living", "media_player.dining"],
                                "volume_mode": "each", "volumes": {"media_player.living": 50}, "volume": 30},
                         freezer, FRIDAY_CANDLES - dt.timedelta(hours=5))
    manager = entry.runtime_data
    recorded = AsyncMock(return_value=True)
    with (
        patch.object(manager, "media_source_id", return_value="media-source://tts/test"),
        patch("custom_components.kol_shabbat.manager.async_get_media_source_audio",
              AsyncMock(return_value=("mp3", b"0" * 400000))),
        patch("custom_components.kol_shabbat.player.is_sonos", return_value=True),
        patch("custom_components.kol_shabbat.player._call", recorded),
        patch("custom_components.kol_shabbat.player.asyncio.sleep", AsyncMock()),
    ):
        await manager.async_announce(manual=True)
    steps = [(c.args[1] + "." + c.args[2], c.args[3]) for c in recorded.call_args_list]
    names = [s for s, _ in steps]
    assert names[0] == "sonos.snapshot" and names[-1] == "sonos.restore"
    assert "media_player.join" in names and names.count("media_player.play_media") == 1
    volumes = {d["entity_id"]: d["volume_level"] for s, d in steps if s == "media_player.volume_set"}
    assert volumes == {"media_player.living": 0.5, "media_player.dining": 0.3}


async def test_bedroom_speaker_named_and_picker_limited(home):
    add_gemini(home)
    reg = er.async_get(home)
    living = reg.async_get_or_create("media_player", "sonos", "living", suggested_object_id="living_speaker")
    bed = reg.async_get_or_create("media_player", "sonos", "bed", suggested_object_id="bedroom_speaker")
    tv = reg.async_get_or_create("media_player", "samsungtv", "tv", suggested_object_id="living_tv")
    home.states.async_set(bed.entity_id, "idle", {"friendly_name": "Bedroom Speaker"})
    result = await home.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await home.config_entries.flow.async_configure(result["flow_id"], {
        "lead_minutes": "60",
        "advanced": {"candle_offset": 18, "havdalah_offset": 0, "diaspora": False, "voice": "sulafat"},
    })
    assert result["step_id"] == "where"
    assert "Bedroom Speaker" in result["description_placeholders"]["left_out"]
    schema = result["data_schema"].schema
    speakers_key = next(k for k in schema if str(k) == "speakers")
    assert speakers_key.default() == [living.entity_id]
    include = schema[speakers_key].config["include_entities"]
    assert tv.entity_id not in include and bed.entity_id in include


async def test_times_show_day_and_hour(home, freezer):
    entry = await _setup(home, {}, freezer, FRIDAY_CANDLES - dt.timedelta(days=2))
    states = {s.attributes.get("timestamp"): s.state for s in home.states.async_all("sensor")}
    plan = entry.runtime_data.plan
    assert states[FRIDAY_CANDLES.isoformat()] == "Friday 16:17"
    assert states[plan.havdalah.isoformat()] == "Saturday " + plan.havdalah.strftime("%H:%M")
    assert states[plan.announce_at.isoformat()] == "Friday 15:17"
    home.config.language = "he"
    entry.runtime_data._notify()
    await home.async_block_till_done()
    states = {s.attributes.get("timestamp"): s.state for s in home.states.async_all("sensor")}
    assert states[FRIDAY_CANDLES.isoformat()] == "שישי 16:17"


async def test_quota_error_is_explained(home, freezer):
    add_gemini(home)
    entry = await _setup(home, {}, freezer, FRIDAY_CANDLES - dt.timedelta(days=3))
    manager = entry.runtime_data
    created: list = []
    with (
        patch.object(manager, "media_source_id", return_value="media-source://tts/test"),
        patch("custom_components.kol_shabbat.manager.async_get_media_source_audio",
              AsyncMock(side_effect=Exception("429 RESOURCE_EXHAUSTED. You exceeded your current quota"))),
        patch("custom_components.kol_shabbat.manager.persistent_notification.async_create",
              lambda hass, msg, title, nid: created.append((msg, title))),
    ):
        assert not await manager.async_prepare()
    await home.async_block_till_done()
    assert manager.audio_status == "quota"
    msg, title = created[0]
    assert "quota" in msg and "10:00" in msg and title == "Kol Shabbat"
    assert "Phones got the text" not in msg  # prepared ahead of time, nothing was sent yet
    voice = next(s for s in home.states.async_all("sensor") if s.attributes.get("options")
                 and "quota" in s.attributes["options"])
    assert voice.state == "quota"


async def test_error_text_hides_keys(home, freezer):
    add_gemini(home)
    entry = await _setup(home, {}, freezer, FRIDAY_CANDLES - dt.timedelta(days=3))
    manager = entry.runtime_data
    fake = "AIza" + "x" * 35
    created: list = []
    with (
        patch.object(manager, "media_source_id", return_value="media-source://tts/test"),
        patch("custom_components.kol_shabbat.manager.async_get_media_source_audio",
              AsyncMock(side_effect=Exception(f"400 API key not valid: {fake} url=https://g.example/v1?key={fake}&a=1"))),
        patch("custom_components.kol_shabbat.manager.persistent_notification.async_create",
              lambda hass, msg, title, nid: created.append(msg)),
    ):
        assert not await manager.async_prepare()
    assert manager.audio_status == "error"
    assert fake not in manager.audio_error and "key=***" in manager.audio_error
    assert all(fake not in m for m in created)


async def test_gemini_not_loaded_is_missing_voice(home, freezer):
    add_gemini(home)  # registered, but no TTS provider is loaded
    entry = await _setup(home, {}, freezer, FRIDAY_CANDLES - dt.timedelta(days=3))
    manager = entry.runtime_data
    assert not await manager.async_prepare()
    assert manager.audio_status == "missing_voice"


async def test_speaker_types(home):
    """Sonos, Google Cast, HEOS and HomePod are offered; Alexa, amplifiers and Apple TV are not."""
    from homeassistant.components.media_player import MediaPlayerEntityFeature as F  # noqa: PLC0415
    from homeassistant.helpers import device_registry as dr  # noqa: PLC0415

    from custom_components.kol_shabbat.helpers import speaker_candidates  # noqa: PLC0415

    reg = er.async_get(home)
    devices = dr.async_get(home)
    apple_entry = MockConfigEntry(domain="apple_tv")
    apple_entry.add_to_hass(home)
    play = int(F.PLAY_MEDIA | F.VOLUME_SET)

    def player(platform, uid, name, features, state="idle", model=None):
        device_id = None
        if model:
            device_id = devices.async_get_or_create(
                config_entry_id=apple_entry.entry_id, identifiers={(platform, uid)}, model=model, name=name).id
        ent = reg.async_get_or_create("media_player", platform, uid, suggested_object_id=uid, device_id=device_id)
        attrs = {"friendly_name": name}
        if features is not None:
            attrs["supported_features"] = features
        home.states.async_set(ent.entity_id, state, attrs)
        return ent.entity_id

    sonos = player("sonos", "kitchen", "Kitchen", play)
    sonos_off = player("sonos", "patio", "Patio", None, state="unavailable")
    cast = player("cast", "nest", "Nest Mini", play | int(F.MEDIA_ANNOUNCE))
    heos = player("heos", "heos", "HEOS", play)
    homepod = player("apple_tv", "homepod", "HomePod", play, model="HomePod mini")
    apple_tv = player("apple_tv", "appletv", "Apple TV", play, model="Apple TV 4K")
    denon = player("denonavr", "avr", "Denon AVR", int(F.VOLUME_SET | F.SELECT_SOURCE))
    cast_tv = player("cast", "crystal", '50" Crystal UHD', play)
    echo = player("alexa_media", "echo", "Echo Dot", play)

    speakers, preselect, unsupported = speaker_candidates(home)
    assert set(speakers) == {sonos, sonos_off, cast, heos, homepod, cast_tv}
    assert set(unsupported) == {denon, echo}
    assert apple_tv not in speakers + unsupported
    assert set(preselect) == set(speakers) - {cast_tv}  # a Cast TV is offered, not pre-selected

    # The setup screen names the unsupported ones.
    add_gemini(home)
    result = await home.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await home.config_entries.flow.async_configure(result["flow_id"], {
        "lead_minutes": "60",
        "advanced": {"candle_offset": 18, "havdalah_offset": 0, "diaspora": False, "voice": "sulafat"},
    })
    text = result["description_placeholders"]["not_supported"]
    assert "Echo Dot" in text and "Denon AVR" in text and "Kitchen" not in text


async def test_announce_mode_used_when_supported(home, freezer):
    """Google Cast and other players with announce support duck the music instead of stopping it."""
    from homeassistant.components.media_player import MediaPlayerEntityFeature as F  # noqa: PLC0415

    home.states.async_set("media_player.nest", "playing", {
        "volume_level": 0.5, "friendly_name": "Nest",
        "supported_features": int(F.PLAY_MEDIA | F.VOLUME_SET | F.MEDIA_ANNOUNCE)})
    entry = await _setup(home, {"speakers": ["media_player.nest"], "volume": 30}, freezer,
                         FRIDAY_CANDLES - dt.timedelta(hours=5))
    manager = entry.runtime_data
    recorded = AsyncMock(return_value=True)
    with (
        patch.object(manager, "media_source_id", return_value="media-source://tts/test"),
        patch("custom_components.kol_shabbat.manager.async_get_media_source_audio",
              AsyncMock(return_value=("mp3", b"0" * 400000))),
        patch("custom_components.kol_shabbat.player._call", recorded),
        patch("custom_components.kol_shabbat.player.asyncio.sleep", AsyncMock()),
    ):
        await manager.async_announce(manual=True)
    play = next(c.args[3] for c in recorded.call_args_list if c.args[2] == "play_media")
    assert play["announce"] is True
    restore = [c.args[3] for c in recorded.call_args_list if c.args[2] == "volume_set"][-1]
    assert restore["volume_level"] == 0.5
