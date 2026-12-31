"""DomHouse: notifiche push con pulsanti per qBittorrent."""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING, Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.util import slugify

from .const import (
    ACTION_DELETE,
    ACTION_DELETE_FILES,
    CONF_DELETE_FILES_BUTTON,
    CONF_NOTIFY_DEVICES,
    CONF_NOTIFY_ENABLED,
    CONF_NOTIFY_SERVICES,
    DOMAIN,
    EVENT_TORRENT_DELETED,
    NOTIFY_TAG_PREFIX,
    TORRENT_HASH_REGEX,
)

if TYPE_CHECKING:
    from .coordinator import QBittorrentConfigEntry

_LOGGER = logging.getLogger(__name__)

EVENT_MOBILE_APP_ACTION = "mobile_app_notification_action"


def format_size(size: Any) -> str:
    """Human readable size."""
    try:
        value = float(size)
    except (TypeError, ValueError):
        return ""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.2f} {unit}"
        value /= 1024
    return ""


def notify_targets(hass: HomeAssistant, entry: QBittorrentConfigEntry) -> list[str]:
    """Dispositivi app + servizi extra, uniti senza doppioni (senza 'notify.')."""
    options = entry.options
    dev_reg = dr.async_get(hass)
    targets: list[str] = []

    for device_id in options.get(CONF_NOTIFY_DEVICES, []) or []:
        device = dev_reg.async_get(device_id)
        if device is None or not device.name:
            continue
        targets.append(f"mobile_app_{slugify(device.name)}")

    for service in options.get(CONF_NOTIFY_SERVICES, []) or []:
        service = str(service).strip().removeprefix("notify.")
        if service:
            targets.append(service)

    return list(dict.fromkeys(targets))


async def _send(hass: HomeAssistant, targets: list[str], data: dict[str, Any]) -> None:
    """Invia a ciascun servizio, continuando anche se uno fallisce."""
    for service in targets:
        try:
            await hass.services.async_call("notify", service, data, blocking=True)
        except Exception as err:  # noqa: BLE001 - continue_on_error
            _LOGGER.warning("Notifica a notify.%s non riuscita: %s", service, err)


async def async_notify_completed(
    hass: HomeAssistant,
    entry: QBittorrentConfigEntry,
    torrent_hash: str,
    torrent: dict[str, Any],
) -> None:
    """Notifica 'download completato' con i pulsanti per eliminare."""
    if not entry.options.get(CONF_NOTIFY_ENABLED, True):
        return
    targets = notify_targets(hass, entry)
    if not targets:
        return

    name = str(torrent.get("name") or torrent_hash)
    details = [p for p in (format_size(torrent.get("size")), torrent.get("category")) if p]
    message = name if not details else f"{name}\n{' · '.join(details)}"

    actions: list[dict[str, Any]] = [
        {"action": f"{ACTION_DELETE}{torrent_hash}", "title": "🗑️ Rimuovi torrent"},
    ]
    if entry.options.get(CONF_DELETE_FILES_BUTTON, True):
        actions.append(
            {
                "action": f"{ACTION_DELETE_FILES}{torrent_hash}",
                "title": "❌ Rimuovi + file",
                "destructive": True,
            }
        )

    await _send(
        hass,
        targets,
        {
            "title": "✅ Download completato",
            "message": message,
            "data": {
                "tag": f"{NOTIFY_TAG_PREFIX}{torrent_hash}",
                "group": "qbittorrent",
                "channel": "qBittorrent",
                "actions": actions,
            },
        },
    )


@callback
def async_setup_action_listener(hass: HomeAssistant) -> None:
    """Ascolta i pulsanti premuti nelle notifiche dell'app."""

    async def _handle_action(event: Event) -> None:
        action = str(event.data.get("action", ""))
        if action.startswith(ACTION_DELETE_FILES):
            torrent_hash = action.removeprefix(ACTION_DELETE_FILES)
            delete_files = True
        elif action.startswith(ACTION_DELETE):
            torrent_hash = action.removeprefix(ACTION_DELETE)
            delete_files = False
        else:
            return

        if not re.match(TORRENT_HASH_REGEX, torrent_hash):
            return

        entries: list[QBittorrentConfigEntry] = list(
            hass.config_entries.async_loaded_entries(DOMAIN)
        )
        entry = next(
            (e for e in entries if e.runtime_data.get_torrent(torrent_hash) is not None),
            entries[0] if len(entries) == 1 else None,
        )
        if entry is None:
            _LOGGER.warning("Torrent %s non trovato in nessuna istanza", torrent_hash)
            return

        coordinator = entry.runtime_data
        torrent = coordinator.get_torrent(torrent_hash)
        if torrent is None:
            # Già eliminato, ad esempio da un altro telefono o da qBittorrent
            await _send(
                hass,
                notify_targets(hass, entry),
                {
                    "title": "qBittorrent",
                    "message": "Torrent già rimosso",
                    "data": {
                        "tag": f"{NOTIFY_TAG_PREFIX}{torrent_hash}",
                        "group": "qbittorrent",
                        "channel": "qBittorrent",
                    },
                },
            )
            return
        name = str(torrent.get("name") or torrent_hash)

        try:
            await coordinator.delete_torrents([torrent_hash], delete_files)
        except HomeAssistantError as err:
            _LOGGER.error("Eliminazione di %s non riuscita: %s", name, err)
            await _send(
                hass,
                notify_targets(hass, entry),
                {
                    "title": "⚠️ qBittorrent",
                    "message": f"Non riesco a eliminare: {name}",
                    "data": {"tag": f"{NOTIFY_TAG_PREFIX}{torrent_hash}"},
                },
            )
            return

        hass.bus.async_fire(
            EVENT_TORRENT_DELETED,
            {
                "entry_id": entry.entry_id,
                "hash": torrent_hash,
                "name": name,
                "delete_files": delete_files,
            },
        )

        # Stesso tag: sostituisce la notifica originale (via i pulsanti)
        await _send(
            hass,
            notify_targets(hass, entry),
            {
                "title": "🗑️ Torrent e file eliminati" if delete_files else "🗑️ Torrent rimosso",
                "message": name,
                "data": {
                    "tag": f"{NOTIFY_TAG_PREFIX}{torrent_hash}",
                    "group": "qbittorrent",
                    "channel": "qBittorrent",
                },
            },
        )

    hass.bus.async_listen(EVENT_MOBILE_APP_ACTION, _handle_action)
