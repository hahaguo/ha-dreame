"""Dreame Vacuum button platform."""
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.components.button import (
    ButtonEntity,
    ButtonDeviceClass,
)

from .entity import (
    DreameVacuumEntity,
    entity_category_from_spec,
    is_cloud_vacuum,
)
from .const import DOMAIN
from .properties import CLOUD_BUTTONS, localized_entity_name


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
    if is_cloud_vacuum(coordinator.vacuum):
        buttons.extend(
            DreameCloudButton(coordinator, entry, spec)
            for spec in CLOUD_BUTTONS
        )

    async_add_entities(buttons)


class DreameCloudButton(DreameVacuumEntity, ButtonEntity):
    """Generic S50 Pro cloud button."""

    def __init__(self, coordinator, config_entry, spec) -> None:
        """Initialize the cloud button."""
        super().__init__(coordinator, config_entry, f"button_{spec.key}")
        self.spec = spec
        self._attr_name = localized_entity_name(spec.name)
        if spec.icon:
            self._attr_icon = spec.icon
        category = entity_category_from_spec(spec.category)
        if category is not None:
            self._attr_entity_category = category

    async def async_press(self, **kwargs: Any) -> None:
        """Press the button."""
        method = getattr(self.coordinator.vacuum, self.spec.value or "", None)
        if method is None:
            raise HomeAssistantError(f"Unsupported action: {self.spec.name}")
        ok = await self.hass.async_add_executor_job(method)
        if not ok:
            raise HomeAssistantError(f"Failed to run {self.spec.name}")
        await self.coordinator.async_request_refresh()


class DreameLocateButton(DreameVacuumEntity, ButtonEntity):
    """Locate button entity."""

    _attr_name = "定位"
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

    _attr_name = "寻找扫地机"
    _attr_icon = "mdi:map-marker"

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the button."""
        super().__init__(coordinator, config_entry, "button_find")

    async def async_press(self, **kwargs: Any) -> None:
        """Press the button."""
        vacuum = self.coordinator.vacuum
        await self.hass.async_add_executor_job(vacuum.locate)
        await self.coordinator.async_request_refresh()
