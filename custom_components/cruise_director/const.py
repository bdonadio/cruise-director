"""Constants for Cruise Director."""

DOMAIN = "cruise_director"

CONF_ECHO_TARGETS = "echo_targets"
CONF_LOCAL_TARGETS = "local_targets"
CONF_TTS_ENTITY = "tts_entity"
CONF_PUBLIC_URL = "public_url"
CONF_LOCAL_URL = "local_url"
CONF_DEFAULT_CHIME = "default_chime"
CONF_SKILL_ID = "skill_id"
CONF_TOKEN = "token"

DEFAULT_CHIME = "default"

# Everything under PUBLIC_PATH must be reachable by Amazon over HTTPS; only
# this prefix needs to be exposed (e.g. a Tailscale Funnel path handler).
API_PATH = "/api/cruise_director"
PUBLIC_PATH = f"{API_PATH}/public"

TARGETS = ("all", "echos", "local")

CLIP_TTL = 900  # seconds
MAX_SECONDS = 60  # recording cap; Alexa's hard limit is 240s total
MAX_TEXT = 1000

# Fleet report: today's Disney Cruise Line ports, fetched at most once a day.
FLEET_SOURCE_URL = "https://disneycruiselineblog.com/current-ship-locations/"
USER_AGENT = "CruiseDirector (Home Assistant; +https://github.com/bdonadio/cruise-director)"
