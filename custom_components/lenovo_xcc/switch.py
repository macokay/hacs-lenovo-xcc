"""Power switch for the Lenovo XClarity Controller integration."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import XccConfigEntry
from .entity import XccEntity

# How long the operating system may take to stop before the switch flips back.
COMMAND_TIMEOUT = timedelta(minutes=5)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XccConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the power switch."""
    async_add_entities([XccPowerSwitch(entry)])


class XccPowerSwitch(XccEntity, SwitchEntity):
    """Turns the server on, or asks its operating system to shut down."""

    _attr_translation_key = "power"

    def __init__(self, entry: XccConfigEntry) -> None:
        """Initialise the switch."""
        super().__init__(entry, entry.runtime_data.status, "power_switch")
        self._target: bool | None = None
        self._deadline: datetime | None = None

    @property
    def is_on(self) -> bool:
        """Return the state that was asked for, until the server gets there."""
        actual = self.coordinator.data.system.get("PowerState") == "On"
        if self._target is None or self._deadline is None:
            return actual
        if actual == self._target or dt_util.utcnow() > self._deadline:
            self._target = None
            return actual
        return self._target

    async def _set_power(self, target: bool, reset_type: str) -> None:
        await self._run(self._client.reset(reset_type))
        self._target = target
        self._deadline = dt_util.utcnow() + COMMAND_TIMEOUT
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the server on."""
        await self._set_power(True, "On")

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Shut the server down cleanly."""
        await self._set_power(False, "GracefulShutdown")
