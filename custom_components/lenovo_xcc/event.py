"""Event entity for the Lenovo XClarity Controller integration."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import XccConfigEntry
from .entity import XccEntity
from .sensor import event_attributes

EVENT_TYPES = {"OK": "info", "Warning": "warning", "Critical": "critical"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XccConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the event entity."""
    async_add_entities([XccLogEvent(entry)])


class XccLogEvent(XccEntity, EventEntity):
    """Fires once for each new entry in the platform log."""

    _attr_translation_key = "log"

    def __init__(self, entry: XccConfigEntry) -> None:
        """Initialise the event entity."""
        super().__init__(entry, entry.runtime_data.status, "log")
        self._attr_event_types = list(EVENT_TYPES.values())

    @callback
    def _handle_coordinator_update(self) -> None:
        if self.coordinator.last_update_success:
            for event in self.coordinator.data.new_events:
                self._trigger_event(
                    EVENT_TYPES.get(event.get("Severity"), "info"),
                    event_attributes(event),
                )
                self.async_write_ha_state()
        super()._handle_coordinator_update()
