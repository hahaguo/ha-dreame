"""Dreame Vacuum coordinator."""
import logging
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    ATTR_BATTERY,
    ATTR_AREA,
    ATTR_CLEANING_DAYS,
    ATTR_CLEANING_TIMES,
    ATTR_CLEANING_TOTAL_AREA,
    ATTR_CLEANING_TOTAL_TIME,
    ATTR_DUSTBIN_PRESENT,
    ATTR_ERROR,
    ATTR_FILTER,
    ATTR_IS_LOCATED,
    ATTR_MAIN_BRUSH,
    ATTR_MOP_ATTACHED,
    ATTR_MOP_PAD,
    ATTR_SIDE_BRUSH,
    ATTR_TIME,
    ATTR_TOTAL_AREA,
    ATTR_WIFI_RSSI,
    ATTR_WIFI_SSID,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


class DreameVacuumCoordinator(DataUpdateCoordinator):
    """Dreame Vacuum coordinator."""

    def __init__(
        self,
        hass: HomeAssistant,
        vacuum,
        config_entry,
        device_info: dict[str, Any] | None = None,
    ) -> None:
        """Initialize the coordinator."""
        scan_interval = config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=f"{config_entry.data.get('name', 'Dreame Vacuum')} Coordinator",
            update_interval=timedelta(minutes=scan_interval),
        )
        self.vacuum = vacuum
        self.device_info = device_info or {}

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from the vacuum."""
        try:
            await self.hass.async_add_executor_job(self.vacuum.update)
        except Exception as ex:
            raise UpdateFailed(f"Error communicating with vacuum: {ex}") from ex

        props = self.vacuum.get_properties()

        return {
            ATTR_BATTERY: props.get(self.vacuum.PROP_BATTERY, 0),
            ATTR_AREA: props.get(self.vacuum.PROP_CLEAN_AREA, 0),
            ATTR_TIME: props.get(self.vacuum.PROP_CLEAN_TIME, 0),
            ATTR_TOTAL_AREA: props.get(self.vacuum.PROP_TOTAL_AREA, 0),
            ATTR_ERROR: props.get(self.vacuum.PROP_ERROR, 0),
            ATTR_WIFI_RSSI: props.get(self.vacuum.PROP_WIFI_RSSI, 0),
            ATTR_WIFI_SSID: props.get(self.vacuum.PROP_WIFI_SSID, ""),
            ATTR_DUSTBIN_PRESENT: props.get(
                self.vacuum.PROP_DUSTBIN_PRESENT, True
            ),
            ATTR_MOP_ATTACHED: props.get(self.vacuum.PROP_MOP_ATTACHED, False),
            ATTR_IS_LOCATED: props.get(self.vacuum.PROP_IS_LOCATED, False),
            ATTR_MAIN_BRUSH: props.get(self.vacuum.PROP_MAIN_BRUSH_LIFE, 100),
            ATTR_SIDE_BRUSH: props.get(self.vacuum.PROP_SIDE_BRUSH_LIFE, 100),
            ATTR_FILTER: props.get(self.vacuum.PROP_FILTER_LIFE, 100),
            ATTR_MOP_PAD: props.get(self.vacuum.PROP_MOP_PAD_LIFE, 100),
            ATTR_CLEANING_DAYS: props.get(self.vacuum.PROP_CLEANING_DAYS, 0),
            ATTR_CLEANING_TIMES: props.get(self.vacuum.PROP_CLEANING_TIMES, 0),
            ATTR_CLEANING_TOTAL_AREA: props.get(
                self.vacuum.PROP_CLEANING_TOTAL_AREA, 0
            ),
            ATTR_CLEANING_TOTAL_TIME: props.get(
                self.vacuum.PROP_CLEANING_TOTAL_TIME, 0
            ),
        }
