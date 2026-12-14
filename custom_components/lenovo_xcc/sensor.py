"""Sensors for the Lenovo XClarity Controller integration."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    REVOLUTIONS_PER_MINUTE,
    EntityCategory,
    UnitOfDataRate,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import XccConfigEntry, XccInventory, XccStatus
from .entity import XccEntity

MAX_ENERGY_GAP = 900

# Everything else is created disabled, and can be turned on one by one.
ENABLED_BY_DEFAULT = {
    "active_events",
    "cpu_temperature",
    "password_expires",
    "power",
    "power_on_hours",
}
DIAGNOSTIC = EntityCategory.DIAGNOSTIC
MEASUREMENT = SensorStateClass.MEASUREMENT


@dataclass(frozen=True, kw_only=True)
class XccSensorDescription(SensorEntityDescription):
    """Describes a sensor. `value` gets the coordinator data."""

    value: Callable[[Any], Any]
    attributes: Callable[[Any], dict[str, Any]] | None = None
    part: str | None = None


def _power_control(status: XccStatus, word: str) -> Any:
    """Read the power use of the whole server, the CPU or the memory."""
    for control in status.power.get("PowerControl", []):
        if word in control.get("Name", ""):
            return control.get("PowerConsumedWatts")
    return None


def _lenovo(resource: dict[str, Any]) -> dict[str, Any]:
    return (resource.get("Oem") or {}).get("Lenovo") or {}


def _timestamp(value: str | None) -> datetime | None:
    return dt_util.parse_datetime(value) if value else None


def event_attributes(event: dict[str, Any] | None) -> dict[str, Any]:
    """Return the useful parts of a log entry."""
    if not event:
        return {}
    return {
        "message": (event.get("Message") or "").strip(),
        "severity": event.get("Severity"),
        "code": _lenovo(event).get("CommonEventID"),
        "created": event.get("Created"),
    }


STATUS_SENSORS: tuple[XccSensorDescription, ...] = (
    XccSensorDescription(
        key="power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=MEASUREMENT,
        value=lambda s: _power_control(s, "Server"),
    ),
    XccSensorDescription(
        key="cpu_power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=MEASUREMENT,
        value=lambda s: _power_control(s, "CPU"),
    ),
    XccSensorDescription(
        key="memory_power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=MEASUREMENT,
        value=lambda s: _power_control(s, "Memory"),
    ),
    XccSensorDescription(
        key="system_status",
        entity_category=DIAGNOSTIC,
        value=lambda s: _lenovo(s.system).get("SystemStatus"),
    ),
    XccSensorDescription(
        key="power_on_hours",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=DIAGNOSTIC,
        value=lambda s: _lenovo(s.system).get("TotalPowerOnHours"),
    ),
    XccSensorDescription(
        key="reboots",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=DIAGNOSTIC,
        value=lambda s: _lenovo(s.system).get("NumberOfReboots"),
    ),
    XccSensorDescription(
        key="active_events",
        state_class=MEASUREMENT,
        value=lambda s: len(s.active_events),
        attributes=lambda s: {
            "events": [event_attributes(event) for event in s.active_events[:20]]
        },
    ),
    XccSensorDescription(
        key="last_event",
        entity_category=DIAGNOSTIC,
        value=lambda s: event_attributes(s.last_event).get("message", "")[:255] or None,
        attributes=lambda s: event_attributes(s.last_event),
    ),
)

INVENTORY_SENSORS: tuple[XccSensorDescription, ...] = (
    *(
        XccSensorDescription(
            key=f"firmware_{name}",
            entity_category=DIAGNOSTIC,
            value=lambda i, name=name: i.firmware.get(name, {}).get("Version"),
            attributes=lambda i, name=name: {
                "release_date": i.firmware.get(name, {}).get("ReleaseDate")
            },
        )
        for name in ("xcc", "uefi", "lxpm")
    ),
    XccSensorDescription(
        key="password_expires",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=DIAGNOSTIC,
        value=lambda i: _timestamp(i.account.get("PasswordExpiration")),
    ),
)


def _find(items: list[dict[str, Any]], path: str) -> dict[str, Any]:
    """Find a resource again by its Redfish path."""
    return next((item for item in items if item.get("@odata.id") == path), {})


def _status_parts(status: XccStatus) -> list[XccSensorDescription]:
    """Build sensors for each temperature, fan, voltage and power supply."""
    sensors = []
    for item in status.thermal.get("Temperatures", []):
        if (item.get("Status") or {}).get("State") == "Absent":
            continue
        # The DTS sensor counts degrees below the throttling point, so it is not a temperature.
        distance = item.get("Name", "").endswith("DTS")
        name = item["Name"].removesuffix(" DTS").removesuffix(" Temp")
        kind = "temperature"
        if distance:
            kind = "throttle_distance"
        elif name == "Ambient":
            kind = "ambient_temperature"
        elif name.startswith("CPU "):
            kind = "cpu_temperature"
        sensors.append(
            XccSensorDescription(
                key=f"temperature_{item['MemberId']}",
                translation_key=kind,
                part=part_number(name),
                device_class=None if distance else SensorDeviceClass.TEMPERATURE,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                state_class=MEASUREMENT,
                entity_category=DIAGNOSTIC if distance else None,
                value=lambda s, path=item["@odata.id"]: _find(
                    s.thermal.get("Temperatures", []), path
                ).get("ReadingCelsius"),
                attributes=lambda s, path=item["@odata.id"]: {
                    "warning_limit": _find(s.thermal.get("Temperatures", []), path).get(
                        "UpperThresholdNonCritical"
                    ),
                    "critical_limit": _find(
                        s.thermal.get("Temperatures", []), path
                    ).get("UpperThresholdCritical"),
                },
            )
        )
    for item in status.thermal.get("Fans", []):
        sensors.append(
            XccSensorDescription(
                key=f"fan_{item['MemberId']}",
                translation_key="fan",
                part=part_number(item["Name"].removesuffix(" Tach")),
                native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
                state_class=MEASUREMENT,
                value=lambda s, path=item["@odata.id"]: _find(
                    s.thermal.get("Fans", []), path
                ).get("Reading"),
            )
        )
    for item in status.power.get("Voltages", []):
        sensors.append(
            XccSensorDescription(
                key=f"voltage_{item['MemberId']}",
                translation_key=(
                    "battery_voltage" if "Battery" in item["Name"] else "voltage"
                ),
                part=item["Name"].removeprefix("SysBrd "),
                device_class=SensorDeviceClass.VOLTAGE,
                native_unit_of_measurement=UnitOfElectricPotential.VOLT,
                state_class=MEASUREMENT,
                entity_category=DIAGNOSTIC,
                value=lambda s, path=item["@odata.id"]: _find(
                    s.power.get("Voltages", []), path
                ).get("ReadingVolts"),
            )
        )
    for item in status.power.get("PowerSupplies", []):
        for key, field, device_class, unit in (
            (
                "psu_input_power",
                "PowerInputWatts",
                SensorDeviceClass.POWER,
                UnitOfPower.WATT,
            ),
            (
                "psu_output_power",
                "PowerOutputWatts",
                SensorDeviceClass.POWER,
                UnitOfPower.WATT,
            ),
            (
                "psu_input_voltage",
                "LineInputVoltage",
                SensorDeviceClass.VOLTAGE,
                UnitOfElectricPotential.VOLT,
            ),
            ("psu_efficiency", "EfficiencyPercent", None, PERCENTAGE),
        ):
            sensors.append(
                XccSensorDescription(
                    key=f"{key}_{item['MemberId']}",
                    translation_key=key,
                    part=part_number(item["Name"]),
                    device_class=device_class,
                    native_unit_of_measurement=unit,
                    state_class=MEASUREMENT,
                    entity_category=DIAGNOSTIC,
                    value=lambda s, path=item["@odata.id"], field=field: _find(
                        s.power.get("PowerSupplies", []), path
                    ).get(field),
                )
            )
    return sensors


def part_number(name: str) -> str:
    """Return the number in a name such as "Fan 2", so the rest can be translated."""
    number = re.search(r"\d+$", name)
    return number.group() if number else name


def part_key(resource: dict[str, Any]) -> str:
    """Make a stable key from a Redfish path, unique across storage controllers."""
    return "_".join(resource["@odata.id"].split("/")[-3:]).replace(".", "_").lower()


def _inventory_parts(inventory: XccInventory) -> list[XccSensorDescription]:
    """Build sensors for each drive and network port."""
    sensors = []
    for drive in inventory.drives:
        path = drive["@odata.id"]
        name = part_number(drive["PhysicalLocation"]["PartLocation"]["ServiceLabel"])
        # Drives on the onboard SATA controller report neither temperature nor wear.
        if _lenovo(drive).get("Temperature") is not None:
            sensors.append(
                XccSensorDescription(
                    key=f"{part_key(drive)}_temperature",
                    translation_key="drive_temperature",
                    part=name,
                    device_class=SensorDeviceClass.TEMPERATURE,
                    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                    state_class=MEASUREMENT,
                    value=lambda i, path=path: _lenovo(_find(i.drives, path)).get(
                        "Temperature"
                    ),
                )
            )
        if drive.get("PredictedMediaLifeLeftPercent") is not None:
            sensors.append(
                XccSensorDescription(
                    key=f"{part_key(drive)}_life",
                    translation_key="drive_life",
                    part=name,
                    native_unit_of_measurement=PERCENTAGE,
                    state_class=MEASUREMENT,
                    entity_category=DIAGNOSTIC,
                    value=lambda i, path=path: _find(i.drives, path).get(
                        "PredictedMediaLifeLeftPercent"
                    ),
                )
            )
    for port in inventory.ports:
        sensors.append(
            XccSensorDescription(
                key=f"port_{port['_adapter']}_{port['Id']}_speed",
                translation_key="port_speed",
                part=port["Id"],
                device_class=SensorDeviceClass.DATA_RATE,
                native_unit_of_measurement=UnitOfDataRate.GIGABITS_PER_SECOND,
                entity_category=DIAGNOSTIC,
                value=lambda i, path=port["@odata.id"]: (
                    _find(i.ports, path).get("CurrentSpeedGbps") or 0
                ),
            )
        )
    return sensors


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XccConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    data = entry.runtime_data
    async_add_entities(
        [
            *(
                XccSensor(entry, data.status, description)
                for description in (*STATUS_SENSORS, *_status_parts(data.status.data))
            ),
            *(
                XccSensor(entry, data.inventory, description)
                for description in (
                    *INVENTORY_SENSORS,
                    *_inventory_parts(data.inventory.data),
                )
            ),
            XccEnergySensor(entry, data.status, "energy"),
        ]
    )


class XccSensor(XccEntity, SensorEntity):
    """A value read from the XCC."""

    entity_description: XccSensorDescription

    def __init__(
        self, entry: XccConfigEntry, coordinator: Any, description: XccSensorDescription
    ) -> None:
        """Initialise the sensor."""
        super().__init__(entry, coordinator, description.key)
        self.entity_description = description
        self._attr_translation_key = description.translation_key or description.key
        self._attr_entity_registry_enabled_default = (
            self._attr_translation_key in ENABLED_BY_DEFAULT
        )
        if description.part is not None:
            self._attr_translation_placeholders = {"part": description.part}

    @property
    def native_value(self) -> Any:
        """Return the current value."""
        return self.entity_description.value(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the attributes, if this sensor has any."""
        if self.entity_description.attributes is None:
            return None
        return self.entity_description.attributes(self.coordinator.data)


class XccEnergySensor(XccEntity, RestoreSensor):
    """Energy use, summed from the power readings. The XCC has no counter of its own."""

    _attr_translation_key = "energy"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2

    _last_time: datetime | None = None
    _last_power: float | None = None

    async def async_added_to_hass(self) -> None:
        """Continue from the total before the restart."""
        await super().async_added_to_hass()
        last = await self.async_get_last_sensor_data()
        self._attr_native_value = (
            float(last.native_value) if last and last.native_value is not None else 0.0
        )
        self._add_reading()

    def _add_reading(self) -> None:
        now = dt_util.utcnow()
        power = None
        if self.coordinator.last_update_success:
            power = _power_control(self.coordinator.data, "Server")
        if (
            power is not None
            and self._last_power is not None
            and self._last_time is not None
        ):
            seconds = (now - self._last_time).total_seconds()
            # Do not guess what the server used during a long gap.
            if seconds <= MAX_ENERGY_GAP:
                self._attr_native_value += (
                    (power + self._last_power) / 2 * seconds / 3_600_000
                )
        self._last_time = now
        self._last_power = power

    @callback
    def _handle_coordinator_update(self) -> None:
        self._add_reading()
        super()._handle_coordinator_update()
