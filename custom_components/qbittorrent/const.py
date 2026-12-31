"""Constants for qBittorrent (DomHouse custom)."""

# File modificato rispetto all'integrazione ufficiale di Home Assistant
# da Salvatore Lentini - DomHouse.it (vedi NOTICE)

from typing import Final

DOMAIN: Final = "qbittorrent"

DEFAULT_NAME = "qBittorrent"
DEFAULT_URL = "http://127.0.0.1:8080"

STATE_ATTR_TORRENTS = "torrents"
STATE_ATTR_ALL_TORRENTS = "all_torrents"

STATE_UP_DOWN = "up_down"
STATE_SEEDING = "seeding"
STATE_DOWNLOADING = "downloading"

SERVICE_GET_TORRENTS = "get_torrents"
SERVICE_GET_ALL_TORRENTS = "get_all_torrents"
TORRENT_FILTER = "torrent_filter"

# --- DomHouse: elimina torrent ---
SERVICE_DELETE_TORRENT = "delete_torrent"
ATTR_TORRENT_HASH = "torrent_hash"
# Solo hash veri (v1 o v2): per qBittorrent "all" vuol dire "tutti i torrent"
TORRENT_HASH_REGEX = r"^[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?$"
ATTR_DELETE_FILES = "delete_files"

# --- DomHouse: eventi ---
EVENT_TORRENT_COMPLETED = "qbittorrent_torrent_completed"
EVENT_TORRENT_DELETED = "qbittorrent_torrent_deleted"

# --- DomHouse: notifiche push con pulsanti ---
CONF_NOTIFY_ENABLED = "notify_enabled"
CONF_NOTIFY_DEVICES = "notify_devices"
CONF_NOTIFY_SERVICES = "notify_services"
CONF_DELETE_FILES_BUTTON = "delete_files_button"

ACTION_DELETE = "QBT_DEL_"
ACTION_DELETE_FILES = "QBT_DELF_"
NOTIFY_TAG_PREFIX = "qbt_"
