"""Dreame Vacuum switch platform."""
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory

from .entity import DreameVacuumEntity
from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame Vacuum switches."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]

    switches = [
        DreameChildLockSwitch(coordinator, entry),
        DreameDoNotDisturbSwitch(coordinator, entry),
    ]

    async_add_entities(switches)


class DreameChildLockSwitch(DreameVacuumEntity, SwitchEntity):
    """Child lock switch entity."""

    _attr_name = "Child Lock"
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

    _attr_name = "Do Not Disturb"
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
