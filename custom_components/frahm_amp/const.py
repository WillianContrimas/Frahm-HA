"""Verified Frahm LAN data points."""

DOMAIN = "frahm_amp"
CONF_DEVICE_ID = "device_id"
CONF_LOCAL_KEY = "local_key"
CONF_LAST_HOST = "last_host"
CONF_EVENT_MODE = "event_mode"
CONF_POLL_INTERVAL = "poll_interval"
CONF_HEARTBEAT_INTERVAL = "heartbeat_interval"
DEFAULT_HEARTBEAT_INTERVAL = 12

DP_WAKE = 109
DP_STANDBY = 110
DP_MUTE_TOGGLE = 112
DP_VOLUME_UP = 113
DP_VOLUME_DOWN = 114
DP_EQ_NEXT = 129
SOURCE_FLAGS = {"Bluetooth": 120, "AUX": 124, "Optical": 127, "FM": 121, "USB": 122}
SELECTABLE_SOURCES = tuple(SOURCE_FLAGS)
