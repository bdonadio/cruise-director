"""Constants for Cruise Director."""

DOMAIN = "cruise_director"

CONF_ECHO_TARGETS = "echo_targets"
CONF_LOCAL_TARGETS = "local_targets"
CONF_TTS_ENTITY = "tts_entity"
CONF_PHONE_TARGETS = "phone_targets"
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

# all = speakers + phones; speakers = Echos + local speakers
TARGETS = ("all", "echos", "local", "phones", "speakers")

# Voice roles: each can use a TTS engine + voice (options "<role>_engine",
# "<role>_voice", "<role>_language"); unset means Alexa's own voice.
ROLES = ("captain", "director")
DEFAULT_ROLE = "director"

CLIP_TTL = 900  # seconds
MAX_SECONDS = 60  # recording cap; Alexa's hard limit is 240s total
MAX_TEXT = 1000
MAX_TTS_SECONDS = 180  # spoken text; leaves room for chime + outro in Alexa's 240s

# Fleet report: today's Disney Cruise Line ports, fetched at most once a day.
FLEET_SOURCE_URL = "https://disneycruiselineblog.com/current-ship-locations/"
# Ships the fleet report can be set to follow (select entity option keys);
# "random" picks one each time.
FLEET_SHIPS = ("magic", "wonder", "dream", "fantasy", "wish", "treasure", "destiny", "adventure")
FLEET_RANDOM = "random"
USER_AGENT = "CruiseDirector (Home Assistant; +https://github.com/bdonadio/cruise-director)"
