"""The QBittorrent coordinator (DomHouse custom)."""

# File modificato rispetto all'integrazione ufficiale di Home Assistant
# da Salvatore Lentini - DomHouse.it (vedi NOTICE)

from collections.abc import Iterable
from datetime import timedelta
import logging
import time
from typing import Any, override

from qbittorrentapi import (
    APIConnectionError,
    Client,
    Forbidden403Error,
    LoginFailed,
    SyncMainDataDictionary,
    TorrentInfoList,
)
from qbittorrentapi.torrents import TorrentStatusesT

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import DOMAIN, EVENT_TORRENT_COMPLETED

_LOGGER = logging.getLogger(__name__)

# Un torrent nuovo già completo conta come "appena finito" se è terminato da poco
# (copre i torrent piccoli che iniziano e finiscono tra due aggiornamenti).
NEW_TORRENT_COMPLETED_WINDOW = 120

type QBittorrentConfigEntry = ConfigEntry[QBittorrentDataCoordinator]


class QBittorrentDataCoordinator(DataUpdateCoordinator[SyncMainDataDictionary]):
    """Coordinator for updating QBittorrent data."""

    config_entry: QBittorrentConfigEntry

    def __init__(
        self, hass: HomeAssistant, config_entry: QBittorrentConfigEntry, client: Client
    ) -> None:
        """Initialize coordinator."""
        self.client = client
        self._is_alternative_mode_enabled = False
        self.total_torrents: dict[str, int] = {}
        self.active_torrents: dict[str, int] = {}
        self.inactive_torrents: dict[str, int] = {}
        self.paused_torrents: dict[str, int] = {}
        self.seeding_torrents: dict[str, int] = {}
        self.started_torrents: dict[str, int] = {}
        # DomHouse: avanzamento noto di ogni torrent (None = prima lettura)
        self._progress: dict[str, float] | None = None

        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=30),
        )

    @override
    async def _async_update_data(self) -> SyncMainDataDictionary:
        try:
            data, speed_limits_mode = await self.hass.async_add_executor_job(
                self._fetch_data
            )
        except (LoginFailed, Forbidden403Error) as exc:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="login_error"
            ) from exc
        except APIConnectionError as exc:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="cannot_connect"
            ) from exc
        self._is_alternative_mode_enabled = speed_limits_mode == "1"

        for torrent_hash, torrent in self._detect_completed(data):
            self._on_torrent_completed(torrent_hash, torrent)

        return data

    def _fetch_data(self) -> tuple[SyncMainDataDictionary, str]:
        """Fetch the main data and the speed limits mode."""
        return (
            self.client.sync_maindata(),
            self.client.transfer_speed_limits_mode(),
        )

    # ------------------------------------------------------------------
    # DomHouse: rilevamento torrent completati
    # ------------------------------------------------------------------
    def _detect_completed(
        self, data: SyncMainDataDictionary
    ) -> list[tuple[str, dict[str, Any]]]:
        """Return torrents that reached 100% since the previous update."""
        torrents: dict[str, Any] = dict(data.get("torrents") or {})
        completed: list[tuple[str, dict[str, Any]]] = []
        previous = self._progress
        current: dict[str, float] = {}
        now = time.time()

        for torrent_hash, torrent in torrents.items():
            progress = float(torrent.get("progress", 0) or 0)
            state = str(torrent.get("state", ""))
            prev = previous.get(torrent_hash) if previous is not None else None

            # Durante un ricontrollo l'avanzamento scende: teniamo il valore
            # precedente, così a fine ricontrollo non parte una notifica falsa.
            if state.startswith("checking") and prev is not None:
                current[torrent_hash] = prev
                continue

            current[torrent_hash] = progress

            if previous is None or progress < 1:
                continue
            if prev is not None:
                if prev < 1:
                    completed.append((torrent_hash, torrent))
            else:
                completion_on = int(torrent.get("completion_on", 0) or 0)
                if completion_on > 0 and now - completion_on < NEW_TORRENT_COMPLETED_WINDOW:
                    completed.append((torrent_hash, torrent))

        self._progress = current
        return completed

    def _on_torrent_completed(self, torrent_hash: str, torrent: dict[str, Any]) -> None:
        """Fire the completed event and send the push notification."""
        event_data = {
            "entry_id": self.config_entry.entry_id,
            "hash": torrent_hash,
            "name": torrent.get("name"),
            "size": torrent.get("size"),
            "category": torrent.get("category"),
            "save_path": torrent.get("save_path"),
            "content_path": torrent.get("content_path"),
        }
        _LOGGER.debug("Torrent completato: %s", event_data)
        self.hass.bus.async_fire(EVENT_TORRENT_COMPLETED, event_data)

        # import locale per evitare import circolari
        from .notifications import async_notify_completed  # noqa: PLC0415

        self.config_entry.async_create_background_task(
            self.hass,
            async_notify_completed(self.hass, self.config_entry, torrent_hash, torrent),
            f"{DOMAIN}_notify_{torrent_hash}",
        )

    def get_torrent(self, torrent_hash: str) -> dict[str, Any] | None:
        """Return a torrent from the last update, if known."""
        if not self.data:
            return None
        torrents = self.data.get("torrents") or {}
        return torrents.get(torrent_hash)

    # ------------------------------------------------------------------
    # DomHouse: elimina torrent
    # ------------------------------------------------------------------
    async def delete_torrents(self, hashes: Iterable[str], delete_files: bool) -> None:
        """Delete one or more torrents."""
        hash_list = list(hashes)
        try:
            await self.hass.async_add_executor_job(
                lambda: self.client.torrents_delete(
                    delete_files=delete_files, torrent_hashes=hash_list
                )
            )
        except (LoginFailed, Forbidden403Error) as exc:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="login_error"
            ) from exc
        except APIConnectionError as exc:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="cannot_connect"
            ) from exc

        if self._progress is not None:
            for torrent_hash in hash_list:
                self._progress.pop(torrent_hash, None)
        await self.async_request_refresh()

    # ------------------------------------------------------------------
    def set_alt_speed_enabled(self, is_enabled: bool) -> None:
        """Set the alternative speed mode."""
        self.client.transfer_toggle_speed_limits_mode(is_enabled)

    def toggle_alt_speed_enabled(self) -> None:
        """Toggle the alternative speed mode."""
        self.client.transfer_toggle_speed_limits_mode()

    def get_alt_speed_enabled(self) -> bool:
        """Get the alternative speed mode."""
        return self._is_alternative_mode_enabled

    async def get_torrents(self, torrent_filter: TorrentStatusesT) -> TorrentInfoList:
        """Async method to get QBittorrent torrents."""
        try:
            torrents = await self.hass.async_add_executor_job(
                lambda: self.client.torrents_info(torrent_filter)
            )
        except (LoginFailed, Forbidden403Error) as exc:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="login_error"
            ) from exc
        except APIConnectionError as exc:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="cannot_connect"
            ) from exc

        return torrents
