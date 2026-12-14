"""Constants for the Lenovo XClarity Controller integration."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

DOMAIN = "lenovo_xcc"

CONF_SCAN_INTERVAL = "scan_interval"
DEFAULT_SCAN_INTERVAL = 30
MIN_SCAN_INTERVAL = 15
MAX_SCAN_INTERVAL = 600

INVENTORY_INTERVAL = timedelta(minutes=15)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.EVENT,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

LANGUAGES = {"en": "English", "da": "Dansk"}


def default_language(hass: HomeAssistant) -> str:
    """Use the language of Home Assistant when it is supported, otherwise English."""
    language = hass.config.language.split("-")[0]
    return language if language in LANGUAGES else "en"
