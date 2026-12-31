"""Config flow for qBittorrent (DomHouse custom)."""

# File modificato rispetto all'integrazione ufficiale di Home Assistant
# da Salvatore Lentini - DomHouse.it (vedi NOTICE)

import logging
from typing import Any, override

from qbittorrentapi import APIConnectionError, Forbidden403Error, LoginFailed
import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_PASSWORD, CONF_URL, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_DELETE_FILES_BUTTON,
    CONF_NOTIFY_DEVICES,
    CONF_NOTIFY_ENABLED,
    CONF_NOTIFY_SERVICES,
    DEFAULT_NAME,
    DEFAULT_URL,
    DOMAIN,
)
from .helpers import setup_client

_LOGGER = logging.getLogger(__name__)

USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_URL, default=DEFAULT_URL): str,
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
        ),
        vol.Optional(CONF_VERIFY_SSL, default=True): bool,
    }
)


class QbittorrentConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow for the qBittorrent integration."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Opzioni notifiche DomHouse."""
        return QbittorrentOptionsFlow()

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a user-initiated config flow."""
        errors = {}

        if user_input is not None:
            self._async_abort_entries_match({CONF_URL: user_input[CONF_URL]})
            try:
                await self.hass.async_add_executor_job(
                    setup_client,
                    user_input[CONF_URL],
                    user_input[CONF_USERNAME],
                    user_input[CONF_PASSWORD],
                    user_input[CONF_VERIFY_SSL],
                )
            except (LoginFailed, Forbidden403Error):
                errors = {"base": "invalid_auth"}
            except APIConnectionError:
                errors = {"base": "cannot_connect"}
            else:
                return self.async_create_entry(title=DEFAULT_NAME, data=user_input)

        schema = self.add_suggested_values_to_schema(USER_DATA_SCHEMA, user_input)
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)


class QbittorrentOptionsFlow(OptionsFlow):
    """DomHouse: notifiche push al completamento con pulsanti elimina."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            user_input[CONF_NOTIFY_SERVICES] = list(
                dict.fromkeys(
                    s.strip().removeprefix("notify.")
                    for s in user_input.get(CONF_NOTIFY_SERVICES, [])
                    if s and s.strip()
                )
            )
            return self.async_create_entry(data=user_input)

        notify_services = sorted(
            f"notify.{name}"
            for name in self.hass.services.async_services_for_domain("notify")
            if name not in ("send_message", "persistent_notification")
        )
        options = self.config_entry.options

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_NOTIFY_ENABLED,
                    default=options.get(CONF_NOTIFY_ENABLED, True),
                ): selector.BooleanSelector(),
                vol.Optional(
                    CONF_NOTIFY_DEVICES,
                    default=options.get(CONF_NOTIFY_DEVICES, []),
                ): selector.DeviceSelector(
                    selector.DeviceSelectorConfig(
                        integration="mobile_app", multiple=True
                    )
                ),
                vol.Optional(
                    CONF_NOTIFY_SERVICES,
                    default=options.get(CONF_NOTIFY_SERVICES, []),
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=notify_services,
                        multiple=True,
                        custom_value=True,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(
                    CONF_DELETE_FILES_BUTTON,
                    default=options.get(CONF_DELETE_FILES_BUTTON, True),
                ): selector.BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
