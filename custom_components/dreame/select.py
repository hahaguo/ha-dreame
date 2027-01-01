"""Dreame Vacuum select platform."""
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.components.select import SelectEntity, SelectEntityDescription

from .const import (
    DOMAIN,
    FAN_SPEEDS,
    WATER_FLOW,
)
from .entity import DreameVacuumEntity

_LOGGER = logging.getLogger(__name__)


SELECT_DESCRIPTIONS: tuple[SelectEntityDescription, ...] = (
    SelectEntityDescription(
        key="fan_speed",
        name="Fan Speed",
        options=FAN_SPEEDS,
        icon="mdi:fan",
    ),
    SelectEntityDescription(
        key="water_level",
        name="Water Level",
        options=WATER_FLOW,
        icon="mdi:water",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame Vacuum selects."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]

    selects = []

    for description in SELECT_DESCRIPTIONS:
        selects.append(DreameVacuumSelect(coordinator, entry, description))

    async_add_entities(selects)


class DreameVacuumSelect(DreameVacuumEntity, SelectEntity):
    """Select entity for Dreame Vacuum."""

    def __init__(self, coordinator, config_entry, description) -> None:
        """Initialize the select."""
        super().__init__(coordinator, config_entry, f"select_{description.key}")
        self.entity_description = description
        self._attr_current_option = None

    @property
    def current_option(self) -> str | None:
        """Return the current selected option."""
        vacuum = self.coordinator.vacuum

        if self.entity_description.key == "fan_speed":
            speed_value = vacuum.get_properties().get(vacuum.PROP_FAN_SPEED)
            for speed, value in vacuum.FAN_SPEEDS.items():
                if value == speed_value:
                    return speed
            return "Standard"

        elif self.entity_description.key == "water_level":
            level_value = vacuum.get_properties().get(vacuum.PROP_WATER_LEVEL)
            for level, value in vacuum.WATER_LEVELS.items():
                if value == level_value:
                    return level
            return "Medium"

        return None

    async def async_select_option(self, option: str) -> None:
        """Update the current selected option."""
        vacuum = self.coordinator.vacuum

        if self.entity_description.key == "fan_speed":
            await self.hass.async_add_executor_job(vacuum.set_fan_speed, option)
        elif self.entity_description.key == "water_level":
            await self.hass.async_add_executor_job(vacuum.set_water_level, option)

        await self.coordinator.async_request_refresh()
