"""S50 Pro cloud vacuum adapter.

Extends the base cloud adapter with full property polling, auto-switch/AI
settings, and actions for the Dreame S50 Pro (r9506).
"""
from __future__ import annotations

import json
import logging
from typing import Any

from .dreame_cloud import DreameCloudError, DreameCloudVacuum
from .properties import (
    ACTION_IDS,
    AI_BIT_FLAGS,
    AUTO_SWITCH_KEYS,
    PROPERTY_IDS,
    REQUESTED_PROPERTY_NAMES,
    STR_AI_KEYS,
    EntitySpec,
)

_LOGGER = logging.getLogger(__name__)

_SEEN_IDS: set[tuple[int, int]] = set()
POLL_PROPERTY_IDS: list[tuple[int, int]] = []
for _name in REQUESTED_PROPERTY_NAMES:
    _pid = PROPERTY_IDS[_name]
    if _pid not in _SEEN_IDS:
        _SEEN_IDS.add(_pid)
        POLL_PROPERTY_IDS.append(_pid)

BATCH_SIZE = 15


class DreameS50CloudVacuum(DreameCloudVacuum):
    """Cloud-backed S50 Pro vacuum adapter with all global settings."""

    is_cloud = True
    _PROPERTY_IDS = POLL_PROPERTY_IDS

    def __init__(
        self,
        username: str,
        password: str,
        country: str = "cn",
        did: str = "",
        mac: str = "",
        model: str = "",
        name: str = "",
        bind_domain: str = "",
        version: str = "",
    ) -> None:
        super().__init__(
            username=username,
            password=password,
            country=country,
            did=did,
            mac=mac,
            model=model,
            name=name,
            bind_domain=bind_domain,
            version=version,
        )
        self._raw: dict[str, Any] = {}
        self._available_props: set[str] = set()
        self._auto_data: dict[str, Any] = {}
        self._ai_data: dict[str, bool] = {}
        self._dnd_tasks: list[dict[str, Any]] = []
        self._off_peak: dict[str, Any] = {
            "enable": False,
            "startTime": "22:00",
            "endTime": "08:00",
        }

    # ------------------------------------------------------------------
    # Parsing helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_json(value: Any, default: Any = None) -> Any:
        if isinstance(value, str):
            try:
                return json.loads(value)
            except (TypeError, ValueError):
                return default
        if isinstance(value, (dict, list)):
            return value
        return default

    @staticmethod
    def _split_group_value(value: int, mop_pad_lifting: bool = True) -> list[int]:
        if value is None:
            return []
        low = (value & 0x03) if mop_pad_lifting else (value & 1)
        byte1 = (value >> 8) & -769
        byte2 = value >> 16
        return [low, byte1, byte2]

    @staticmethod
    def _combine_group_value(values: list[int]) -> int:
        if not values or len(values) != 3:
            return 0
        return ((((0 ^ values[2]) << 8) ^ values[1]) << 8) ^ values[0]

    @staticmethod
    def _parse_auto(value: Any) -> dict[str, Any]:
        result: dict[str, Any] = {}
        settings = DreameS50CloudVacuum._parse_json(value)
        items: list[Any] = []
        if isinstance(settings, dict):
            items = [settings]
        elif isinstance(settings, list):
            items = settings
        key_to_name = {key: name for name, key in AUTO_SWITCH_KEYS.items()}
        for item in items:
            if not isinstance(item, dict):
                continue
            key = item.get("k")
            name = key_to_name.get(key)
            if name is not None:
                result[name] = item.get("v")
        return result

    @staticmethod
    def _parse_ai(value: Any) -> dict[str, bool]:
        result: dict[str, bool] = {}
        if isinstance(value, str):
            parsed = DreameS50CloudVacuum._parse_json(value)
            if isinstance(parsed, dict):
                for name, key in STR_AI_KEYS.items():
                    if key in parsed:
                        result[name] = bool(parsed[key])
                return result
            if isinstance(parsed, int):
                value = parsed
            else:
                return result
        if isinstance(value, bool):
            value = int(value)
        if isinstance(value, int):
            for name, bit in AI_BIT_FLAGS.items():
                result[name] = bool(value & bit)
        return result

    @staticmethod
    def _parse_dnd_tasks(value: Any) -> list[dict[str, Any]]:
        parsed = DreameS50CloudVacuum._parse_json(value)
        if isinstance(parsed, list):
            return [dict(item) for item in parsed if isinstance(item, dict)]
        if isinstance(parsed, dict):
            return [dict(parsed)]
        return []

    @staticmethod
    def _parse_off_peak(value: Any) -> dict[str, Any]:
        default = {
            "enable": False,
            "startTime": "22:00",
            "endTime": "08:00",
        }
        parsed = DreameS50CloudVacuum._parse_json(value)
        if not isinstance(parsed, dict):
            return default
        return {
            "enable": bool(parsed.get("enable", False)),
            "startTime": str(parsed.get("startTime") or "22:00"),
            "endTime": str(parsed.get("endTime") or "08:00"),
        }

    @staticmethod
    def _normalize_time(value: Any) -> str:
        if value is None:
            return ""
        if hasattr(value, "hour") and hasattr(value, "minute"):
            return f"{value.hour:02d}:{value.minute:02d}"
        text = str(value).strip()
        if len(text) >= 5 and ":" in text:
            parts = text.split(":")
            try:
                hour = int(parts[0])
                minute = int(parts[1][:2])
                return f"{hour:02d}:{minute:02d}"
            except (TypeError, ValueError):
                return text
        return text

    # ------------------------------------------------------------------
    # Update / property access
    # ------------------------------------------------------------------
    def update(self) -> None:
        """Fetch all properties from the Dreame cloud."""
        values: dict[tuple[int, int], Any] = {}
        ids = list(self._PROPERTY_IDS)
        for offset in range(0, len(ids), BATCH_SIZE):
            chunk = ids[offset : offset + BATCH_SIZE]
            result = self.client.get_properties(
                self.did, self.bind_domain, chunk
            )
            if result:
                values.update(result)
        if not values:
            raise DreameCloudError("No properties returned by the device")

        raw: dict[str, Any] = {}
        available: set[str] = set()
        for name in REQUESTED_PROPERTY_NAMES:
            pid = PROPERTY_IDS[name]
            if pid in values:
                raw[name] = values[pid]
                available.add(name)
        self._raw = raw
        self._available_props = available
        self._auto_data = self._parse_auto(raw.get("AUTO_SWITCH_SETTINGS"))
        self._ai_data = self._parse_ai(raw.get("AI_OBSTACLE_DETECTION"))
        self._dnd_tasks = self._parse_dnd_tasks(raw.get("DND_TASK"))
        self._off_peak = self._parse_off_peak(raw.get("OFF_PEAK_CHARGING"))
        self._rebuild_legacy_properties()

    def _rebuild_legacy_properties(self) -> None:
        raw = self._raw

        def get(name: str, default: Any = None) -> Any:
            return raw.get(name, default)

        error = self._as_int(get("ERROR"), 0) or 0
        faults_raw = get("FAULTS")
        faults = 0
        if faults_raw not in (None, ""):
            faults = self._as_int(faults_raw, 0) or 0

        area_m2 = self._as_float(get("CLEANED_AREA"), 0.0)
        cleaning_minutes = self._as_float(get("CLEANING_TIME"), 0.0)
        total_area_m2 = self._as_float(get("TOTAL_CLEANED_AREA"), 0.0)
        total_minutes = self._as_float(get("TOTAL_CLEANING_TIME"), 0.0)
        water_tank = self._as_int(get("WATER_TANK"), 0)
        reloc = get("RELOCATION_STATUS")

        def optional_int(name: str) -> int | None:
            value = raw.get(name)
            if value is None:
                return None
            return self._as_int(value, 0)

        self._properties = {
            self.PROP_STATE: self._map_state(get("STATE")),
            self.PROP_ERROR: error or faults,
            self.PROP_BATTERY: self._as_int(get("BATTERY_LEVEL"), 0),
            self.PROP_CLEAN_AREA: int(round(area_m2 * 10000)),
            self.PROP_CLEAN_TIME: int(round(cleaning_minutes * 60)),
            self.PROP_TOTAL_AREA: int(round(total_area_m2 * 10000)),
            self.PROP_WIFI_RSSI: optional_int("WIFI_RSSI"),
            self.PROP_WIFI_SSID: "",
            self.PROP_MAIN_BRUSH_LIFE: optional_int("MAIN_BRUSH_LEFT"),
            self.PROP_SIDE_BRUSH_LIFE: optional_int("SIDE_BRUSH_LEFT"),
            self.PROP_FILTER_LIFE: optional_int("FILTER_LEFT"),
            self.PROP_MOP_PAD_LIFE: optional_int("MOP_PAD_LEFT"),
            self.PROP_CLEANING_DAYS: 0,
            self.PROP_CLEANING_TIMES: self._as_int(get("CLEANING_COUNT"), 0),
            self.PROP_CLEANING_TOTAL_AREA: int(round(total_area_m2 * 10000)),
            self.PROP_CLEANING_TOTAL_TIME: int(round(total_minutes * 60)),
            self.PROP_FAN_SPEED: self._as_int(get("SUCTION_LEVEL"), 1),
            self.PROP_WATER_LEVEL: self._as_int(get("WATER_VOLUME"), 2),
            self.PROP_DUSTBIN_PRESENT: True,
            self.PROP_MOP_ATTACHED: water_tank in (1, 10, 99),
            self.PROP_IS_LOCATED: (
                self._as_int(reloc, 0) in (0, 11)
                if reloc is not None
                else False
            ),
            self.PROP_MAP_NUMBER: 1,
        }

    @staticmethod
    def _map_state(value: Any) -> int:
        state = DreameCloudVacuum._as_int(value, 2)
        cls = DreameS50CloudVacuum
        if state == 4:
            return cls.STATE_ERROR
        if state in (3, 21, 36, 99, 102, 106, 108, 115):
            return cls.STATE_PAUSED
        if state in (5, 10, 17, 18, 28, 31):
            return cls.STATE_RETURNING
        if state in (
            1,
            7,
            12,
            25,
            27,
            30,
            32,
            38,
            103,
            104,
            107,
            114,
            120,
        ):
            return cls.STATE_CLEANING
        if state in (
            6,
            8,
            9,
            11,
            13,
            14,
            16,
            19,
            20,
            22,
            24,
            29,
            33,
            35,
            37,
            105,
            116,
            117,
            118,
            121,
            122,
        ):
            return cls.STATE_CHARGING
        return cls.STATE_IDLE

    def get_source(self, source: str, name: str, default: Any = None) -> Any:
        """Return a parsed value from the requested source."""
        if source == "prop":
            return self._raw.get(name, default)
        if source == "auto":
            return self._auto_data.get(name, default)
        if source in ("ai", "strai"):
            return self._ai_data.get(name, default)
        return default

    def get_property(self, name: str, default: Any = None) -> Any:
        """Return a raw property value by name."""
        return self._raw.get(name, default)

    def get_raw_properties(self) -> dict[str, Any]:
        """Return a copy of all parsed raw properties."""
        return dict(self._raw)

    def supports_property(self, name: str) -> bool:
        """Return True if the property was returned by the last poll."""
        return name in self._available_props

    # ------------------------------------------------------------------
    # Derived values
    # ------------------------------------------------------------------
    def _water_tank_installed(self) -> bool:
        raw = self.get_property("WATER_TANK")
        return self._as_int(raw, 0) in (1, 10, 99)

    def get_cleaning_mode(self) -> int | None:
        raw = self.get_property("CLEANING_MODE")
        if raw is None:
            return None
        values = self._split_group_value(self._as_int(raw, 0), True)
        if not values:
            return None
        if values[0] == 3:
            return 3
        if not self._water_tank_installed():
            return 0
        if values[0] == 1:
            return 1
        return 2

    def get_self_clean_value(self) -> int | None:
        raw = self.get_property("CLEANING_MODE")
        if raw is None:
            return None
        values = self._split_group_value(self._as_int(raw, 0), True)
        if len(values) != 3:
            return None
        return values[1]

    def get_mop_pad_humidity(self) -> int | None:
        raw = self.get_property("WETNESS_LEVEL")
        if raw is not None:
            value = self._as_int(raw, 0)
            if value > 26:
                return 3
            if value < 6:
                return 1
            return 2
        raw_volume = self.get_property("WATER_VOLUME")
        if raw_volume is None:
            return None
        return self._as_int(raw_volume, 2)

    def get_washing_mode(self) -> int | None:
        raw = self.get_property("MOP_WASH_LEVEL")
        if raw is None:
            return None
        value = self._as_int(raw, 1)
        if value < 0:
            value = 1
        return value

    def get_charging_status(self) -> int | None:
        raw = self.get_property("CHARGING_STATUS")
        if raw is None:
            return None
        value = self._as_int(raw, 0)
        if value == 1:
            battery = self._as_int(self.get_property("BATTERY_LEVEL"), 0)
            charge_level = self._as_int(
                self.get_property("BATTERY_CHARGE_LEVEL"), 100
            )
            if battery >= charge_level:
                return 3
        return value

    def get_charging_state(self) -> bool:
        return self.get_charging_status() == 1

    def get_dnd(self) -> bool:
        raw = self.get_property("DND")
        if raw is not None:
            return bool(self._as_int(raw, 0))
        if self._dnd_tasks:
            return bool(self._dnd_tasks[0].get("en", False))
        return False

    def get_dnd_time(self, which: str) -> str:
        name = "DND_START" if which == "start" else "DND_END"
        raw = self.get_property(name)
        if isinstance(raw, str) and raw:
            return self._normalize_time(raw)
        if self._dnd_tasks:
            key = "st" if which == "start" else "et"
            value = self._dnd_tasks[0].get(key)
            if value:
                return self._normalize_time(value)
        return "22:00" if which == "start" else "08:00"

    def get_camera_light_brightness_auto(self) -> bool:
        raw = self.get_property("CAMERA_LIGHT_BRIGHTNESS")
        if raw is None:
            return False
        try:
            return int(float(str(raw))) == 101
        except (TypeError, ValueError):
            return False

    def get_camera_light_brightness(self) -> int | None:
        raw = self.get_property("CAMERA_LIGHT_BRIGHTNESS")
        if raw is None:
            return None
        try:
            value = int(float(str(raw)))
        except (TypeError, ValueError):
            return None
        if value == 101:
            return 100
        return max(40, min(100, value))

    def get_problem(self) -> bool:
        error = self._as_int(self.get_property("ERROR"), 0) or 0
        faults_raw = self.get_property("FAULTS")
        faults = 0
        if faults_raw not in (None, ""):
            faults = self._as_int(faults_raw, 0) or 0
            if faults == 0 and isinstance(faults_raw, str) and faults_raw not in ("0", "[]", "{}"):
                faults = 1
        return bool(error or faults)

    def get_maintenance(self) -> bool:
        for name in (
            "MAIN_BRUSH_LEFT",
            "SIDE_BRUSH_LEFT",
            "FILTER_LEFT",
            "SENSOR_DIRTY_LEFT",
            "WHEEL_DIRTY_LEFT",
        ):
            raw = self.get_property(name)
            if raw is not None and self._as_int(raw, 100) <= 5:
                return True
        return False

    def _get_derived(self, key: str, prop: str | None = None) -> Any:
        if key == "relocation_status":
            return self.get_property("RELOCATION_STATUS")
        if key == "mop_pad_state":
            return self.get_property("WATER_TANK")
        if key == "charging_status":
            return self.get_charging_status()
        if key == "firmware_version":
            return self.version or None
        if key == "dnd":
            return self.get_dnd()
        if key == "dnd_start":
            return self.get_dnd_time("start")
        if key == "dnd_end":
            return self.get_dnd_time("end")
        if key == "off_peak_charging":
            return bool(self._off_peak.get("enable", False))
        if key == "off_peak_charging_start":
            return self._off_peak.get("startTime", "22:00")
        if key == "off_peak_charging_end":
            return self._off_peak.get("endTime", "08:00")
        if key == "camera_light_brightness_auto":
            return self.get_camera_light_brightness_auto()
        if key == "cleaning_mode":
            return self.get_cleaning_mode()
        if key == "mop_pad_humidity":
            return self.get_mop_pad_humidity()
        if key == "washing_mode":
            return self.get_washing_mode()
        if key in ("self_clean_area", "self_clean_time"):
            return self.get_self_clean_value()
        if key == "camera_light_brightness":
            return self.get_camera_light_brightness()
        if key == "charging_state":
            return self.get_charging_state()
        if key == "problem":
            return self.get_problem()
        if key == "maintenance":
            return self.get_maintenance()
        if prop:
            return self.get_property(prop)
        return None

    def get_entity_value(self, spec: EntitySpec) -> Any:
        """Return the current value for an entity specification."""
        if spec.source == "derived":
            return self._get_derived(spec.key, spec.prop)
        return self.get_source(spec.source, spec.prop or spec.key)

    # ------------------------------------------------------------------
    # Property writes
    # ------------------------------------------------------------------
    def _write_properties(self, items: list[tuple[str, Any]]) -> bool:
        params: list[tuple[int, int, Any]] = []
        for name, value in items:
            pid = PROPERTY_IDS.get(name)
            if pid is None:
                _LOGGER.error("Unknown property %s", name)
                return False
            if isinstance(value, bool):
                value = int(value)
            params.append((pid[0], pid[1], value))
        try:
            ok = self.client.set_properties(
                self.did, self.bind_domain, params
            )
        except DreameCloudError as ex:
            _LOGGER.error("Cloud set_properties failed: %s", ex)
            return False
        if ok:
            for name, value in items:
                if isinstance(value, bool):
                    value = int(value)
                self._raw[name] = value
        return bool(ok)

    def set_property(self, name: str, value: Any) -> bool:
        """Write a single MIoT property."""
        if value is None:
            return False
        return self._write_properties([(name, value)])

    def set_properties(self, values: dict[str, Any]) -> bool:
        """Write multiple MIoT properties in one request."""
        return self._write_properties(list(values.items()))

    def set_auto_property(self, name: str, value: Any) -> bool:
        """Write an auto-switch setting JSON entry."""
        key = AUTO_SWITCH_KEYS.get(name)
        if key is None:
            _LOGGER.error("Unknown auto switch property %s", name)
            return False
        try:
            numeric = int(value)
        except (TypeError, ValueError):
            return False
        payload = json.dumps(
            {"k": key, "v": numeric}, separators=(",", ":")
        )
        ok = self._write_properties([("AUTO_SWITCH_SETTINGS", payload)])
        if ok:
            self._auto_data[name] = numeric
        return ok

    def set_ai_property(self, name: str, value: bool) -> bool:
        """Write an AI detection flag."""
        raw = self.get_property("AI_OBSTACLE_DETECTION")
        if isinstance(raw, str):
            key = STR_AI_KEYS.get(name)
            if key is None:
                return False
            parsed = self._parse_json(raw, {})
            settings = dict(parsed) if isinstance(parsed, dict) else {}
            settings[key] = bool(value)
            payload = json.dumps(settings, separators=(",", ":"))
            ok = self._write_properties([("AI_OBSTACLE_DETECTION", payload)])
            if ok:
                self._ai_data = self._parse_ai(payload)
            return ok

        bit = AI_BIT_FLAGS.get(name)
        if bit is None:
            return False
        current = self._as_int(raw, 0) if raw is not None else 0
        new_value = (current | bit) if value else (current & ~bit)
        ok = self._write_properties([("AI_OBSTACLE_DETECTION", new_value)])
        if ok:
            self._ai_data = self._parse_ai(new_value)
        return ok

    def set_cleaning_mode_value(self, mode: Any) -> bool:
        """Set the packed cleaning mode field."""
        try:
            mode = int(mode)
        except (TypeError, ValueError):
            return False
        raw = self._as_int(self.get_property("CLEANING_MODE"), 0)
        values = self._split_group_value(raw, True)
        if len(values) != 3:
            return False
        if mode == 2:
            values[0] = 0
        elif mode == 0:
            values[0] = 2
        else:
            values[0] = mode
        return self.set_property(
            "CLEANING_MODE", self._combine_group_value(values)
        )

    def set_self_clean_value(self, value: Any) -> bool:
        """Set the packed self-clean area/time value."""
        try:
            numeric = int(float(value))
        except (TypeError, ValueError):
            return False
        raw = self._as_int(self.get_property("CLEANING_MODE"), 0)
        values = self._split_group_value(raw, True)
        if len(values) != 3:
            return False
        values[1] = numeric
        return self.set_property(
            "CLEANING_MODE", self._combine_group_value(values)
        )

    def set_mop_pad_humidity(self, level: Any) -> bool:
        """Set mop pad humidity through the wetness level property."""
        try:
            numeric = int(level)
        except (TypeError, ValueError):
            return False
        wetness = {1: 5, 2: 16, 3: 27}.get(numeric)
        if wetness is None:
            return False
        return self.set_property("WETNESS_LEVEL", wetness)

    def set_camera_light_brightness(self, value: Any) -> bool:
        try:
            numeric = max(40, min(100, int(float(value))))
        except (TypeError, ValueError):
            return False
        return self.set_property("CAMERA_LIGHT_BRIGHTNESS", str(numeric))

    def set_camera_light_brightness_auto(self, enabled: Any) -> bool:
        return self.set_property(
            "CAMERA_LIGHT_BRIGHTNESS", "101" if bool(enabled) else "40"
        )

    def set_drying_time(self, value: Any) -> bool:
        try:
            numeric = int(value)
        except (TypeError, ValueError):
            return False
        changes: dict[str, Any] = {"DRYING_TIME": numeric}
        raw = self.get_property("SILENT_DRYING")
        if raw is not None and self._as_int(raw, 0):
            changes["SILENT_DRYING"] = 0
        return self.set_properties(changes)

    def set_obstacle_crossing(self, value: Any) -> bool:
        try:
            numeric = int(value)
        except (TypeError, ValueError):
            return False
        clearance = self.get_property("CLEARANCE_LEG_OBSTACLE_CROSSING")
        if clearance is not None and self._as_int(clearance, 1) == 0:
            return self.set_properties(
                {
                    "CLEARANCE_LEG_OBSTACLE_CROSSING": 1,
                    "OBSTACLE_CROSSING": numeric,
                }
            )
        return self.set_property("OBSTACLE_CROSSING", numeric)

    def set_resume_cleaning(self, enabled: Any) -> bool:
        value = 1 if bool(enabled) else 0
        if bool(enabled) and self._auto_data.get("AUTO_CHARGING"):
            value = 2
        return self.set_property("RESUME_CLEANING", value)

    def set_stain_avoidance(self, enabled: Any) -> bool:
        return self.set_auto_property(
            "STAIN_AVOIDANCE", 2 if bool(enabled) else 1
        )

    def set_washing_mode(self, value: Any) -> bool:
        try:
            numeric = int(value)
        except (TypeError, ValueError):
            return False
        if numeric >= 3:
            return False
        return self.set_properties(
            {"MOP_WASH_LEVEL": numeric, "SMART_MOP_WASHING": 0}
        )

    def _update_dnd_task(
        self,
        enabled: bool | None = None,
        start: Any = None,
        end: Any = None,
    ) -> bool:
        tasks = [dict(task) for task in self._dnd_tasks if isinstance(task, dict)]
        current_enabled = self.get_dnd()
        current_start = self.get_dnd_time("start")
        current_end = self.get_dnd_time("end")
        if not tasks:
            tasks = [
                {
                    "id": 1,
                    "en": bool(current_enabled if enabled is None else enabled),
                    "st": self._normalize_time(start) if start is not None else current_start,
                    "et": self._normalize_time(end) if end is not None else current_end,
                    "wk": 127,
                    "ss": 0,
                }
            ]
        else:
            task = tasks[0]
            task["id"] = task.get("id", 1)
            if enabled is not None:
                task["en"] = bool(enabled)
            else:
                task.setdefault("en", bool(current_enabled))
            if start is not None:
                task["st"] = self._normalize_time(start)
            else:
                task.setdefault("st", current_start)
            if end is not None:
                task["et"] = self._normalize_time(end)
            else:
                task.setdefault("et", current_end)
            task.setdefault("wk", 127)
            task.setdefault("ss", 0)
        payload = json.dumps(tasks, separators=(",", ":"))
        ok = self.set_property("DND_TASK", payload)
        if ok:
            self._dnd_tasks = tasks
            first = tasks[0]
            self._raw["DND"] = bool(first.get("en", False))
            self._raw["DND_START"] = str(first.get("st", current_start))
            self._raw["DND_END"] = str(first.get("et", current_end))
        return ok

    def set_dnd(self, enabled: Any) -> bool:
        return self._update_dnd_task(enabled=bool(enabled))

    def set_dnd_start(self, value: Any) -> bool:
        return self._update_dnd_task(start=value)

    def set_dnd_end(self, value: Any) -> bool:
        return self._update_dnd_task(end=value)

    def _update_off_peak(
        self,
        enable: bool | None = None,
        start: Any = None,
        end: Any = None,
    ) -> bool:
        config = dict(self._off_peak)
        if enable is not None:
            config["enable"] = bool(enable)
        if start is not None:
            config["startTime"] = self._normalize_time(start)
        if end is not None:
            config["endTime"] = self._normalize_time(end)
        payload = json.dumps(
            {
                "enable": bool(config.get("enable", False)),
                "startTime": str(config.get("startTime") or "22:00"),
                "endTime": str(config.get("endTime") or "08:00"),
            },
            separators=(",", ":"),
        )
        ok = self.set_property("OFF_PEAK_CHARGING", payload)
        if ok:
            self._off_peak = self._parse_off_peak(payload)
        return ok

    def set_off_peak_charging(self, enabled: Any) -> bool:
        return self._update_off_peak(enable=bool(enabled))

    def set_off_peak_start(self, value: Any) -> bool:
        return self._update_off_peak(start=value)

    def set_off_peak_end(self, value: Any) -> bool:
        return self._update_off_peak(end=value)

    def set_entity_value(self, spec: EntitySpec, value: Any) -> bool:
        """Write a value for an entity specification."""
        if spec.setter:
            method = getattr(self, spec.setter, None)
            if method is None:
                return False
            return bool(method(value))
        if spec.source == "auto":
            return self.set_auto_property(spec.prop or spec.key, int(value))
        if spec.source in ("ai", "strai"):
            return self.set_ai_property(spec.prop or spec.key, bool(value))
        if spec.source == "prop":
            if spec.prop == "VOICE_ASSISTANT_LANGUAGE":
                return self.set_property(spec.prop, str(value))
            return self.set_property(spec.prop or spec.key, value)
        return False

    # ------------------------------------------------------------------
    # Actions / buttons
    # ------------------------------------------------------------------
    def _call_action(
        self, name: str, in_params: list[dict[str, Any]] | None = None
    ) -> bool:
        ids = ACTION_IDS.get(name)
        if ids is None:
            _LOGGER.error("Unknown action %s", name)
            return False
        return self._action(ids[0], ids[1], in_params)

    def _start_self_wash_base(self, parameters: str) -> bool:
        return self._action(
            4, 4, [{"piid": 10, "value": parameters}]
        )

    def reset_main_brush(self) -> bool:
        return self._call_action("RESET_MAIN_BRUSH")

    def reset_side_brush(self) -> bool:
        return self._call_action("RESET_SIDE_BRUSH")

    def reset_filter(self) -> bool:
        return self._call_action("RESET_FILTER")

    def reset_sensor(self) -> bool:
        return self._call_action("RESET_SENSOR")

    def reset_wheel(self) -> bool:
        return self._call_action("RESET_WHEEL")

    def start_auto_empty(self) -> bool:
        return self._call_action("START_AUTO_EMPTY")

    def clear_warning(self) -> bool:
        return self._call_action("CLEAR_WARNING")

    def start_fast_mapping(self) -> bool:
        return self._action(4, 1, [{"piid": 1, "value": 21}])

    def start_mapping(self) -> bool:
        return self._action(
            4,
            1,
            [
                {"piid": 1, "value": 2},
                {"piid": 10, "value": "3"},
            ],
        )

    def toggle_self_clean(self) -> bool:
        self_wash = self._as_int(
            self.get_property("SELF_WASH_BASE_STATUS"), 0
        )
        state = self._as_int(self.get_property("STATE"), 0)
        if self_wash == 1 or state == 9:
            return self._start_self_wash_base("1,0")
        return self._start_self_wash_base("1,1")

    def toggle_drying(self) -> bool:
        self_wash = self._as_int(
            self.get_property("SELF_WASH_BASE_STATUS"), 0
        )
        if self_wash == 2:
            return self._start_self_wash_base("3,0")
        return self._start_self_wash_base("3,1")

    def start_water_tank_draining(self) -> bool:
        return self._start_self_wash_base("7,1")

    def empty_water_tank(self) -> bool:
        return self._start_self_wash_base("9,1")

    def start_base_station_self_repair(self) -> bool:
        return self.set_property(
            "SELF_TEST_STATUS", '{"bittest":[17,0]}'
        )

    def start_base_station_cleaning(self) -> bool:
        return self._start_self_wash_base("5,1")

    def reload_shortcuts(self) -> bool:
        # Shortcuts are refreshed by the coordinator update triggered after
        # the button press, so there is no device command to send here.
        return True
