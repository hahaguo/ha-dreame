"""Dreame Vacuum sensor platform."""
import logging
from datetime import datetime, timezone
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.icon import icon_for_battery_level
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
from .entity import (
    DreameVacuumSensorEntity,
    entity_category_from_spec,
    is_cloud_vacuum,
)
from .properties import CLOUD_SENSORS, ENUMS, localized_entity_name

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

    if is_cloud_vacuum(coordinator.vacuum):
        sensors.extend(
            DreameCloudSensor(coordinator, entry, spec)
            for spec in CLOUD_SENSORS
        )

    async_add_entities(sensors)


class DreameBatterySensor(DreameVacuumSensorEntity, SensorEntity):
    """Battery level sensor."""

    _attr_name = "电池"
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

    @property
    def icon(self) -> str:
        """Return a dynamic battery icon."""
        level = None
        if self.coordinator.data:
            level = self.coordinator.data.get(ATTR_BATTERY)
        charging = False
        vacuum = self.coordinator.vacuum
        getter = getattr(vacuum, "get_charging_state", None)
        if callable(getter):
            charging = bool(getter())
        else:
            props = vacuum.get_properties()
            charging = props.get(
                getattr(vacuum, "PROP_STATE", None)
            ) == getattr(vacuum, "STATE_CHARGING", None)
        if level is None:
            return "mdi:battery"
        try:
            return icon_for_battery_level(int(level), charging)
        except (TypeError, ValueError):
            return "mdi:battery"


class DreameAreaSensor(DreameVacuumSensorEntity, SensorEntity):
    """Current cleaning area sensor."""

    _attr_name = "清洁面积"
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

    _attr_name = "清洁时间"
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

    _attr_name = "错误代码"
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

    _attr_name = "WiFi 信号"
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

    _attr_name = "主刷寿命"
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

    _attr_name = "边刷寿命"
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

    _attr_name = "滤网寿命"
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

    _attr_name = "拖布寿命"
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

    _attr_name = "累计清洁面积"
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

    _attr_name = "累计清洁时间"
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


class DreameCloudSensor(DreameVacuumSensorEntity, SensorEntity):
    """Generic S50 Pro cloud sensor."""

    def __init__(self, coordinator, config_entry, spec) -> None:
        """Initialize the cloud sensor."""
        super().__init__(
            coordinator, config_entry, f"cloud_sensor_{spec.key}"
        )
        self.spec = spec
        self._attr_name = localized_entity_name(spec.name)
        if spec.icon:
            self._attr_icon = spec.icon
        if spec.unit:
            self._attr_native_unit_of_measurement = spec.unit
        if spec.device_class:
            self._attr_device_class = SensorDeviceClass(spec.device_class)
        if spec.state_class:
            self._attr_state_class = SensorStateClass(spec.state_class)
        category = entity_category_from_spec(spec.category)
        if category is not None:
            self._attr_entity_category = category

    @property
    def native_value(self) -> Any:
        """Return the current sensor value."""
        vacuum = self.coordinator.vacuum
        value = vacuum.get_entity_value(self.spec)
        if value is None:
            return None
        if self.spec.enum:
            mapping = ENUMS.get(self.spec.enum, {})
            try:
                key = int(float(value)) if not isinstance(value, bool) else int(value)
            except (TypeError, ValueError):
                key = value
            if mapping:
                return mapping.get(key, f"Unknown ({value})")
            return str(value)
        if self.spec.device_class == "timestamp":
            try:
                return datetime.fromtimestamp(
                    int(float(value)), tz=timezone.utc
                )
            except (TypeError, ValueError, OSError, OverflowError):
                return None
        if self.spec.key in (
            "cleaning_progress",
            "drying_progress",
            "cleaning_count",
        ):
            try:
                return int(float(value))
            except (TypeError, ValueError):
                return value
        if self.spec.key == "stream_status":
            return str(value)
        return value

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return diagnostic attributes for problem/maintenance sensors."""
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
