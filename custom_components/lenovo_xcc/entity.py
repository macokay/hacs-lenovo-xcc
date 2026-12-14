"""Base entity for the Lenovo XClarity Controller integration."""

from __future__ import annotations

from homeassistant.const import CONF_HOST
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import XccError
from .const import DOMAIN
from .coordinator import XccConfigEntry, XccInventoryCoordinator, XccStatusCoordinator


class XccEntity[C: (XccStatusCoordinator, XccInventoryCoordinator)](
    CoordinatorEntity[C]
):
    """An entity that belongs to the server."""

    _attr_has_entity_name = True

    def __init__(self, entry: XccConfigEntry, coordinator: C, key: str) -> None:
        """Initialise the entity."""
        super().__init__(coordinator)
        self._client = entry.runtime_data.client
        self._names = entry.runtime_data.names
        system = entry.runtime_data.status.data.system
        firmware = entry.runtime_data.inventory.data.firmware
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=system.get("Model"),
            manufacturer="Mac O Kay",
            model=system.get("Model"),
            model_id=system.get("SKU"),
            serial_number=system.get("SerialNumber"),
            sw_version=firmware.get("xcc", {}).get("Version"),
            configuration_url=f"https://{entry.data[CONF_HOST]}",
        )

    def _translate(self, platform: str, key: str, part: str = "") -> str:
        """Return a name in the language that was chosen for this integration."""
        return self._names[f"component.{DOMAIN}.entity.{platform}.{key}.name"].format(
            part=part
        )

    @property
    def name(self) -> str:
        """Return the name of the entity."""
        return self._translate(
            self.platform.domain,
            self.translation_key,
            self.translation_placeholders.get("part", ""),
        )

    async def _run(self, action) -> None:
        """Run a command and show a failure to the user."""
        try:
            await action
        except XccError as err:
            raise HomeAssistantError(f"The XCC rejected the command: {err}") from err
