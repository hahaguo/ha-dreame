"""Dreame Vacuum platform."""
import logging
from typing import Any

from homeassistant.components.vacuum import (
    StateVacuumEntity,
    VacuumActivity,
    VacuumEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    ATTR_AREA,
    ATTR_ERROR,
    ATTR_TIME,
    ATTR_TOTAL_AREA,
    ATTR_DUSTBIN_PRESENT,
    ATTR_MOP_ATTACHED,
    ATTR_IS_LOCATED,
    ATTR_MAIN_BRUSH,
    ATTR_SIDE_BRUSH,
    ATTR_FILTER,
    ATTR_MOP_PAD,
    ATTR_CLEANING_DAYS,
    ATTR_CLEANING_TIMES,
    ATTR_CLEANING_TOTAL_AREA,
    ATTR_CLEANING_TOTAL_TIME,
    DOMAIN,
    FAN_SPEEDS,
)
from .entity import DreameVacuumEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame Vacuum from a config entry."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    vacuum_entity = DreameVacuumDevice(coordinator, entry)
    async_add_entities([vacuum_entity])


class DreameVacuumDevice(DreameVacuumEntity, StateVacuumEntity):
    """Dreame Vacuum device."""

    _attr_supported_features: VacuumEntityFeature = (
        VacuumEntityFeature.STATE
        | VacuumEntityFeature.START
        | VacuumEntityFeature.PAUSE
        | VacuumEntityFeature.STOP
        | VacuumEntityFeature.RETURN_HOME
        | VacuumEntityFeature.FAN_SPEED
        | VacuumEntityFeature.SEND_COMMAND
        | VacuumEntityFeature.LOCATE
    )

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the vacuum."""
        super().__init__(coordinator, config_entry, "vacuum")
        self.vacuum = coordinator.vacuum
        self._attr_name = None

    @property
    def activity(self) -> VacuumActivity | None:
        """Return the current vacuum activity."""
        if not self.coordinator.data:
            return None

        state_value = self.vacuum.get_properties().get(
            self.vacuum.PROP_STATE, self.vacuum.STATE_CHARGING
        )

        state_map = {
            self.vacuum.STATE_IDLE: VacuumActivity.IDLE,
            self.vacuum.STATE_CLEANING: VacuumActivity.CLEANING,
            self.vacuum.STATE_PAUSED: VacuumActivity.PAUSED,
            self.vacuum.STATE_SLEEPING: VacuumActivity.IDLE,
            self.vacuum.STATE_RETURNING: VacuumActivity.RETURNING,
            self.vacuum.STATE_CHARGING: VacuumActivity.DOCKED,
            self.vacuum.STATE_DOCKED: VacuumActivity.DOCKED,
            self.vacuum.STATE_ERROR: VacuumActivity.ERROR,
            self.vacuum.STATE_MOPPING: VacuumActivity.CLEANING,
        }

        return state_map.get(state_value, VacuumActivity.IDLE)

    @property
    def icon(self) -> str:
        """Return a state-dependent vacuum icon."""
        activity = self.activity
        icons = {
            VacuumActivity.CLEANING: "mdi:robot-vacuum",
            VacuumActivity.RETURNING: "mdi:robot-vacuum-variant",
            VacuumActivity.DOCKED: "mdi:robot-vacuum-variant",
            VacuumActivity.PAUSED: "mdi:robot-vacuum-off",
            VacuumActivity.ERROR: "mdi:robot-vacuum-alert",
            VacuumActivity.IDLE: "mdi:robot-vacuum",
        }
        return icons.get(activity, "mdi:robot-vacuum")

    @property
    def fan_speed(self) -> str | None:
        """Return the fan speed."""
        fan_speed_value = self.vacuum.get_properties().get(
            self.vacuum.PROP_FAN_SPEED
        )

        for speed, value in self.vacuum.FAN_SPEEDS.items():
            if value == fan_speed_value:
                return speed

        return "Standard"

    @property
    def fan_speed_list(self) -> list[str]:
        """Return the list of available fan speeds."""
        return FAN_SPEEDS

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra attributes."""
        attrs = {
            ATTR_AREA: self.coordinator.data.get(ATTR_AREA, 0) / 10000 if self.coordinator.data else 0,
            ATTR_TIME: self.coordinator.data.get(ATTR_TIME, 0) / 60 if self.coordinator.data else 0,
            ATTR_TOTAL_AREA: self.coordinator.data.get(ATTR_TOTAL_AREA, 0) / 10000 if self.coordinator.data else 0,
            ATTR_ERROR: self.coordinator.data.get(ATTR_ERROR, 0) if self.coordinator.data else 0,
            ATTR_DUSTBIN_PRESENT: self.coordinator.data.get(ATTR_DUSTBIN_PRESENT, True) if self.coordinator.data else True,
            ATTR_MOP_ATTACHED: self.coordinator.data.get(ATTR_MOP_ATTACHED, False) if self.coordinator.data else False,
            ATTR_IS_LOCATED: self.coordinator.data.get(ATTR_IS_LOCATED, False) if self.coordinator.data else False,
            "main_brush_remaining": self.coordinator.data.get(ATTR_MAIN_BRUSH, 100) if self.coordinator.data else 100,
            "side_brush_remaining": self.coordinator.data.get(ATTR_SIDE_BRUSH, 100) if self.coordinator.data else 100,
            "filter_remaining": self.coordinator.data.get(ATTR_FILTER, 100) if self.coordinator.data else 100,
            "mop_pad_remaining": self.coordinator.data.get(ATTR_MOP_PAD, 100) if self.coordinator.data else 100,
            "cleaning_days": self.coordinator.data.get(ATTR_CLEANING_DAYS, 0) if self.coordinator.data else 0,
            "cleaning_times": self.coordinator.data.get(ATTR_CLEANING_TIMES, 0) if self.coordinator.data else 0,
            "cleaning_total_area": self.coordinator.data.get(ATTR_CLEANING_TOTAL_AREA, 0) / 10000 if self.coordinator.data else 0,
            "cleaning_total_time": self.coordinator.data.get(ATTR_CLEANING_TOTAL_TIME, 0) / 60 if self.coordinator.data else 0,
        }

        return attrs

    async def async_start(self) -> None:
        """Start cleaning."""
        await self.hass.async_add_executor_job(self.vacuum.start)
        await self.coordinator.async_request_refresh()

    async def async_stop(self, **kwargs: Any) -> None:
        """Stop cleaning."""
        await self.hass.async_add_executor_job(self.vacuum.stop)
        await self.coordinator.async_request_refresh()

    async def async_pause(self) -> None:
        """Pause cleaning."""
        await self.hass.async_add_executor_job(self.vacuum.pause)
        await self.coordinator.async_request_refresh()

    async def async_return_to_base(self, **kwargs: Any) -> None:
        """Return to base."""
        await self.hass.async_add_executor_job(self.vacuum.home)
        await self.coordinator.async_request_refresh()

    async def async_set_fan_speed(self, fan_speed: str, **kwargs: Any) -> None:
        """Set fan speed."""
        await self.hass.async_add_executor_job(self.vacuum.set_fan_speed, fan_speed)
        await self.coordinator.async_request_refresh()

    async def async_send_command(self, command: str, params: dict | list[str] | None = None, **kwargs: Any) -> None:
        """Send a command to vacuum."""
        if params is None:
            params = []

        ok = await self.hass.async_add_executor_job(
            self.vacuum.send_command, command, params
        )
        if not ok:
            raise HomeAssistantError(f"Failed to send command: {command}")
        await self.coordinator.async_request_refresh()

    async def async_locate(self, **kwargs: Any) -> None:
        """Locate vacuum."""
        await self.hass.async_add_executor_job(self.vacuum.locate)
