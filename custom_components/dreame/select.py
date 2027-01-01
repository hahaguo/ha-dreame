"""Dreame Vacuum select platform."""
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.components.select import SelectEntity, SelectEntityDescription

from .const import (
    DOMAIN,
    FAN_SPEEDS,
    WATER_FLOW,
)
from .entity import (
    DreameVacuumEntity,
    entity_category_from_spec,
    is_cloud_vacuum,
)
from .properties import CLOUD_SELECTS, localized_entity_name

_LOGGER = logging.getLogger(__name__)


SELECT_DESCRIPTIONS: tuple[SelectEntityDescription, ...] = (
    SelectEntityDescription(
        key="fan_speed",
        name="风速",
        options=FAN_SPEEDS,
        icon="mdi:fan",
    ),
    SelectEntityDescription(
        key="water_level",
        name="水量",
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

    if is_cloud_vacuum(coordinator.vacuum):
        selects = [
            DreameCloudSelect(coordinator, entry, spec)
            for spec in CLOUD_SELECTS
        ]
    else:
        selects = [
            DreameVacuumSelect(coordinator, entry, description)
            for description in SELECT_DESCRIPTIONS
        ]

    async_add_entities(selects)


class DreameCloudSelect(DreameVacuumEntity, SelectEntity):
    """Generic S50 Pro cloud select entity."""

    def __init__(self, coordinator, config_entry, spec) -> None:
        """Initialize the cloud select."""
        super().__init__(coordinator, config_entry, f"select_{spec.key}")
        self.spec = spec
        self._attr_name = localized_entity_name(spec.name)
        if spec.icon:
            self._attr_icon = spec.icon
        category = entity_category_from_spec(spec.category)
        if category is not None:
            self._attr_entity_category = category
        self._attr_options = [label for label, _ in spec.options]

    @staticmethod
    def _matches(wire_value, raw_value) -> bool:
        if isinstance(wire_value, str):
            return str(raw_value) == wire_value
        try:
            if isinstance(raw_value, bool):
                return int(raw_value) == int(wire_value)
            return int(float(raw_value)) == int(wire_value)
        except (TypeError, ValueError):
            return raw_value == wire_value

    @property
    def current_option(self) -> str | None:
        """Return the currently selected option."""
        raw_value = self.coordinator.vacuum.get_entity_value(self.spec)
        if raw_value is None:
            return None
        for label, wire_value in self.spec.options:
            if self._matches(wire_value, raw_value):
                return label
        return None

    async def async_select_option(self, option: str) -> None:
        """Set the selected option."""
        options = {label: value for label, value in self.spec.options}
        if option not in options:
            raise HomeAssistantError(f"Invalid option: {option}")
        ok = await self.hass.async_add_executor_job(
            self.coordinator.vacuum.set_entity_value,
            self.spec,
            options[option],
        )
        if not ok:
            raise HomeAssistantError(f"Failed to set {self.spec.name}")
        await self.coordinator.async_request_refresh()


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
