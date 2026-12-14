"""Diagnostics for the Lenovo XClarity Controller integration."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .coordinator import XccConfigEntry

REDACT = {
    "host",
    "username",
    "password",
    "UserName",
    "HostName",
    "SerialNumber",
    "SystemBoardSerialNumber",
    "UUID",
    "ServiceEntryPointUUID",
    "AssociatedMACAddresses",
    "PhysicalPortMacAddress",
    "DurableName",
    "SNMP",
    "Message",
    "MessageArgs",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: XccConfigEntry
) -> dict[str, Any]:
    """Return the data behind the entities, without personal details."""
    return async_redact_data(
        {
            "entry": dict(entry.data),
            "options": dict(entry.options),
            "status": asdict(entry.runtime_data.status.data),
            "inventory": asdict(entry.runtime_data.inventory.data),
        },
        REDACT,
    )
