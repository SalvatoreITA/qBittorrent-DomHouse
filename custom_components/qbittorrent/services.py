"""Services for the qBittorrent integration."""

# File modificato rispetto all'integrazione ufficiale di Home Assistant
# da Salvatore Lentini - DomHouse.it (vedi NOTICE)

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr

from .const import (
    ATTR_DELETE_FILES,
    ATTR_TORRENT_HASH,
    DOMAIN,
    SERVICE_DELETE_TORRENT,
    SERVICE_GET_ALL_TORRENTS,
    SERVICE_GET_TORRENTS,
    STATE_ATTR_ALL_TORRENTS,
    STATE_ATTR_TORRENTS,
    TORRENT_FILTER,
    TORRENT_HASH_REGEX,
)
from .coordinator import QBittorrentConfigEntry, QBittorrentDataCoordinator
from .helpers import format_torrents


def _entry_from_device(hass: HomeAssistant, device_id: str) -> QBittorrentConfigEntry:
    """Return the loaded config entry linked to a qBittorrent device."""
    device_registry = dr.async_get(hass)
    device_entry = device_registry.async_get(device_id)

    if device_entry is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_device",
            translation_placeholders={"device_id": device_id},
        )

    entry_id = None

    for key, value in device_entry.identifiers:
        if key == DOMAIN:
            entry_id = value
            break
    else:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_entry_id",
            translation_placeholders={"device_id": entry_id or ""},
        )

    entry: QBittorrentConfigEntry | None = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_entry_id",
            translation_placeholders={"device_id": entry_id},
        )
    return entry


async def _handle_get_torrents(service_call: ServiceCall) -> dict[str, Any] | None:
    entry = _entry_from_device(service_call.hass, service_call.data[ATTR_DEVICE_ID])
    coordinator = entry.runtime_data
    items = await coordinator.get_torrents(service_call.data[TORRENT_FILTER])
    info = format_torrents(items)
    return {
        STATE_ATTR_TORRENTS: info,
    }


async def _handle_get_all_torrents(
    service_call: ServiceCall,
) -> dict[str, Any] | None:
    hass = service_call.hass
    torrents = {}

    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        coordinator: QBittorrentDataCoordinator = entry.runtime_data
        items = await coordinator.get_torrents(service_call.data[TORRENT_FILTER])
        torrents[entry.entry_id] = format_torrents(items)

    return {
        STATE_ATTR_ALL_TORRENTS: torrents,
    }


async def _handle_delete_torrent(service_call: ServiceCall) -> None:
    """DomHouse: elimina uno o più torrent (opzionalmente anche i file)."""
    hass = service_call.hass
    hashes: list[str] = service_call.data[ATTR_TORRENT_HASH]
    delete_files: bool = service_call.data[ATTR_DELETE_FILES]

    if device_id := service_call.data.get(ATTR_DEVICE_ID):
        entries = [_entry_from_device(hass, device_id)]
    else:
        entries = list(hass.config_entries.async_loaded_entries(DOMAIN))
        if not entries:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="no_loaded_entries"
            )

    for entry in entries:
        coordinator: QBittorrentDataCoordinator = entry.runtime_data
        # Con più istanze senza device_id: elimina solo dove il torrent esiste
        targets = (
            hashes
            if len(entries) == 1
            else [h for h in hashes if coordinator.get_torrent(h) is not None]
        )
        if targets:
            await coordinator.delete_torrents(targets, delete_files)


DELETE_TORRENT_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_DEVICE_ID): cv.string,
        vol.Required(ATTR_TORRENT_HASH): vol.All(
            cv.ensure_list, vol.Length(min=1), [cv.matches_regex(TORRENT_HASH_REGEX)]
        ),
        vol.Optional(ATTR_DELETE_FILES, default=False): cv.boolean,
    }
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Set up the services for the qBittorrent integration."""

    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_TORRENTS,
        _handle_get_torrents,
        supports_response=SupportsResponse.ONLY,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_ALL_TORRENTS,
        _handle_get_all_torrents,
        supports_response=SupportsResponse.ONLY,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_DELETE_TORRENT,
        _handle_delete_torrent,
        schema=DELETE_TORRENT_SCHEMA,
    )
