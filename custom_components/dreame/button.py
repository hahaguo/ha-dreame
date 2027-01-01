"""Dreame Vacuum button platform."""
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.components.button import (
    ButtonEntity,
    ButtonDeviceClass,
)

from .entity import DreameVacuumEntity
from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame Vacuum buttons."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]

    buttons = [
        DreameLocateButton(coordinator, entry),
        DreameFindButton(coordinator, entry),
    ]

    async_add_entities(buttons)


class DreameLocateButton(DreameVacuumEntity, ButtonEntity):
    """Locate button entity."""

    _attr_name = "Locate"
    _attr_device_class = ButtonDeviceClass.IDENTIFY
    _attr_icon = "mdi:magnify"

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the button."""
        super().__init__(coordinator, config_entry, "button_locate")

    async def async_press(self, **kwargs: Any) -> None:
        """Press the button."""
        vacuum = self.coordinator.vacuum
        await self.hass.async_add_executor_job(vacuum.locate)
        await self.coordinator.async_request_refresh()


class DreameFindButton(DreameVacuumEntity, ButtonEntity):
    """Find me button entity."""

    _attr_name = "Find Vacuum"
    _attr_icon = "mdi:map-marker"

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the button."""
        super().__init__(coordinator, config_entry, "button_find")

    async def async_press(self, **kwargs: Any) -> None:
        """Press the button."""
        vacuum = self.coordinator.vacuum
        await self.hass.async_add_executor_job(vacuum.locate)
        await self.coordinator.async_request_refresh()
