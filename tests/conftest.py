"""Fixtures: a fake XCC that answers with data from a real ThinkSystem ST250 V2."""

import copy
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.lenovo_xcc.api import XccClient, XccConnectionError

# The fixture below replaces this method, so keep the real one for its own test.
REAL_SEND = XccClient._send

DATA = json.loads((Path(__file__).parent / "xcc.json").read_text())
CONFIG = {
    "host": "xcc.test",
    "username": "homeassistant",
    "password": "secret",
    "verify_ssl": False,
    "language": "en",
}


def error(message_id: str) -> dict:
    """Build a Redfish error body."""
    info = [{"MessageId": f"Base.1.12.{message_id}", "Message": message_id}]
    return {"error": {"@Message.ExtendedInfo": info}}


class FakeXcc:
    """Answers requests and records every write."""

    def __init__(self) -> None:
        self.data = copy.deepcopy(DATA)
        self.writes: list[tuple] = []
        self.sessions = 0
        self.logins = 0
        self.password = "secret"
        self.valid_token: str | None = None
        self.offline = False
        self.must_change_password = False

    async def send(self, client, method, path, body=None):
        """Stand in for XccClient._send."""
        if self.offline:
            raise XccConnectionError("offline")
        if path.endswith("/SessionService/Sessions"):
            self.logins += 1
            if body["Password"] != self.password:
                return 401, error("ResourceAtUriUnauthorized"), {}
            self.sessions += 1
            self.valid_token = f"token{self.logins}"
            return 201, {}, {"X-Auth-Token": self.valid_token, "Location": f"{path}/1"}
        if client._token != self.valid_token:
            return 401, error("NoValidSession"), {}
        if method == "DELETE":
            self.sessions -= 1
            return 204, None, {}
        if self.must_change_password:
            return 403, error("PasswordChangeRequired"), {}
        if method != "GET":
            self.writes.append((method, path, body))
            if method == "PATCH":
                for key, value in body.items():
                    if isinstance(value, dict):
                        self.data[path][key].update(value)
                    else:
                        self.data[path][key] = value
            return 204, None, {}
        if path not in self.data:
            return 404, error("ResourceMissingAtURI"), {}
        return 200, copy.deepcopy(self.data[path]), {}


@pytest.fixture(autouse=True)
def _custom_integrations(xcc, enable_custom_integrations):
    """Let Home Assistant load the integration from this repo."""


@pytest.fixture
def xcc():
    """Replace the network with the fake XCC."""
    fake = FakeXcc()

    async def send(self, method, path, body=None):
        return await fake.send(self, method, path, body)

    with patch.object(XccClient, "_send", send):
        yield fake


@pytest.fixture
def all_entities():
    """Enable every entity, also those that are disabled by default."""
    with patch(
        "homeassistant.helpers.entity.Entity.entity_registry_enabled_default", True
    ):
        yield


@pytest.fixture
async def entry(hass, xcc):
    """Set up the integration."""
    entry = MockConfigEntry(
        domain="lenovo_xcc",
        data=CONFIG,
        unique_id="11111111-2222-3333-4444-555555555555",
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
