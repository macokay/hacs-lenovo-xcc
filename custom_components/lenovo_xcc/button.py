"""Buttons for the Lenovo XClarity Controller integration."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.button import (
    ButtonDeviceClass,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import XccClient
from .coordinator import XccConfigEntry
from .entity import XccEntity


@dataclass(frozen=True, kw_only=True)
class XccButtonDescription(ButtonEntityDescription):
    """Describes a button."""

    press: Callable[[XccClient], Awaitable[None]]


# Buttons that can lose data are disabled until the user turns them on.
BUTTONS: tuple[XccButtonDescription, ...] = (
    XccButtonDescription(
        key="restart",
        device_class=ButtonDeviceClass.RESTART,
        press=lambda c: c.reset("GracefulRestart"),
    ),
    XccButtonDescription(
        key="force_off",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        press=lambda c: c.reset("ForceOff"),
    ),
    XccButtonDescription(
        key="force_restart",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        press=lambda c: c.reset("ForceRestart"),
    ),
    XccButtonDescription(
        key="nmi",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        press=lambda c: c.reset("Nmi"),
    ),
    XccButtonDescription(
        key="ac_power_cycle",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        press=lambda c: c.ac_power_cycle(),
    ),
    XccButtonDescription(
        key="restart_controller",
        entity_category=EntityCategory.CONFIG,
        press=lambda c: c.restart_controller(),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XccConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the buttons."""
    async_add_entities(XccButton(entry, description) for description in BUTTONS)


class XccButton(XccEntity, ButtonEntity):
    """A command for the server or the XCC."""

    entity_description: XccButtonDescription

    def __init__(
        self, entry: XccConfigEntry, description: XccButtonDescription
    ) -> None:
        """Initialise the button."""
        super().__init__(entry, entry.runtime_data.status, description.key)
        self.entity_description = description
        self._attr_translation_key = description.key

    async def async_press(self) -> None:
        """Send the command."""
        await self._run(self.entity_description.press(self._client))
