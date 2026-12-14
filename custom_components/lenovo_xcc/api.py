"""Async client for the Redfish API on a Lenovo XClarity Controller."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp

TIMEOUT = aiohttp.ClientTimeout(total=30)
SYSTEM = "/redfish/v1/Systems/1"
CHASSIS = "/redfish/v1/Chassis/1"
MANAGER = "/redfish/v1/Managers/1"
PLATFORM_LOG = f"{SYSTEM}/LogServices/PlatformLog"
ACTIVE_LOG = f"{SYSTEM}/LogServices/ActiveLog/Entries"


class XccError(Exception):
    """Base error for the XCC client."""


class XccAuthError(XccError):
    """The XCC rejected the credentials."""


class XccPasswordChangeRequired(XccAuthError):
    """The account must change its password before it can be used."""


class XccConnectionError(XccError):
    """The XCC could not be reached."""


class XccResponseError(XccError):
    """The XCC answered with an error status."""

    def __init__(self, status: int, message: str) -> None:
        """Store the HTTP status next to the message."""
        super().__init__(f"HTTP {status}: {message}")
        self.status = status


def _error_details(data: Any) -> tuple[str, str]:
    """Return the message id and text from a Redfish error body."""
    if not isinstance(data, dict):
        return "", "unknown error"
    info = (data.get("error") or {}).get("@Message.ExtendedInfo") or [{}]
    return info[0].get("MessageId") or "", info[0].get("Message") or "unknown error"


class XccClient:
    """Redfish client. Requests run one at a time, because the XCC is slow."""

    def __init__(
        self, session: aiohttp.ClientSession, host: str, username: str, password: str
    ) -> None:
        """Initialise the client."""
        self._session = session
        self._base = f"https://{host}"
        self._username = username
        self._password = password
        self._token: str | None = None
        self._session_path: str | None = None
        self._rejected: XccAuthError | None = None
        self._lock = asyncio.Lock()

    async def _send(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> tuple[int, Any, Any]:
        # Paths come from the XCC itself. Never let one send the token elsewhere.
        if not path.startswith("/redfish/"):
            raise XccConnectionError("The XCC returned an unexpected path")
        headers = {"Accept": "application/json"}
        if self._token:
            headers["X-Auth-Token"] = self._token
        try:
            async with self._session.request(
                method,
                f"{self._base}{path}",
                json=body,
                headers=headers,
                timeout=TIMEOUT,
            ) as resp:
                data = None
                if resp.content_type == "application/json":
                    data = await resp.json()
                return resp.status, data, resp.headers
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise XccConnectionError(
                f"{method} {path} failed: {type(err).__name__}"
            ) from err

    async def _login(self) -> None:
        # The XCC locks an account after repeated failures, so a rejected login is
        # never tried twice. A new login from the user creates a new client.
        if self._rejected is not None:
            raise self._rejected
        self._token = None
        status, data, headers = await self._send(
            "POST",
            "/redfish/v1/SessionService/Sessions",
            {"UserName": self._username, "Password": self._password},
        )
        _, message = _error_details(data)
        if status in (401, 403):
            self._rejected = XccAuthError(message)
            raise self._rejected
        if status not in (200, 201) or "X-Auth-Token" not in headers:
            raise XccResponseError(status, message)
        self._token = headers["X-Auth-Token"]
        location = headers.get("Location") or (data or {}).get("@odata.id") or ""
        self._session_path = location.removeprefix(self._base) or None

    async def request(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Send a request, logging in first or again when needed."""
        async with self._lock:
            if self._token is None:
                await self._login()
            status, data, _ = await self._send(method, path, body)
            if status == 401:
                await self._login()
                status, data, _ = await self._send(method, path, body)
        if status < 400:
            return data or {}
        message_id, message = _error_details(data)
        if message_id.endswith("PasswordChangeRequired"):
            raise XccPasswordChangeRequired(message)
        if status == 401:
            raise XccAuthError(message)
        raise XccResponseError(status, message)

    async def get(self, path: str) -> dict[str, Any]:
        """Read a resource."""
        return await self.request("GET", path)

    async def get_members(self, path: str) -> list[dict[str, Any]]:
        """Read every resource in a collection."""
        collection = await self.get(path)
        return [
            await self.get(item["@odata.id"]) for item in collection.get("Members", [])
        ]

    async def logout(self) -> None:
        """Close the session, so it does not take up a slot on the XCC."""
        async with self._lock:
            if self._token and self._session_path:
                try:
                    await self._send("DELETE", self._session_path)
                except XccConnectionError:
                    pass
            self._token = None
            self._session_path = None

    async def reset(self, reset_type: str) -> None:
        """Change the power state of the server."""
        await self.request(
            "POST", f"{SYSTEM}/Actions/ComputerSystem.Reset", {"ResetType": reset_type}
        )

    async def ac_power_cycle(self) -> None:
        """Cut and restore AC power inside the server."""
        await self.request(
            "POST",
            f"{SYSTEM}/Actions/Oem/LenovoComputerSystem.SystemReset",
            {"ResetType": "ACPowerCycle"},
        )

    async def restart_controller(self) -> None:
        """Restart the XCC. The server itself keeps running."""
        await self.request(
            "POST", f"{MANAGER}/Actions/Manager.Reset", {"ResetType": "GracefulRestart"}
        )

    async def set_indicator(self, state: str) -> None:
        """Set the blue identify LED."""
        await self.request("PATCH", SYSTEM, {"IndicatorLED": state})

    async def set_next_boot(self, target: str) -> None:
        """Choose the boot device for the next boot only."""
        enabled = "Disabled" if target == "None" else "Once"
        await self.request(
            "PATCH",
            SYSTEM,
            {
                "Boot": {
                    "BootSourceOverrideEnabled": enabled,
                    "BootSourceOverrideTarget": target,
                }
            },
        )
