"""Constants for the Tapo IR Lite integration."""
from __future__ import annotations

from typing import Final

from homeassistant.const import Platform

DOMAIN: Final = "tapo_ir_lite"
INTEGRATION_VERSION: Final = "0.1.0"

PLATFORMS: list[Platform] = [
    Platform.BUTTON,
    Platform.CLIMATE,
    Platform.REMOTE,
    Platform.SENSOR,
]

# Config entry data keys.
CONF_TPLINK_ENTRY_ID: Final = "tplink_entry_id"

# Options keys.
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_NAME_OVERRIDES: Final = "name_overrides"

# How often to re-read the core TP-Link coordinator's cached data (seconds).
# This never triggers extra hub traffic; the core integration owns polling.
DEFAULT_SCAN_INTERVAL: Final = 60
MIN_SCAN_INTERVAL: Final = 30

# Bounds for remote.send_command so a typo cannot transmit for minutes.
MAX_REPEATS: Final = 20
MAX_DELAY_SECS: Final = 5.0
MAX_TOTAL_SENDS: Final = 30

# Manufacturer/model strings shown in the device registry.
MANUFACTURER: Final = "TP-Link"
HUB_MODEL: Final = "Tapo IR Hub (H1xx)"
REMOTE_MODEL: Final = "IR Remote profile"
IR_CATEGORY: Final = "ir.remote"

REPAIR_SHARED_PARENT_UNAVAILABLE: Final = "shared_parent_unavailable"
