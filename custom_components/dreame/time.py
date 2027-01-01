"""Dreame Vacuum time platform."""
from __future__ import annotations

from datetime import time as dt_time
from typing import Any

from homeassistant.components.time import TimeEntity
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
from .properties import CLOUD_TIMES, localized_entity_name


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame Vacuum time entities."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    if not is_cloud_vacuum(coordinator.vacuum):
        async_add_entities([])
        return

    async_add_entities(
        DreameCloudTime(coordinator, entry, spec)
        for spec in CLOUD_TIMES
    )


class DreameCloudTime(DreameVacuumEntity, TimeEntity):
    """Generic S50 Pro cloud time entity."""

    def __init__(self, coordinator, config_entry, spec) -> None:
        """Initialize the cloud time entity."""
        super().__init__(coordinator, config_entry, f"time_{spec.key}")
        self.spec = spec
        self._attr_name = localized_entity_name(spec.name)
        if spec.icon:
            self._attr_icon = spec.icon
        category = entity_category_from_spec(spec.category)
        if category is not None:
            self._attr_entity_category = category

    @property
    def native_value(self) -> dt_time | None:
        """Return the current time value."""
        value = self.coordinator.vacuum.get_entity_value(self.spec)
        if value is None:
            return None
        if isinstance(value, dt_time):
            return value
        text = str(value).strip()
        parts = text.split(":")
        if len(parts) < 2:
            return None
        try:
            hour = int(parts[0])
            minute = int(parts[1][:2])
            return dt_time(hour=hour, minute=minute)
        except (TypeError, ValueError):
            return None

    async def async_set_value(self, value: dt_time) -> None:
        """Set a new time value."""
        if value is None:
            raise HomeAssistantError(f"Invalid value for {self.spec.name}")
        formatted = f"{value.hour:02d}:{value.minute:02d}"
        ok = await self.hass.async_add_executor_job(
            self.coordinator.vacuum.set_entity_value,
            self.spec,
            formatted,
        )
        if not ok:
            raise HomeAssistantError(f"Failed to set {self.spec.name}")
        await self.coordinator.async_request_refresh()
