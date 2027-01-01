"""Dreame Vacuum binary sensor platform."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import (
    DreameVacuumEntity,
    entity_category_from_spec,
    is_cloud_vacuum,
)
from .properties import CLOUD_BINARY_SENSORS, localized_entity_name


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame Vacuum binary sensors."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    if not is_cloud_vacuum(coordinator.vacuum):
        async_add_entities([])
        return

    async_add_entities(
        DreameCloudBinarySensor(coordinator, entry, spec)
        for spec in CLOUD_BINARY_SENSORS
    )


class DreameCloudBinarySensor(DreameVacuumEntity, BinarySensorEntity):
    """Generic S50 Pro cloud binary sensor."""

    def __init__(self, coordinator, config_entry, spec) -> None:
        """Initialize the binary sensor."""
        super().__init__(
            coordinator, config_entry, f"binary_sensor_{spec.key}"
        )
        self.spec = spec
        self._attr_name = localized_entity_name(spec.name)
        if spec.icon:
            self._attr_icon = spec.icon
        if spec.device_class:
            self._attr_device_class = BinarySensorDeviceClass(spec.device_class)
        category = entity_category_from_spec(spec.category)
        if category is not None:
            self._attr_entity_category = category

    @property
    def is_on(self) -> bool | None:
        """Return the binary sensor state."""
        value = self.coordinator.vacuum.get_entity_value(self.spec)
        if self.spec.key == "charging_state":
            return bool(value)
        if self.spec.key == "mechanical_foot_status":
            return value is not None and int(float(value)) == 1
        if self.spec.key in ("lds_status", "problem", "maintenance"):
            return bool(value)
        return bool(value)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return diagnostic attributes."""
        vacuum = self.coordinator.vacuum
        if self.spec.key == "problem":
            return {
                "error_code": vacuum.get_property("ERROR", 0),
                "faults": vacuum.get_property("FAULTS", ""),
            }
        if self.spec.key == "maintenance":
            attrs = {}
            for name in (
                "MAIN_BRUSH_LEFT",
                "SIDE_BRUSH_LEFT",
                "FILTER_LEFT",
                "SENSOR_DIRTY_LEFT",
                "WHEEL_DIRTY_LEFT",
            ):
                value = vacuum.get_property(name)
                if value is not None:
                    attrs[name.lower()] = value
            return attrs
        return {}
