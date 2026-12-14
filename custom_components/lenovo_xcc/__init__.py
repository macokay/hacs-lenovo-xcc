"""The Lenovo XClarity Controller integration."""

from __future__ import annotations

from homeassistant.const import (
    CONF_HOST,
    CONF_LANGUAGE,
    CONF_PASSWORD,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    EVENT_HOMEASSISTANT_STOP,
)
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.translation import async_get_translations

from .api import XccClient
from .const import DOMAIN, PLATFORMS, default_language
from .coordinator import (
    XccConfigEntry,
    XccInventoryCoordinator,
    XccRuntimeData,
    XccStatusCoordinator,
)


async def async_setup_entry(hass: HomeAssistant, entry: XccConfigEntry) -> bool:
    """Set up an XCC from a config entry."""
    client = XccClient(
        async_get_clientsession(hass, verify_ssl=entry.data[CONF_VERIFY_SSL]),
        entry.data[CONF_HOST],
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
    )
    status = XccStatusCoordinator(hass, entry, client)
    inventory = XccInventoryCoordinator(hass, entry, client)
    try:
        await status.async_config_entry_first_refresh()
        await inventory.async_config_entry_first_refresh()
    except Exception:
        await client.logout()
        raise
    names = await async_get_translations(
        hass,
        entry.data.get(CONF_LANGUAGE, default_language(hass)),
        "entity",
        [DOMAIN],
    )
    entry.runtime_data = XccRuntimeData(client, status, inventory, names)

    async def _logout(_: Event) -> None:
        await client.logout()

    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, _logout))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: XccConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.client.logout()
    return unloaded
