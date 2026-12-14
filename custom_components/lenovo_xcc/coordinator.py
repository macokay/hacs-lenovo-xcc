"""Coordinators for the Lenovo XClarity Controller integration."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    ACTIVE_LOG,
    CHASSIS,
    MANAGER,
    PLATFORM_LOG,
    SYSTEM,
    XccAuthError,
    XccClient,
    XccError,
    XccResponseError,
)
from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN, INVENTORY_INTERVAL

_LOGGER = logging.getLogger(__name__)

MAX_NEW_EVENTS = 20
FIRMWARE = {"BMC-Primary": "xcc", "UEFI": "uefi", "LXPM": "lxpm"}


@dataclass
class XccStatus:
    """Values that change often."""

    system: dict[str, Any]
    power: dict[str, Any]
    thermal: dict[str, Any]
    active_events: list[dict[str, Any]]
    last_event: dict[str, Any] | None
    new_events: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class XccInventory:
    """Hardware and firmware, which rarely change."""

    manager: dict[str, Any]
    storage: list[dict[str, Any]]
    drives: list[dict[str, Any]]
    memory: list[dict[str, Any]]
    processors: list[dict[str, Any]]
    ports: list[dict[str, Any]]
    firmware: dict[str, dict[str, Any]]
    account: dict[str, Any]


@dataclass
class XccRuntimeData:
    """Objects that live as long as the config entry is loaded."""

    client: XccClient
    status: XccStatusCoordinator
    inventory: XccInventoryCoordinator
    names: dict[str, str]


type XccConfigEntry = ConfigEntry[XccRuntimeData]


class _XccCoordinator[T](DataUpdateCoordinator[T]):
    """Shared error handling."""

    config_entry: XccConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: XccConfigEntry,
        client: XccClient,
        name: str,
        interval: timedelta,
    ) -> None:
        """Initialise the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {name}",
            update_interval=interval,
        )
        self.client = client

    async def _fetch(self) -> T:
        raise NotImplementedError

    async def _async_update_data(self) -> T:
        try:
            return await self._fetch()
        except XccAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except XccError as err:
            raise UpdateFailed(str(err)) from err


class XccStatusCoordinator(_XccCoordinator[XccStatus]):
    """Polls power, temperatures, fans and events."""

    def __init__(
        self, hass: HomeAssistant, entry: XccConfigEntry, client: XccClient
    ) -> None:
        """Initialise the coordinator."""
        seconds = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(hass, entry, client, "status", timedelta(seconds=seconds))
        self._last_sequence: int | None = None
        self._last_event: dict[str, Any] | None = None

    async def _fetch(self) -> XccStatus:
        system = await self.client.get(SYSTEM)
        power = await self.client.get(f"{CHASSIS}/Power")
        thermal = await self.client.get(f"{CHASSIS}/Thermal")
        active = (await self.client.get(ACTIVE_LOG)).get("Members", [])
        new_events = await self._fetch_new_events()
        return XccStatus(system, power, thermal, active, self._last_event, new_events)

    async def _fetch_new_events(self) -> list[dict[str, Any]]:
        """Return events logged since the last poll. The first poll only finds the starting point."""
        log = await self.client.get(PLATFORM_LOG)
        sequence = ((log.get("Oem") or {}).get("Lenovo") or {}).get("LastSeqNum")
        previous = self._last_sequence
        if sequence is None or sequence == previous:
            return []
        if previous is None:
            first = sequence
        else:
            # A lower number than last time means that the log was cleared.
            start = previous if sequence > previous else 0
            first = max(start + 1, sequence - MAX_NEW_EVENTS + 1)

        events = []
        for number in range(first, sequence + 1):
            try:
                events.append(await self.client.get(f"{PLATFORM_LOG}/Entries/{number}"))
            except XccResponseError as err:
                if err.status != 404:
                    raise
        self._last_sequence = sequence
        if events:
            self._last_event = events[-1]
        return events if previous is not None else []


class XccInventoryCoordinator(_XccCoordinator[XccInventory]):
    """Polls drives, memory, processors, network ports and firmware."""

    def __init__(
        self, hass: HomeAssistant, entry: XccConfigEntry, client: XccClient
    ) -> None:
        """Initialise the coordinator."""
        super().__init__(hass, entry, client, "inventory", INVENTORY_INTERVAL)

    async def _fetch(self) -> XccInventory:
        client = self.client
        storage = await client.get_members(f"{SYSTEM}/Storage")
        drives = [
            await client.get(link["@odata.id"])
            for unit in storage
            for link in unit.get("Drives", [])
        ]
        ports = []
        for adapter in await client.get_members(f"{CHASSIS}/NetworkAdapters"):
            if link := (adapter.get("Ports") or {}).get("@odata.id"):
                ports += [
                    {**port, "_adapter": adapter.get("Id")}
                    for port in await client.get_members(link)
                ]
        return XccInventory(
            manager=await client.get(MANAGER),
            storage=storage,
            drives=drives,
            memory=await client.get_members(f"{SYSTEM}/Memory"),
            processors=await client.get_members(f"{SYSTEM}/Processors"),
            ports=ports,
            firmware=await self._fetch_firmware(),
            account=await self._fetch_account(),
        )

    async def _fetch_firmware(self) -> dict[str, dict[str, Any]]:
        firmware = {}
        for item, key in FIRMWARE.items():
            try:
                firmware[key] = await self.client.get(
                    f"/redfish/v1/UpdateService/FirmwareInventory/{item}"
                )
            except XccResponseError as err:
                _LOGGER.debug("No firmware information for %s: %s", item, err)
        return firmware

    async def _fetch_account(self) -> dict[str, Any]:
        """Find the account that this integration logs in with."""
        username = self.config_entry.data["username"]
        try:
            accounts = await self.client.get_members(
                "/redfish/v1/AccountService/Accounts"
            )
        except XccResponseError as err:
            _LOGGER.debug("Cannot read accounts: %s", err)
            return {}
        return next(
            (account for account in accounts if account.get("UserName") == username), {}
        )
