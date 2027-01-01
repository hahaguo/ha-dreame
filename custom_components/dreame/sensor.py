"""Dreame Vacuum sensor platform."""
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.components.sensor import (
    SensorEntity,
    SensorDeviceClass,
    SensorStateClass,
)

from .const import (
    ATTR_BATTERY,
    ATTR_AREA,
    ATTR_TIME,
    ATTR_ERROR,
    ATTR_WIFI_RSSI,
    ATTR_MAIN_BRUSH,
    ATTR_SIDE_BRUSH,
    ATTR_FILTER,
    ATTR_MOP_PAD,
    ATTR_CLEANING_TOTAL_AREA,
    ATTR_CLEANING_TOTAL_TIME,
    ERROR_CODE_MAP,
    DOMAIN,
)
from .entity import DreameVacuumSensorEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Dreame Vacuum sensors."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]

    sensors = [
        DreameBatterySensor(coordinator, entry),
        DreameAreaSensor(coordinator, entry),
        DreameCleaningTimeSensor(coordinator, entry),
        DreameErrorSensor(coordinator, entry),
        DreameWifiRssiSensor(coordinator, entry),
        DreameMainBrushSensor(coordinator, entry),
        DreameSideBrushSensor(coordinator, entry),
        DreameFilterSensor(coordinator, entry),
        DreameMopPadSensor(coordinator, entry),
        DreameTotalAreaSensor(coordinator, entry),
        DreameTotalTimeSensor(coordinator, entry),
    ]

    async_add_entities(sensors)


class DreameBatterySensor(DreameVacuumSensorEntity, SensorEntity):
    """Battery level sensor."""

    _attr_name = "Battery"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "%"

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, config_entry, "battery")

    @property
    def native_value(self) -> int | None:
        """Return the sensor value."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(ATTR_BATTERY)


class DreameAreaSensor(DreameVacuumSensorEntity, SensorEntity):
    """Current cleaning area sensor."""

    _attr_name = "Cleaning Area"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "m²"
    _attr_icon = "mdi:floor-plan"

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, config_entry, "area")

    @property
    def native_value(self) -> float | None:
        """Return the sensor value."""
        if not self.coordinator.data:
            return None
        area = self.coordinator.data.get(ATTR_AREA, 0)
        return round(area / 10000, 2) if area else None


class DreameCleaningTimeSensor(DreameVacuumSensorEntity, SensorEntity):
    """Current cleaning time sensor."""

    _attr_name = "Cleaning Time"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "min"
    _attr_icon = "mdi:timer"

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, config_entry, "cleaning_time")

    @property
    def native_value(self) -> int | None:
        """Return the sensor value."""
        if not self.coordinator.data:
            return None
        time_val = self.coordinator.data.get(ATTR_TIME, 0)
        return round(time_val / 60) if time_val else None


class DreameErrorSensor(DreameVacuumSensorEntity, SensorEntity):
    """Error code sensor."""

    _attr_name = "Error Code"
    _attr_icon = "mdi:alert-circle"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, config_entry, "error")

    @property
    def native_value(self) -> str:
        """Return the sensor value."""
        if not self.coordinator.data:
            return "Unknown"
        error_code = self.coordinator.data.get(ATTR_ERROR, 0)
        return ERROR_CODE_MAP.get(error_code, f"Error {error_code}")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra attributes."""
        if not self.coordinator.data:
            return {}
        return {"error_code": self.coordinator.data.get(ATTR_ERROR, 0)}


class DreameWifiRssiSensor(DreameVacuumSensorEntity, SensorEntity):
    """WiFi signal strength sensor."""

    _attr_name = "WiFi Signal"
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "dBm"
    _attr_icon = "mdi:wifi"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, config_entry, "wifi_rssi")

    @property
    def native_value(self) -> int | None:
        """Return the sensor value."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(ATTR_WIFI_RSSI)


class DreameMainBrushSensor(DreameVacuumSensorEntity, SensorEntity):
    """Main brush life sensor."""

    _attr_name = "Main Brush Life"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "%"
    _attr_icon = "mdi:broom"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, config_entry, "main_brush")

    @property
    def native_value(self) -> int | None:
        """Return the sensor value."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(ATTR_MAIN_BRUSH)


class DreameSideBrushSensor(DreameVacuumSensorEntity, SensorEntity):
    """Side brush life sensor."""

    _attr_name = "Side Brush Life"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "%"
    _attr_icon = "mdi:broom"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, config_entry, "side_brush")

    @property
    def native_value(self) -> int | None:
        """Return the sensor value."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(ATTR_SIDE_BRUSH)


class DreameFilterSensor(DreameVacuumSensorEntity, SensorEntity):
    """Filter life sensor."""

    _attr_name = "Filter Life"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "%"
    _attr_icon = "mdi:air-filter"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, config_entry, "filter")

    @property
    def native_value(self) -> int | None:
        """Return the sensor value."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(ATTR_FILTER)


class DreameMopPadSensor(DreameVacuumSensorEntity, SensorEntity):
    """Mop pad life sensor."""

    _attr_name = "Mop Pad Life"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "%"
    _attr_icon = "mdi:water"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, config_entry, "mop_pad")

    @property
    def native_value(self) -> int | None:
        """Return the sensor value."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(ATTR_MOP_PAD)


class DreameTotalAreaSensor(DreameVacuumSensorEntity, SensorEntity):
    """Total cleaned area sensor."""

    _attr_name = "Total Cleaned Area"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = "m²"
    _attr_icon = "mdi:floor-plan"

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, config_entry, "total_area")

    @property
    def native_value(self) -> float | None:
        """Return the sensor value."""
        if not self.coordinator.data:
            return None
        area = self.coordinator.data.get(ATTR_CLEANING_TOTAL_AREA, 0)
        return round(area / 10000, 2) if area else None


class DreameTotalTimeSensor(DreameVacuumSensorEntity, SensorEntity):
    """Total cleaning time sensor."""

    _attr_name = "Total Cleaning Time"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = "h"
    _attr_icon = "mdi:timer"

    def __init__(self, coordinator, config_entry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, config_entry, "total_time")

    @property
    def native_value(self) -> float | None:
        """Return the sensor value."""
        if not self.coordinator.data:
            return None
        time_val = self.coordinator.data.get(ATTR_CLEANING_TOTAL_TIME, 0)
        return round(time_val / 3600, 1) if time_val else None
