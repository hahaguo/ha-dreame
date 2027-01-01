"""Dreame Vacuum number platform."""
from __future__ import annotations

from typing import Any

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import (
    DreameVacuumEntity,
    entity_category_from_spec,
    is_cloud_vacuum,
)
from .properties import CLOUD_NUMBERS, localized_entity_name


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame Vacuum number entities."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    if not is_cloud_vacuum(coordinator.vacuum):
        async_add_entities([])
        return

    async_add_entities(
        DreameCloudNumber(coordinator, entry, spec)
        for spec in CLOUD_NUMBERS
    )


class DreameCloudNumber(DreameVacuumEntity, NumberEntity):
    """Generic S50 Pro cloud number entity."""

    def __init__(self, coordinator, config_entry, spec) -> None:
        """Initialize the cloud number."""
        super().__init__(coordinator, config_entry, f"number_{spec.key}")
        self.spec = spec
        self._attr_name = localized_entity_name(spec.name)
        if spec.icon:
            self._attr_icon = spec.icon
        if spec.unit:
            self._attr_native_unit_of_measurement = spec.unit
        if spec.device_class in NumberDeviceClass.__members__.values() or (
            spec.device_class in [item.value for item in NumberDeviceClass]
        ):
            self._attr_device_class = NumberDeviceClass(spec.device_class)
        self._attr_native_min_value = spec.extra.get("min", 0)
        self._attr_native_max_value = spec.extra.get("max", 100)
        self._attr_native_step = spec.extra.get("step", 1)
        self._attr_mode = NumberMode.SLIDER
        category = entity_category_from_spec(spec.category)
        if category is not None:
            self._attr_entity_category = category

    @property
    def native_value(self) -> float | None:
        """Return the current value."""
        value = self.coordinator.vacuum.get_entity_value(self.spec)
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    async def async_set_native_value(self, value: float) -> None:
        """Set a new value."""
        if float(value).is_integer():
            target: int | float = int(value)
        else:
            target = value
        ok = await self.hass.async_add_executor_job(
            self.coordinator.vacuum.set_entity_value,
            self.spec,
            target,
        )
        if not ok:
            raise HomeAssistantError(f"Failed to set {self.spec.name}")
        await self.coordinator.async_request_refresh()
