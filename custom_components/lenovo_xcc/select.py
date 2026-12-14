"""Selects for the Lenovo XClarity Controller integration."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import XccClient
from .coordinator import XccConfigEntry, XccStatus
from .entity import XccEntity


@dataclass(frozen=True, kw_only=True)
class XccSelectDescription(SelectEntityDescription):
    """Describes a select. `values` maps the option to the Redfish value."""

    values: dict[str, str]
    current: Callable[[XccStatus], str | None]
    choose: Callable[[XccClient, str], Awaitable[None]]


SELECTS: tuple[XccSelectDescription, ...] = (
    XccSelectDescription(
        key="identify_led",
        values={"off": "Off", "on": "Lit", "blinking": "Blinking"},
        current=lambda s: s.system.get("IndicatorLED"),
        choose=lambda client, value: client.set_indicator(value),
    ),
    XccSelectDescription(
        key="next_boot",
        entity_category=EntityCategory.CONFIG,
        values={
            "normal": "None",
            "network": "Pxe",
            "cd": "Cd",
            "usb": "Usb",
            "disk": "Hdd",
            "uefi_setup": "BiosSetup",
            "diagnostics": "Diags",
        },
        current=lambda s: (s.system.get("Boot") or {}).get("BootSourceOverrideTarget"),
        choose=lambda client, value: client.set_next_boot(value),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XccConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the selects."""
    async_add_entities(XccSelect(entry, description) for description in SELECTS)


class XccSelect(XccEntity, SelectEntity):
    """A setting on the XCC."""

    entity_description: XccSelectDescription

    def __init__(
        self, entry: XccConfigEntry, description: XccSelectDescription
    ) -> None:
        """Initialise the select."""
        super().__init__(entry, entry.runtime_data.status, description.key)
        self.entity_description = description
        self._attr_translation_key = description.key
        self._attr_options = list(description.values)

    @property
    def current_option(self) -> str | None:
        """Return the selected option."""
        current = self.entity_description.current(self.coordinator.data)
        return next(
            (
                option
                for option, value in self.entity_description.values.items()
                if value == current
            ),
            None,
        )

    async def async_select_option(self, option: str) -> None:
        """Change the setting."""
        await self._run(
            self.entity_description.choose(
                self._client, self.entity_description.values[option]
            )
        )
        await self.coordinator.async_refresh()
