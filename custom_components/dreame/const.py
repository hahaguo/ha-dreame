"""Constants for Dreame Vacuum integration."""
from homeassistant.const import Platform

DOMAIN = "dreame"

# Config keys
CONF_HOST = "host"
CONF_TOKEN = "token"
CONF_USER_ID = "user_id"
CONF_PASSWORD = "password"
CONF_NAME = "name"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_ACCOUNT_TYPE = "account_type"
CONF_USERNAME = "username"
CONF_COUNTRY = "country"
CONF_DID = "did"
CONF_MAC = "mac"
CONF_MODEL = "model"
CONF_BIND_DOMAIN = "bind_domain"
CONF_VERSION = "version"

ACCOUNT_TYPE_LOCAL = "local"
ACCOUNT_TYPE_DREAME = "dreame"

COUNTRY_OPTIONS = {
    "cn": "中国 (CN)",
    "us": "美国 (US)",
    "eu": "欧洲 (EU)",
    "ru": "俄罗斯 (RU)",
    "sg": "新加坡 (SG)",
    "kr": "韩国 (KR)",
    "by": "白俄罗斯 (BY)",
}

DEFAULT_SCAN_INTERVAL = 5

# Platforms
PLATFORMS = [
    Platform.VACUUM,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SELECT,
    Platform.SWITCH,
    Platform.NUMBER,
    Platform.TIME,
]

# Vacuum states
STATE_IDLE = "idle"
STATE_CLEANING = "cleaning"
STATE_PAUSED = "paused"
STATE_RETURNING = "returning"
STATE_DOCKED = "docked"
STATE_ERROR = "error"
STATE_SLEEPING = "sleeping"
STATE_MOPPING = "mopping"
STATE_MAPPING = "mapping"

# Fan speeds
FAN_SPEEDS = ["Quiet", "Standard", "Strong", "Turbo"]

# Water flow levels
WATER_FLOW = ["Low", "Medium", "High"]

# Cleaning modes
CLEANING_MODES = [
    "Auto",
    "Edge",
    "Spot",
    "Sweep",
    "Mop",
    "Sweep&Mop",
]

# Device info
MANUFACTURER = "Dreame"
DEFAULT_NAME = "Dreame Vacuum"

# Attributes
ATTR_DEVICE_MAC = "device_mac"
ATTR_DEVICE_MODEL = "device_model"
ATTR_FW_VERSION = "firmware_version"
ATTR_SID = "sid"
ATTR_WIFI_SSID = "wifi_ssid"
ATTR_WIFI_RSSI = "wifi_rssi"
ATTR_BATTERY = "battery_level"
ATTR_AREA = "area"
ATTR_TOTAL_AREA = "total_area"
ATTR_TIME = "time"
ATTR_ERROR = "error_code"
ATTR_MAIN_BRUSH = "main_brush_life"
ATTR_SIDE_BRUSH = "side_brush_life"
ATTR_FILTER = "filter_life"
ATTR_MOP_PAD = "mop_pad_life"
ATTR_CLEANING_DAYS = "cleaning_days"
ATTR_CLEANING_TIMES = "cleaning_times"
ATTR_CLEANING_TOTAL_AREA = "cleaning_total_area"
ATTR_CLEANING_TOTAL_TIME = "cleaning_total_time"
ATTR_DUSTBIN_PRESENT = "dustbin_present"
ATTR_WATER_TANK_PRESENT = "water_tank_present"
ATTR_MOP_ATTACHED = "mop_attached"
ATTR_IS_LOCATED = "is_located"
ATTR_MAP_SAVED = "map_saved"
ATTR_MAP_NUMBER = "map_number"
ATTR_CURRENT_MAP = "current_map"

# Error codes
ERROR_NO_ERROR = 0
ERROR_CODE_MAP = {
    0: "No Error",
    1: "Wheel stuck",
    2: "Low battery",
    3: "Dustbin full",
    4: "Dustbin removed",
    5: "Brush stuck",
    6: "Brush removed",
    7: "Cannot reach target",
    8: "Lidar stuck",
    9: "Lidar blocked",
    10: "Lidar error",
    11: "Filter blocked",
    12: "Filter removed",
    13: "Low water",
    14: "Water tank removed",
    15: "Mop pad not installed",
    16: "No space for map",
    18: "Auto-dustbin full",
    19: "Charging issue",
    20: "Lost connection",
    21: "Device blocked",
}

# Model specific models
DREAME_MODELS = [
    "dreame.vacuum.p2008",  # F9
    "dreame.vacuum.p2028",  # D9
    "dreame.vacuum.p2036",  # Z10 Pro
    "dreame.vacuum.p2038",  # L10 Pro
    "dreame.vacuum.p2041",  # L10s Pro
    "dreame.vacuum.p2042o",  # L10s+ Pro
    "dreame.vacuum.p2150a",  # L10s Ultra
    "dreame.vacuum.p2150o",  # L10s Ultra
    "dreame.vacuum.p2150",  # L10s Ultra
    "dreame.vacuum.p2029",  # W10
    "dreame.vacuum.p2029g",  # W10
    "dreame.vacuum.p2114o",  # W10
    "dreame.vacuum.p2114a",  # W10 Pro
    "dreame.vacuum.p2143",  # H12
    "dreame.vacuum.p2143g",  # H12
    "dreame.vacuum.p2157",  # H12 Max
]
