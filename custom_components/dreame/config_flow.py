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
    ACCOUNT_TYPE_DREAME,
    ACCOUNT_TYPE_LOCAL,
    CONF_ACCOUNT_TYPE,
    CONF_BIND_DOMAIN,
    CONF_COUNTRY,
    CONF_DID,
    CONF_MAC,
    CONF_MODEL,
    CONF_PASSWORD,
    CONF_USERNAME,
    CONF_VERSION,
    COUNTRY_OPTIONS,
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
        self.cloud_username: str | None = None
        self.cloud_password: str | None = None
        self.cloud_country: str | None = None
        self._device_options: dict[str, int] = {}

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return DreameOptionsFlowHandler()

    async def async_step_user(
        self, user_input: dict | None = None
    ) -> FlowResult:
        """Choose how to configure the vacuum."""
        if user_input is not None:
            next_step = user_input.get("next_step_id")
            if next_step == "local":
                return await self.async_step_local()
            if next_step == "cloud":
                return await self.async_step_cloud()
        return self.async_show_menu(
            step_id="user",
            menu_options=["local", "cloud"],
        )

    async def async_step_local(
        self, user_input: dict | None = None
    ) -> FlowResult:
        """Handle local configuration step."""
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
                        CONF_ACCOUNT_TYPE: ACCOUNT_TYPE_LOCAL,
                    },
                )
            else:
                errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="local",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): str,
                    vol.Required(CONF_TOKEN): str,
                    vol.Optional(CONF_NAME, default=DEFAULT_NAME): str,
                }
            ),
            errors=errors,
        )

    async def async_step_cloud(
        self, user_input: dict | None = None
    ) -> FlowResult:
        """Handle Dreame account login step."""
        errors = {}
        from .dreame_cloud import (
            DreameCloudAuthError,
            DreameCloudClient,
            DreameCloudError,
        )

        if user_input is not None:
            username = user_input[CONF_USERNAME].strip()
            password = user_input[CONF_PASSWORD]
            country = user_input.get(CONF_COUNTRY, "cn")

            try:
                cloud_client = await self.hass.async_add_executor_job(
                    DreameCloudClient, username, password, country
                )
                await self.hass.async_add_executor_job(cloud_client.login)
                devices = await self.hass.async_add_executor_job(
                    cloud_client.get_devices
                )

                if not devices:
                    errors["base"] = "no_devices"
                else:
                    self.cloud_devices = devices
                    self.cloud_username = username
                    self.cloud_password = password
                    self.cloud_country = country
                    if len(devices) == 1:
                        return await self._async_create_cloud_entry(devices[0])
                    return await self.async_step_select_device()

            except DreameCloudAuthError as ex:
                _LOGGER.warning("Dreame account login failed: %s", ex)
                errors["base"] = "invalid_auth"
            except DreameCloudError as ex:
                _LOGGER.error("Dreame cloud error: %s", ex)
                errors["base"] = "cannot_connect"
            except Exception as ex:
                _LOGGER.exception("Unexpected cloud login error: %s", ex)
                errors["base"] = "unknown"

        return self.async_show_form(
            step_id="cloud",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME): str,
                    vol.Required(CONF_PASSWORD): str,
                    vol.Optional(CONF_COUNTRY, default="cn"): vol.In(
                        COUNTRY_OPTIONS
                    ),
                }
            ),
            errors=errors,
        )

    async def _async_create_cloud_entry(self, device: dict) -> FlowResult:
        """Create a config entry for a cloud-discovered device."""
        did = str(device.get("did") or "")
        mac = str(device.get("mac") or "")
        unique_id = did or mac
        if unique_id:
            await self.async_set_unique_id(f"dreame_{unique_id}")
            self._abort_if_unique_id_configured()

        name = device.get("name") or f"{MANUFACTURER} Vacuum"
        data = {
            CONF_ACCOUNT_TYPE: ACCOUNT_TYPE_DREAME,
            CONF_USERNAME: self.cloud_username,
            CONF_PASSWORD: self.cloud_password,
            CONF_COUNTRY: self.cloud_country or "cn",
            CONF_DID: did,
            CONF_MAC: mac,
            CONF_MODEL: str(device.get("model") or ""),
            CONF_BIND_DOMAIN: str(device.get("bind_domain") or ""),
            CONF_VERSION: str(device.get("version") or ""),
            CONF_NAME: name,
            CONF_HOST: str(device.get("bind_domain") or ""),
            CONF_TOKEN: "",
        }
        return self.async_create_entry(title=name, data=data)

    async def async_step_select_device(
        self, user_input: dict | None = None
    ) -> FlowResult:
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
                return await self._async_create_cloud_entry(
                    self.cloud_devices[selected_index]
                )

        return self.async_show_form(
            step_id="select_device",
            data_schema=vol.Schema(
                {
                    vol.Required("device"): vol.In(device_options),
                }
            ),
            errors=errors,
        )
