"""Dreame Vacuum switch platform."""
from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory

from .entity import (
    DreameVacuumEntity,
    entity_category_from_spec,
    is_cloud_vacuum,
)
from .const import DOMAIN
from .properties import CLOUD_SWITCHES, localized_entity_name


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame Vacuum switches."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]

    if is_cloud_vacuum(coordinator.vacuum):
        switches = [
            DreameCloudSwitch(coordinator, entry, spec)
            for spec in CLOUD_SWITCHES
        ]
    else:
        switches = [
            DreameChildLockSwitch(coordinator, entry),
            DreameDoNotDisturbSwitch(coordinator, entry),
        ]

    async_add_entities(switches)


class DreameCloudSwitch(DreameVacuumEntity, SwitchEntity):
    """Generic S50 Pro cloud switch."""

    def __init__(self, coordinator, config_entry, spec) -> None:
        """Initialize the cloud switch."""
        super().__init__(coordinator, config_entry, f"switch_{spec.key}")
        self.spec = spec
        self._attr_name = localized_entity_name(spec.name)
        if spec.icon:
            self._attr_icon = spec.icon
        category = entity_category_from_spec(spec.category)
        if category is not None:
            self._attr_entity_category = category

    @property
    def is_on(self) -> bool | None:
        """Return the switch state."""
        value = self.coordinator.vacuum.get_entity_value(self.spec)
        if value is None:
            return None
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            try:
                return bool(int(float(value)))
            except (TypeError, ValueError):
                return bool(value)
        try:
            return bool(int(float(value)))
        except (TypeError, ValueError):
            return bool(value)

    async def _async_set(self, state: bool) -> None:
        ok = await self.hass.async_add_executor_job(
            self.coordinator.vacuum.set_entity_value,
            self.spec,
            state,
        )
        if not ok:
            raise HomeAssistantError(f"Failed to set {self.spec.name}")
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the switch."""
        await self._async_set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the switch."""
        await self._async_set(False)


class DreameChildLockSwitch(DreameVacuumEntity, SwitchEntity):
    """Child lock switch entity."""

    _attr_name = "童锁"
    _attr_icon = "mdi:lock"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the switch."""
        super().__init__(coordinator, config_entry, "switch_child_lock")
        self._attr_is_on = False

    @property
    def is_on(self) -> bool:
        """Return the state of the switch."""
        # This would be implemented based on actual device response
        return self._attr_is_on

    async def async_turn_on(self, **kwargs) -> None:
        """Turn on the switch."""
        # Implementation would call vacuum command
        self._attr_is_on = True
        self._attr_extra_state_attributes = {"child_lock": "on"}
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        """Turn off the switch."""
        # Implementation would call vacuum command
        self._attr_is_on = False
        self._attr_extra_state_attributes = {"child_lock": "off"}
        self.async_write_ha_state()


class DreameDoNotDisturbSwitch(DreameVacuumEntity, SwitchEntity):
    """Do not disturb switch entity."""

    _attr_name = "请勿打扰"
    _attr_icon = "mdi:moon-waning-crescent"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the switch."""
        super().__init__(coordinator, config_entry, "switch_dnd")
        self._attr_is_on = False

    @property
    def is_on(self) -> bool:
        """Return the state of the switch."""
        return self._attr_is_on

    async def async_turn_on(self, **kwargs) -> None:
        """Turn on the switch."""
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        """Turn off the switch."""
        self._attr_is_on = False
        self.async_write_ha_state()
