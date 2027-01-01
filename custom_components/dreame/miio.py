"""Dreame Vacuum MiIO communication module."""
import logging
import time
from typing import Any

import requests

_LOGGER = logging.getLogger(__name__)


class DreameVacuumError(Exception):
    """Error raised when communication with the vacuum fails."""


class DreameVacuum:
    """Dreame Vacuum communication via MiIO protocol."""

    # Dreame specific property IDs
    PROP_BATTERY = 4
    PROP_STATE = 3
    PROP_ERROR = 5
    PROP_CLEAN_AREA = 16
    PROP_CLEAN_TIME = 17
    PROP_TOTAL_AREA = 18
    PROP_WIFI_RSSI = 6
    PROP_WIFI_SSID = 7
    PROP_FW_VERSION = 8
    PROP_MODEL = 9
    PROP_MAIN_BRUSH_LIFE = 10
    PROP_SIDE_BRUSH_LIFE = 11
    PROP_FILTER_LIFE = 12
    PROP_MOP_PAD_LIFE = 13
    PROP_CLEANING_DAYS = 14
    PROP_CLEANING_TIMES = 15
    PROP_CLEANING_TOTAL_AREA = 19
    PROP_CLEANING_TOTAL_TIME = 20
    PROP_FAN_SPEED = 21
    PROP_WATER_LEVEL = 22
    PROP_DUSTBIN_PRESENT = 23
    PROP_MOP_ATTACHED = 24
    PROP_IS_LOCATED = 25
    PROP_MAP_NUMBER = 26

    UPDATE_PROPERTIES = (
        PROP_BATTERY,
        PROP_STATE,
        PROP_ERROR,
        PROP_CLEAN_AREA,
        PROP_CLEAN_TIME,
        PROP_TOTAL_AREA,
        PROP_WIFI_RSSI,
        PROP_WIFI_SSID,
        PROP_MAIN_BRUSH_LIFE,
        PROP_SIDE_BRUSH_LIFE,
        PROP_FILTER_LIFE,
        PROP_MOP_PAD_LIFE,
        PROP_CLEANING_DAYS,
        PROP_CLEANING_TIMES,
        PROP_CLEANING_TOTAL_AREA,
        PROP_CLEANING_TOTAL_TIME,
        PROP_FAN_SPEED,
        PROP_WATER_LEVEL,
        PROP_DUSTBIN_PRESENT,
        PROP_MOP_ATTACHED,
        PROP_IS_LOCATED,
        PROP_MAP_NUMBER,
    )

    # States
    STATE_IDLE = 3
    STATE_CLEANING = 5
    STATE_PAUSED = 7
    STATE_SLEEPING = 6
    STATE_RETURNING = 8
    STATE_CHARGING = 9
    STATE_ERROR = 10
    STATE_MOPPING = 12
    STATE_DOCKED = 18

    # Fan speeds mapping
    FAN_SPEEDS = {
        "Quiet": 101,
        "Standard": 102,
        "Strong": 103,
        "Turbo": 104,
    }

    # Water levels mapping
    WATER_LEVELS = {
        "Low": 201,
        "Medium": 202,
        "High": 203,
    }

    def __init__(self, host: str, token: str) -> None:
        """Initialize the vacuum."""
        self.host = host
        self.token = token
        self.port = 54321
        self._device_id = None
        self._info: dict[str, Any] = {}
        self._properties: dict[int, Any] = {}

    def info(self) -> dict:
        """Get device info."""
        try:
            response = self._send_command("miIO.info", [])
        except DreameVacuumError as ex:
            _LOGGER.error("Error getting device info: %s", ex)
            raise
        if not isinstance(response, dict):
            raise DreameVacuumError("Invalid device info response")
        self._info = response
        self._device_id = response.get("did")
        return response

    def get_device_info(self) -> dict:
        """Return cached device info."""
        return self._info

    def update(self) -> None:
        """Update device properties."""
        try:
            properties = self._get_properties(list(self.UPDATE_PROPERTIES))
        except DreameVacuumError as ex:
            _LOGGER.error("Error updating properties: %s", ex)
            raise

        self._properties = {
            prop_id: value
            for prop_id, value in zip(self.UPDATE_PROPERTIES, properties)
        }

    def get_properties(self) -> dict[int, Any]:
        """Get all cached properties."""
        return self._properties

    def _command(
        self, command: str, params: list[Any] | dict[str, Any] | None = None
    ) -> bool:
        """Send a command and return whether it succeeded."""
        try:
            result = self._send_command(command, params or [])
        except DreameVacuumError as ex:
            _LOGGER.error("Error sending command %s: %s", command, ex)
            return False
        if isinstance(result, dict) and result.get("ok") is False:
            _LOGGER.error("Command %s failed: %s", command, result.get("error"))
            return False
        return True

    def start(self) -> bool:
        """Start cleaning."""
        return self._command("app_start")

    def stop(self) -> bool:
        """Stop cleaning."""
        return self._command("app_stop")

    def pause(self) -> bool:
        """Pause cleaning."""
        return self._command("app_pause")

    def home(self) -> bool:
        """Return to dock."""
        return self._command("app_charge")

    def set_fan_speed(self, speed: str) -> bool:
        """Set fan speed."""
        speed_value = self.FAN_SPEEDS.get(speed)
        if speed_value is None:
            _LOGGER.error("Invalid fan speed: %s", speed)
            return False
        return self._command("set_custom_mode", [speed_value])

    def set_water_level(self, level: str) -> bool:
        """Set water level."""
        level_value = self.WATER_LEVELS.get(level)
        if level_value is None:
            _LOGGER.error("Invalid water level: %s", level)
            return False
        return self._command("set_water_level", [level_value])

    def locate(self) -> bool:
        """Locate the vacuum."""
        return self._command("find_me")

    def send_command(
        self, command: str, params: dict | list[Any] | None = None
    ) -> bool:
        """Send a raw command to the vacuum."""
        return self._command(command, params)

    def get_consumable(self) -> dict:
        """Get consumable info."""
        try:
            result = self._send_command("get_consumable", [])
        except DreameVacuumError as ex:
            _LOGGER.error("Error getting consumable info: %s", ex)
            return {}
        return result if isinstance(result, dict) else {}

    def get_current_map(self) -> dict:
        """Get current map info."""
        try:
            result = self._send_command("get_current_map", [])
        except DreameVacuumError as ex:
            _LOGGER.error("Error getting current map: %s", ex)
            return {}
        return result if isinstance(result, dict) else {}

    def _get_properties(self, properties: list[int]) -> list:
        """Get multiple properties."""
        result = self._send_command("get_prop", properties)
        if not isinstance(result, list):
            raise DreameVacuumError("Invalid get_prop response")
        return result

    def _send_command(self, command: str, params: list[Any]) -> Any:
        """Send a command to the device."""
        url = f"http://{self.host}:{self.port}/miio/command"
        payload = {
            "id": int(time.time() * 1000),
            "method": command,
            "params": params,
        }
        headers = {"Content-Type": "application/json"}

        try:
            response = requests.post(
                url, json=payload, headers=headers, timeout=10
            )
            response.raise_for_status()
            data = response.json()
        except (requests.exceptions.RequestException, ValueError) as ex:
            raise DreameVacuumError(str(ex)) from ex

        if not isinstance(data, dict):
            raise DreameVacuumError("Invalid response from device")

        if error := data.get("error"):
            raise DreameVacuumError(f"Device returned error: {error}")

        if "result" in data:
            return data["result"]

        if data.get("ok") is True:
            return True

        raise DreameVacuumError("Device response did not contain a result")


def token_generator(mac: str, country: str = "cn") -> str:
    """Generate token from MAC address (deprecated)."""
    # This is a placeholder for legacy token generation
    # Modern Dreame robots use the MiIO token from the app
    _LOGGER.warning(
        "Token generation from MAC is not supported. "
        "Use token from Dreame Home app."
    )
    return ""
