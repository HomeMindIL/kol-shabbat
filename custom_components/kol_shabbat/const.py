"""Constants for Kol Shabbat."""

DOMAIN = "kol_shabbat"

CONF_LEAD = "lead_minutes"
CONF_SPEAKERS = "speakers"
CONF_PHONES = "phones"
CONF_VOLUME_MODE = "volume_mode"
CONF_VOLUME = "volume"
CONF_VOLUMES = "volumes"
CONF_ADVANCED = "advanced"
CONF_CANDLE_OFFSET = "candle_offset"
CONF_HAVDALAH_OFFSET = "havdalah_offset"
CONF_DIASPORA = "diaspora"
CONF_VOICE = "voice"

LEAD_CHOICES = [15, 30, 45, 60, 90, 120]
DEFAULT_LEAD = 60
DEFAULT_VOLUME = 40
DEFAULT_VOICE = "sulafat"
VOLUME_SAME = "same"
VOLUME_EACH = "each"

GEMINI_DOMAIN = "google_generative_ai_conversation"
JEWISH_CALENDAR_DOMAIN = "jewish_calendar"
TTS_LANGUAGE = "he-IL"

# Prepare the audio the day before candle lighting, after the Gemini daily quota resets.
PREPARE_HOUR = 12
RETRY_MINUTES = 120
# Never start an announcement this close to candle lighting.
LAST_CALL_MINUTES = 2

# Media player platforms that are TVs or remotes, not speakers: never pre-selected.
NOT_SPEAKER_PLATFORMS = {
    "androidtv",
    "androidtv_remote",
    "apple_tv",
    "braviatv",
    "dlna_dmr",
    "kodi",
    "lg_netcast",
    "philips_js",
    "playstation_network",
    "plex",
    "ps4",
    "roku",
    "samsungtv",
    "spotify",
    "universal",
    "vizio",
    "webostv",
    "xbox",
}
# Media players that show up as speakers but cannot play an audio file from
# Home Assistant.  They are listed on the setup screen as "not supported".
NO_AUDIO_FILE_PLATFORMS = {
    "alexa_media",  # Alexa Media Player: Echo devices only speak text in Alexa's own voice
    "alexa_devices",
}

# Google Cast does not mark TVs as TVs.  Cast devices whose name or model
# looks like a TV or a video dongle are offered but not pre-selected.
TV_WORDS = ("tv", "uhd", "oled", "qled", "crystal", "bravia", "chromecast", "shield", "projector")

BEDROOM_WORDS = ("bedroom", "שינה", "kids", "ילדים", "nursery")

SIGNAL_UPDATE = f"{DOMAIN}_update"
