"""Tests for the config, reauth and options flows."""

import json
from pathlib import Path

from homeassistant.data_entry_flow import FlowResultType

from .conftest import CONFIG

COMPONENT = Path(__file__).parent.parent / "custom_components" / "lenovo_xcc"


async def start(hass, data):
    """Submit the first step."""
    flow = await hass.config_entries.flow.async_init(
        "lenovo_xcc", context={"source": "user"}
    )
    return await hass.config_entries.flow.async_configure(flow["flow_id"], data)


async def test_setup(hass, xcc):
    result = await start(hass, CONFIG)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "ThinkSystem ST250 V2"


async def test_errors(hass, xcc):
    result = await start(hass, {**CONFIG, "password": "wrong"})
    assert result["errors"] == {"base": "invalid_auth"}
    xcc.must_change_password = True
    result = await start(hass, CONFIG)
    assert result["errors"] == {"base": "password_change_required"}
    xcc.offline = True
    result = await start(hass, CONFIG)
    assert result["errors"] == {"base": "cannot_connect"}
    assert xcc.sessions <= 1


async def test_same_server_twice(hass, entry):
    result = await start(hass, CONFIG)
    assert result["reason"] == "already_configured"


async def test_reauth(hass, entry, xcc):
    xcc.password = "new"
    flow = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"username": "homeassistant", "password": "new"}
    )
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert entry.data["password"] == "new"
    assert entry.data["host"] == "xcc.test"


async def test_reconfigure(hass, entry, xcc):
    async def submit(data):
        flow = await entry.start_reconfigure_flow(hass)
        return await hass.config_entries.flow.async_configure(flow["flow_id"], data)

    new = {
        "host": "new.test",
        "username": "homeassistant",
        "verify_ssl": False,
        "language": "da",
    }
    result = await submit({**new, "password": "wrong"})
    assert result["errors"] == {"base": "invalid_auth"}
    assert entry.data["host"] == "xcc.test"

    result = await submit(new)
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.data["host"] == "new.test"
    assert entry.data["password"] == "secret"


async def test_language(hass, entry, xcc):
    def names():
        return {
            state.attributes["friendly_name"].removeprefix("ThinkSystem ST250 V2 ")
            for state in hass.states.async_all()
        }

    assert {"Power", "CPU 1 temperature", "Identify light"} <= names()
    before = set(hass.states.async_entity_ids())
    hass.config_entries.async_update_entry(entry, data={**CONFIG, "language": "da"})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert {"Strømforbrug", "CPU 1 temperatur", "Tænd/sluk"} <= names()
    assert set(hass.states.async_entity_ids()) == before


async def test_default_language(hass, xcc):
    for system, expected in (("da", "da"), ("en-GB", "en"), ("de", "en")):
        hass.config.language = system
        flow = await hass.config_entries.flow.async_init(
            "lenovo_xcc", context={"source": "user"}
        )
        key = next(key for key in flow["data_schema"].schema if key == "language")
        assert key.description == {"suggested_value": expected}


async def test_options(hass, entry):
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        flow["flow_id"], {"scan_interval": 60}
    )
    await hass.async_block_till_done()
    assert entry.runtime_data.status.update_interval.total_seconds() == 60


def test_translations_match():
    def keys(value, path=""):
        if not isinstance(value, dict):
            return {path}
        return {key for k, v in value.items() for key in keys(v, f"{path}/{k}")}

    strings = json.loads((COMPONENT / "strings.json").read_text())
    for language in ("en", "da"):
        text = json.loads((COMPONENT / "translations" / f"{language}.json").read_text())
        assert keys(text) == keys(strings)
