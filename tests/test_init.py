"""Tests for setup, entities, commands and errors."""

from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.lenovo_xcc.api import XccClient, XccConnectionError
from custom_components.lenovo_xcc.diagnostics import async_get_config_entry_diagnostics

from .conftest import REAL_SEND

SYSTEM = "/redfish/v1/Systems/1"
CHASSIS = "/redfish/v1/Chassis/1"
LOG = f"{SYSTEM}/LogServices/PlatformLog"


def state(hass, entry, platform, key):
    """Find a state by its unique id key."""
    entity_id = er.async_get(hass).async_get_entity_id(
        platform, "lenovo_xcc", f"{entry.unique_id}_{key}"
    )
    assert entity_id, key
    return hass.states.get(entity_id)


async def poll(hass, freezer, seconds=31):
    """Move time forward to the next poll."""
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_entities(hass, all_entities, entry, xcc):
    assert entry.state is ConfigEntryState.LOADED
    power = xcc.data[f"{CHASSIS}/Power"]["PowerControl"][0]["PowerConsumedWatts"]
    assert float(state(hass, entry, "sensor", "power").state) == power
    assert float(state(hass, entry, "sensor", "temperature_0").state) == 16
    assert float(state(hass, entry, "sensor", "fan_0").state) == 680
    assert state(hass, entry, "sensor", "active_events").state == "0"
    assert state(hass, entry, "sensor", "firmware_uefi").state == "22D-7.20"
    assert state(hass, entry, "sensor", "password_expires").state.startswith(
        "2027-03-14"
    )
    assert "Link up" in state(hass, entry, "sensor", "last_event").state
    assert state(hass, entry, "binary_sensor", "running").state == "on"
    assert state(hass, entry, "binary_sensor", "problem").state == "off"
    assert state(hass, entry, "select", "identify_led").state == "off"
    assert state(hass, entry, "select", "next_boot").state == "normal"
    assert state(hass, entry, "event", "log").state == "unknown"

    registry = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    ids = [item.unique_id for item in registry]
    assert sum(uid.endswith("_problem") and "drive" in uid for uid in ids) == 8
    assert sum("memory_" in uid and uid.endswith("_problem") for uid in ids) == 4
    active = [item for item in registry if item.disabled_by is None]
    bad = [
        item.entity_id
        for item in active
        if item.domain in ("sensor", "binary_sensor")
        and hass.states.get(item.entity_id).state in ("unknown", "unavailable")
    ]
    assert bad == []


async def test_destructive_buttons_are_disabled(hass, entry):
    registry = er.async_get(hass)
    for key in ("force_off", "force_restart", "nmi", "ac_power_cycle"):
        entity_id = registry.async_get_entity_id(
            "button", "lenovo_xcc", f"{entry.unique_id}_{key}"
        )
        assert registry.async_get(entity_id).disabled


@pytest.mark.parametrize(
    ("key", "path", "body"),
    [
        ("restart", f"{SYSTEM}/Actions/ComputerSystem.Reset", "GracefulRestart"),
        (
            "restart_controller",
            "/redfish/v1/Managers/1/Actions/Manager.Reset",
            "GracefulRestart",
        ),
    ],
)
async def test_buttons(hass, entry, xcc, key, path, body):
    entity_id = state(hass, entry, "button", key).entity_id
    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id}, blocking=True
    )
    assert xcc.writes == [("POST", path, {"ResetType": body})]


async def test_selects(hass, entry, xcc):
    for key, option in (("identify_led", "blinking"), ("next_boot", "uefi_setup")):
        entity_id = state(hass, entry, "select", key).entity_id
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": entity_id, "option": option},
            blocking=True,
        )
        assert hass.states.get(entity_id).state == option
    assert xcc.writes[1][2]["Boot"] == {
        "BootSourceOverrideEnabled": "Once",
        "BootSourceOverrideTarget": "BiosSetup",
    }


async def test_new_event_and_fault(hass, all_entities, entry, xcc, freezer):
    new = {
        **xcc.data[f"{LOG}/Entries/33"],
        "Id": "34",
        "Severity": "Critical",
        "Message": "PSU1 failed",
    }
    xcc.data[f"{LOG}/Entries/34"] = new
    xcc.data[LOG]["Oem"]["Lenovo"]["LastSeqNum"] = 34
    xcc.data[f"{SYSTEM}/LogServices/ActiveLog/Entries"]["Members"] = [new]
    xcc.data[f"{CHASSIS}/Power"]["PowerSupplies"][0]["Status"]["Health"] = "Critical"
    await poll(hass, freezer)
    event = state(hass, entry, "event", "log")
    assert event.attributes["event_type"] == "critical"
    assert event.attributes["message"] == "PSU1 failed"
    assert state(hass, entry, "sensor", "active_events").state == "1"
    assert state(hass, entry, "binary_sensor", "problem").state == "on"
    assert state(hass, entry, "binary_sensor", "psu_0_problem").state == "on"
    assert state(hass, entry, "binary_sensor", "psu_1_problem").state == "off"

    await poll(hass, freezer)
    assert state(hass, entry, "event", "log").state == event.state


async def test_energy_counts_up_and_skips_gaps(hass, entry, xcc, freezer):
    control = xcc.data[f"{CHASSIS}/Power"]["PowerControl"][0]
    control["PowerConsumedWatts"] = 120
    await poll(hass, freezer)
    before = float(state(hass, entry, "sensor", "energy").state)
    for _ in range(10):
        await poll(hass, freezer, 60)
    used = float(state(hass, entry, "sensor", "energy").state) - before
    assert used == pytest.approx(0.02, abs=0.001)

    before = float(state(hass, entry, "sensor", "energy").state)
    xcc.offline = True
    await poll(hass, freezer)
    assert state(hass, entry, "sensor", "power").state == "unavailable"
    xcc.offline = False
    await poll(hass, freezer, 4000)
    assert float(state(hass, entry, "sensor", "energy").state) == pytest.approx(
        before, abs=0.0001
    )


async def test_expired_session_logs_in_again(hass, entry, xcc, freezer):
    xcc.valid_token = "expired"
    await poll(hass, freezer)
    assert xcc.logins == 2
    assert state(hass, entry, "sensor", "power").state != "unavailable"


async def test_wrong_password_stops_after_one_try(hass, entry, xcc, freezer):
    """The XCC locks an account after repeated failures."""
    xcc.valid_token = "expired"
    xcc.password = "changed"
    await poll(hass, freezer)
    await poll(hass, freezer)
    await poll(hass, freezer)
    assert xcc.logins == 2
    assert [
        flow["context"]["source"] for flow in hass.config_entries.flow.async_progress()
    ] == ["reauth"]


async def test_command_failure_is_shown(hass, entry, xcc):
    xcc.offline = True
    entity_id = state(hass, entry, "button", "restart").entity_id
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "button", "press", {"entity_id": entity_id}, blocking=True
        )


async def test_unload_closes_session(hass, entry, xcc):
    assert xcc.sessions == 1
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert xcc.sessions == 0


async def test_server_off_at_start_retries(hass, entry, xcc):
    xcc.offline = True
    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_diagnostics_has_no_secrets(hass, entry):
    text = str(await async_get_config_entry_diagnostics(hass, entry))
    assert "secret" not in text
    assert "xcc.test" not in text
    assert "SERIAL" not in text


async def test_only_the_essentials_are_enabled(hass, entry):
    registry = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    enabled = {
        item.unique_id.removeprefix(f"{entry.unique_id}_")
        for item in registry
        if item.disabled_by is None and item.domain in ("sensor", "binary_sensor")
    }
    assert enabled == {
        "active_events",
        "energy",
        "password_expires",
        "power",
        "power_on_hours",
        "problem",
        "running",
        "temperature_1",
    }


async def test_hardware_names_the_failed_drive(hass, entry, xcc, freezer):
    path = f"{SYSTEM}/Storage/Direct_Attached_SATA/Drives/Drive.Bay_4"
    xcc.data[path]["FailurePredicted"] = True
    await poll(hass, freezer, 901)
    await poll(hass, freezer)
    hardware = state(hass, entry, "binary_sensor", "problem")
    assert hardware.state == "on"
    assert hardware.attributes["failed_parts"] == ["Drive 4"]


async def test_power_switch(hass, entry, xcc, freezer):
    entity_id = state(hass, entry, "switch", "power_switch").entity_id

    async def call(service):
        await hass.services.async_call(
            "switch", service, {"entity_id": entity_id}, blocking=True
        )

    assert hass.states.get(entity_id).state == "on"
    await call("turn_off")
    assert xcc.writes[-1][2] == {"ResetType": "GracefulShutdown"}
    await poll(hass, freezer)
    assert hass.states.get(entity_id).state == "off"
    assert state(hass, entry, "binary_sensor", "running").state == "on"

    # The operating system ignored the request, so the switch tells the truth again.
    await poll(hass, freezer, 301)
    assert hass.states.get(entity_id).state == "on"

    xcc.data[SYSTEM]["PowerState"] = "Off"
    await poll(hass, freezer)
    assert hass.states.get(entity_id).state == "off"
    await call("turn_on")
    assert xcc.writes[-1][2] == {"ResetType": "On"}
    assert hass.states.get(entity_id).state == "on"


async def test_token_never_leaves_the_xcc():
    client = XccClient(None, "xcc.test", "homeassistant", "secret")
    for path in ("@evil.test/redfish/", "https://evil.test/redfish/v1", ".evil.test/"):
        with pytest.raises(XccConnectionError):
            await REAL_SEND(client, "GET", path)
