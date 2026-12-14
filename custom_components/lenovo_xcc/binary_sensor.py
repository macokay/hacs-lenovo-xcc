"""Binary sensors for the Lenovo XClarity Controller integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import XccConfigEntry, XccInventory, XccStatus
from .entity import XccEntity
from .sensor import _find, part_key, part_number

DIAGNOSTIC = EntityCategory.DIAGNOSTIC
PROBLEM = BinarySensorDeviceClass.PROBLEM

# The hardware sensor covers every part, so the sensors per part are disabled.
ENABLED_BY_DEFAULT = {"running"}


@dataclass(frozen=True, kw_only=True)
class XccBinarySensorDescription(BinarySensorEntityDescription):
    """Describes a binary sensor. `value` gets the coordinator data."""

    value: Callable[[Any], bool | None]
    attributes: Callable[[Any], dict[str, Any]] | None = None
    part: str | None = None


def _problem(resource: dict[str, Any]) -> bool | None:
    """Return True when a part is unhealthy, and None when it does not say."""
    status = resource.get("Status") or {}
    health = status.get("HealthRollup") or status.get("Health")
    return None if health is None else health != "OK"


def _drive_problem(drive: dict[str, Any]) -> bool | None:
    return True if drive.get("FailurePredicted") else _problem(drive)


STATUS_SENSORS: tuple[XccBinarySensorDescription, ...] = (
    XccBinarySensorDescription(
        key="running",
        device_class=BinarySensorDeviceClass.RUNNING,
        value=lambda s: s.system.get("PowerState") == "On",
    ),
    XccBinarySensorDescription(
        key="psu_redundancy",
        device_class=PROBLEM,
        value=lambda s: _problem((s.power.get("Redundancy") or [{}])[0]),
    ),
)


def _status_parts(status: XccStatus) -> list[XccBinarySensorDescription]:
    """Build a problem sensor for each power supply and fan."""
    return [
        XccBinarySensorDescription(
            key=f"{group}_{item['MemberId']}_problem",
            translation_key=group,
            part=part_number(item["Name"].removesuffix(" Tach")),
            device_class=PROBLEM,
            entity_category=DIAGNOSTIC,
            value=lambda s, source=source, name=name, path=item["@odata.id"]: _problem(
                _find(getattr(s, source).get(name, []), path)
            ),
        )
        for group, source, name in (
            ("psu", "power", "PowerSupplies"),
            ("fan", "thermal", "Fans"),
        )
        for item in getattr(status, source).get(name, [])
    ]


def _inventory_parts(inventory: XccInventory) -> list[XccBinarySensorDescription]:
    """Build a sensor for each drive, memory module, processor, controller and port."""
    sensors = [
        XccBinarySensorDescription(
            key=f"{part_key(drive)}_problem",
            translation_key="drive",
            part=part_number(drive["PhysicalLocation"]["PartLocation"]["ServiceLabel"]),
            device_class=PROBLEM,
            entity_category=DIAGNOSTIC,
            value=lambda i, path=drive["@odata.id"]: _drive_problem(
                _find(i.drives, path)
            ),
            attributes=lambda i, path=drive["@odata.id"]: {
                "model": _find(i.drives, path).get("Model"),
                "serial_number": _find(i.drives, path).get("SerialNumber"),
                "firmware": _find(i.drives, path).get("Revision"),
                "capacity_gb": round(
                    (_find(i.drives, path).get("CapacityBytes") or 0) / 1e9
                ),
            },
        )
        for drive in inventory.drives
    ]
    for group, label in (
        ("memory", "Name"),
        ("processors", "Socket"),
        ("storage", "Name"),
    ):
        for item in getattr(inventory, group):
            # Empty memory slots are listed as absent.
            if (item.get("Status") or {}).get("State") == "Absent":
                continue
            sensors.append(
                XccBinarySensorDescription(
                    key=f"{group}_{item['Id']}_problem",
                    translation_key=group,
                    part=part_number(item.get(label) or item["Id"]),
                    device_class=PROBLEM,
                    entity_category=DIAGNOSTIC,
                    value=lambda i, group=group, path=item["@odata.id"]: _problem(
                        _find(getattr(i, group), path)
                    ),
                )
            )
    for port in inventory.ports:
        sensors.append(
            XccBinarySensorDescription(
                key=f"port_{port['_adapter']}_{port['Id']}_link",
                translation_key="port_link",
                part=port["Id"],
                device_class=BinarySensorDeviceClass.CONNECTIVITY,
                entity_category=DIAGNOSTIC,
                value=lambda i, path=port["@odata.id"]: (
                    _find(i.ports, path).get("LinkStatus") == "LinkUp"
                ),
            )
        )
    return sensors


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XccConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    data = entry.runtime_data
    async_add_entities(
        [
            XccHardwareSensor(entry),
            *(
                XccBinarySensor(entry, data.status, description)
                for description in (*STATUS_SENSORS, *_status_parts(data.status.data))
            ),
            *(
                XccBinarySensor(entry, data.inventory, description)
                for description in _inventory_parts(data.inventory.data)
            ),
        ]
    )


class XccBinarySensor(XccEntity, BinarySensorEntity):
    """A yes/no state read from the XCC."""

    entity_description: XccBinarySensorDescription

    def __init__(
        self,
        entry: XccConfigEntry,
        coordinator: Any,
        description: XccBinarySensorDescription,
    ) -> None:
        """Initialise the binary sensor."""
        super().__init__(entry, coordinator, description.key)
        self.entity_description = description
        self._attr_translation_key = description.translation_key or description.key
        self._attr_entity_registry_enabled_default = (
            self._attr_translation_key in ENABLED_BY_DEFAULT
        )
        if description.part is not None:
            self._attr_translation_placeholders = {"part": description.part}

    @property
    def is_on(self) -> bool | None:
        """Return the current state."""
        return self.entity_description.value(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the attributes, if this sensor has any."""
        if self.entity_description.attributes is None:
            return None
        return self.entity_description.attributes(self.coordinator.data)


def _failed_parts(status: XccStatus, inventory: XccInventory) -> list[tuple[str, str]]:
    """Return the kind and number of every part that reports a problem."""
    groups = {
        "psu": status.power.get("PowerSupplies", []),
        "psu_redundancy": status.power.get("Redundancy", []),
        "fan": status.thermal.get("Fans", []),
        "memory": inventory.memory,
        "processors": inventory.processors,
        "storage": inventory.storage,
    }
    failed = [
        (kind, part_number(part["Name"].removesuffix(" Tach")))
        for kind, parts in groups.items()
        for part in parts
        if _problem(part)
    ]
    failed += [
        (
            "drive",
            part_number(drive["PhysicalLocation"]["PartLocation"]["ServiceLabel"]),
        )
        for drive in inventory.drives
        if _drive_problem(drive)
    ]
    return failed


class XccHardwareSensor(XccEntity, BinarySensorEntity):
    """On when the server, or any part of it, reports a problem."""

    _attr_translation_key = "problem"
    _attr_device_class = PROBLEM

    def __init__(self, entry: XccConfigEntry) -> None:
        """Initialise the hardware sensor."""
        super().__init__(entry, entry.runtime_data.status, "problem")
        self._inventory = entry.runtime_data.inventory

    @property
    def is_on(self) -> bool:
        """Return True when something is wrong."""
        status = self.coordinator.data
        return bool(
            _problem(status.system)
            or status.active_events
            or _failed_parts(status, self._inventory.data)
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Tell which parts have a problem."""
        return {
            "failed_parts": [
                self._translate("binary_sensor", kind, part)
                for kind, part in _failed_parts(
                    self.coordinator.data, self._inventory.data
                )
            ]
        }
