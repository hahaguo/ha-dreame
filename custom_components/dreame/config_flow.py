"""Setup the Dreame Vacuum config flow."""
import logging
import re

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import (
    CONF_HOST,
    CONF_TOKEN,
    CONF_NAME,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult

from .const import (
    CONF_PASSWORD,
    CONF_USER_ID,
    DOMAIN,
    MANUFACTURER,
    DEFAULT_NAME,
)
from .options_flow import DreameOptionsFlowHandler

_LOGGER = logging.getLogger(__name__)

TOKEN_REGEX = re.compile(r"^[0-9a-fA-F]{32}$")


def _validate_token(token: str) -> bool:
    """Validate the token format."""
    return bool(TOKEN_REGEX.match(token))


async def _try_connect(hass: HomeAssistant, host: str, token: str) -> bool:
    """Try to connect to the vacuum."""
    from .miio import DreameVacuum

    try:
        vacuum = await hass.async_add_executor_job(DreameVacuum, host, token)
        await hass.async_add_executor_job(vacuum.info)
        return True
    except Exception as ex:
        _LOGGER.error("Failed to connect to %s: %s", host, ex)
        return False


class DreameConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Dreame Vacuum."""

    VERSION = 2

    def __init__(self) -> None:
        """Initialize."""
        self.host: str | None = None
        self.token: str | None = None
        self.cloud_devices: list[dict] = []
        self.cloud_user_id: str | None = None
        self.cloud_password: str | None = None
        self._device_options: dict[str, int] = {}

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return DreameOptionsFlowHandler()

    async def async_step_user(self, user_input: dict | None = None) -> FlowResult:
        """Handle the initial step."""
        errors = {}

        if user_input is not None:
            self._async_abort_entries_match({CONF_HOST: user_input[CONF_HOST]})

            host = user_input[CONF_HOST]
            token = user_input[CONF_TOKEN]
            name = user_input.get(CONF_NAME, DEFAULT_NAME)

            if not _validate_token(token):
                errors["base"] = "invalid_token"
            elif await _try_connect(self.hass, host, token):
                self.host = host
                self.token = token

                return self.async_create_entry(
                    title=name,
                    data={
                        CONF_HOST: host,
                        CONF_TOKEN: token,
                        CONF_NAME: name,
                    },
                )
            else:
                errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): str,
                    vol.Required(CONF_TOKEN): str,
                    vol.Optional(CONF_NAME, default=DEFAULT_NAME): str,
                }
            ),
            errors=errors,
        )

    async def async_step_cloud(self, user_input: dict | None = None) -> FlowResult:
        """Handle cloud login step."""
        errors = {}
        from .dreame_cloud import DreameCloudClient

        if user_input is not None:
            user_id = user_input[CONF_USER_ID]
            password = user_input[CONF_PASSWORD]

            try:
                cloud_client = await self.hass.async_add_executor_job(
                    DreameCloudClient, user_id, password
                )
                await self.hass.async_add_executor_job(cloud_client.login)

                devices = await self.hass.async_add_executor_job(cloud_client.get_devices)

                if not devices:
                    errors["base"] = "no_devices"
                elif len(devices) == 1:
                    device = devices[0]
                    if device.get("local_key"):
                        return self.async_create_entry(
                            title=device.get("name", f"{MANUFACTURER} Vacuum"),
                            data={
                                CONF_HOST: device.get("ip", ""),
                                CONF_TOKEN: device.get("local_key", ""),
                                CONF_USER_ID: user_id,
                                CONF_PASSWORD: password,
                                CONF_NAME: device.get("name", f"{MANUFACTURER} Vacuum"),
                            },
                        )
                    errors["base"] = "no_local_key"
                else:
                    self.cloud_devices = devices
                    self.cloud_user_id = user_id
                    self.cloud_password = password
                    return await self.async_step_select_device()

            except Exception as ex:
                _LOGGER.error("Cloud login failed: %s", ex)
                errors["base"] = "invalid_auth"

        return self.async_show_form(
            step_id="cloud",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USER_ID): str,
                    vol.Required(CONF_PASSWORD): str,
                }
            ),
            errors=errors,
            description_placeholders={
                "help": "Enter your Dreame account credentials to discover devices automatically."
            },
        )

    async def async_step_select_device(self, user_input: dict | None = None) -> FlowResult:
        """Handle device selection step."""
        errors = {}

        device_options = [
            f"{i}: {dev.get('name', 'Unknown')} ({dev.get('model', 'Unknown')})"
            for i, dev in enumerate(self.cloud_devices)
        ]
        self._device_options = {
            option: index for index, option in enumerate(device_options)
        }

        if user_input is not None:
            selected_index = self._device_options.get(user_input["device"])
            if selected_index is None:
                errors["base"] = "no_devices"
            else:
                device = self.cloud_devices[selected_index]
                if device.get("local_key"):
                    return self.async_create_entry(
                        title=device.get("name", f"{MANUFACTURER} Vacuum"),
                        data={
                            CONF_HOST: device.get("ip", ""),
                            CONF_TOKEN: device.get("local_key", ""),
                            CONF_USER_ID: self.cloud_user_id,
                            CONF_PASSWORD: self.cloud_password,
                            CONF_NAME: device.get("name", f"{MANUFACTURER} Vacuum"),
                        },
                    )
                errors["base"] = "no_local_key"

        return self.async_show_form(
            step_id="select_device",
            data_schema=vol.Schema(
                {
                    vol.Required("device"): vol.In(device_options),
                }
            ),
            errors=errors,
        )