"""Dreame Vacuum integration for Home Assistant."""
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_HOST,
    CONF_NAME,
    CONF_PASSWORD,
    CONF_TOKEN,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import (
    ACCOUNT_TYPE_DREAME,
    ACCOUNT_TYPE_LOCAL,
    CONF_ACCOUNT_TYPE,
    CONF_BIND_DOMAIN,
    CONF_COUNTRY,
    CONF_DID,
    CONF_MAC,
    CONF_MODEL,
    CONF_USER_ID,
    CONF_USERNAME,
    CONF_VERSION,
    DOMAIN,
)
from .cloud_vacuum import DreameS50CloudVacuum as DreameCloudVacuum
from .coordinator import DreameVacuumCoordinator
from .miio import DreameVacuum

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [
    Platform.VACUUM,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SELECT,
    Platform.SWITCH,
    Platform.NUMBER,
    Platform.TIME,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the Dreame Vacuum component."""
    return True


async def _async_options_updated(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    """Reload the entry when its options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Dreame Vacuum from a config entry."""
    account_type = entry.data.get(CONF_ACCOUNT_TYPE, ACCOUNT_TYPE_LOCAL)

    if account_type == ACCOUNT_TYPE_DREAME:
        vacuum = DreameCloudVacuum(
            username=entry.data.get(
                CONF_USERNAME, entry.data.get(CONF_USER_ID, "")
            ),
            password=entry.data.get(CONF_PASSWORD, ""),
            country=entry.data.get(CONF_COUNTRY, "cn"),
            did=entry.data.get(CONF_DID, ""),
            mac=entry.data.get(CONF_MAC, ""),
            model=entry.data.get(CONF_MODEL, ""),
            name=entry.data.get(CONF_NAME, ""),
            bind_domain=entry.data.get(CONF_BIND_DOMAIN, ""),
            version=entry.data.get(CONF_VERSION, ""),
        )
        device_info = vacuum.info()
        _LOGGER.debug(
            "Setting up Dreame cloud vacuum %s (%s)",
            entry.data.get(CONF_NAME),
            vacuum.did,
        )
    else:
        host = entry.data.get(CONF_HOST)
        token = entry.data.get(CONF_TOKEN)
        _LOGGER.debug("Setting up Dreame Vacuum for %s", host)

        vacuum = DreameVacuum(host, token)
        try:
            device_info = await hass.async_add_executor_job(vacuum.info)
        except Exception as ex:
            raise ConfigEntryNotReady(
                f"Failed to connect to vacuum at {host}: {ex}"
            ) from ex

    coordinator = DreameVacuumCoordinator(
        hass,
        vacuum,
        entry,
        device_info=device_info,
    )

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "coordinator": coordinator,
        "vacuum": vacuum,
        "cloud_client": getattr(vacuum, "client", None),
    }

    try:
        await coordinator.async_config_entry_first_refresh()
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        raise

    entry.async_on_unload(entry.add_update_listener(_async_options_updated))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)

    return unload_ok


async def async_migrate_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Migrate old entry."""
    _LOGGER.debug("Migrating from version %s", config_entry.version)

    if config_entry.version > 2:
        return False

    if config_entry.version == 1:
        new_data = {**config_entry.data}
        hass.config_entries.async_update_entry(
            config_entry, data=new_data, version=2
        )

    _LOGGER.info("Migration to version %s successful", config_entry.version)
    return True
