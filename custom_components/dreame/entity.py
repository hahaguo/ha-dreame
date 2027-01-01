"""Dreame Vacuum entity."""
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_NAME,
    CONF_TOKEN,
    DEFAULT_NAME,
    DOMAIN,
    MANUFACTURER,
)


class DreameVacuumEntity(CoordinatorEntity):
    """Base class for Dreame Vacuum entities."""

    def __init__(self, coordinator, config_entry, unique_id_suffix: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.config_entry = config_entry
        self._attr_has_entity_name = True
        self._attr_unique_id = (
            f"{config_entry.data.get(CONF_TOKEN, 'unknown')}_{unique_id_suffix}"
        )

        vacuum_info = getattr(coordinator, "device_info", None) or {}
        device_kwargs = {
            "identifiers": {(DOMAIN, config_entry.entry_id)},
            "name": config_entry.data.get(CONF_NAME, DEFAULT_NAME),
            "manufacturer": MANUFACTURER,
        }
        if model := vacuum_info.get("model"):
            device_kwargs["model"] = model
        if sw_version := vacuum_info.get("fw_ver"):
            device_kwargs["sw_version"] = sw_version
        self._attr_device_info = DeviceInfo(**device_kwargs)


class DreameVacuumSensorEntity(DreameVacuumEntity):
    """Base class for Dreame Vacuum sensors."""


def entity_category_from_spec(category: str | None):
    """Return an HA EntityCategory for a spec category."""
    from homeassistant.const import EntityCategory

    if category == "diagnostic":
        return EntityCategory.DIAGNOSTIC
    if category == "config":
        return EntityCategory.CONFIG
    return None


def is_cloud_vacuum(vacuum) -> bool:
    """Return True when the vacuum adapter supports cloud S50 entities."""
    return bool(getattr(vacuum, "is_cloud", False))
