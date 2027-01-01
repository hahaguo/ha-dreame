"""Dreame cloud API client and cloud-backed vacuum adapter.

The DreameHome account API details are based on the MIT-licensed
Tasshack/dreame-vacuum protocol implementation.
"""
import base64
import hashlib
import json
import logging
import os
import time
from typing import Any
from urllib.parse import quote

import requests
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

_LOGGER = logging.getLogger(__name__)

_CLIENT_ID = "EETjszu*XI5znHsI"
_CLIENT_ID_BYTES = _CLIENT_ID.encode("utf-8")
_PASSWORD_SALT = "RAylYC%fmSKp7%Tq"
_API_SUFFIX = ".iot.dreame.tech:13267"
_AUTH_BASIC = "ZHJlYW1lX2FwcHYxOkFQXmR2QHpAU1FZVnhOODg="
_API_UA = "Dart/3.9 (dart:io)"
_VID = "102060300"
_TENANT_ID = "000000"


class DreameCloudError(Exception):
    """Error communicating with the Dreame cloud."""


class DreameCloudAuthError(DreameCloudError):
    """Invalid Dreame cloud credentials."""


class DreameCloudClient:
    """Minimal DreameHome cloud client."""

    def __init__(self, username: str, password: str, country: str = "cn") -> None:
        """Initialize the cloud client."""
        self.username = username
        self.password = password
        self.country = country or "cn"
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._expires_at: float = 0
        self._uid: str | None = None
        self._region: str | None = None
        self._lang: str | None = None
        self._ccode: str | None = None
        self._tenant_id = _TENANT_ID
        self._visitor = hashlib.md5(os.urandom(16)).hexdigest()
        self._id = 100

    @property
    def api_url(self) -> str:
        """Return the cloud API base URL."""
        return f"https://{self.country}{_API_SUFFIX}"

    def _s(self, tag: str) -> str:
        return hashlib.md5(f"{self.username}{tag}".encode("utf-8")).hexdigest()

    def _base_headers(self, content_type: str) -> dict[str, str]:
        meta = (
            f"cv=a_{_VID}"
            f";canvasHash={self._s('c')[:8]}"
            f";webglHash={self._s('w')[:8]}"
            f";visitorIdHash={self._visitor}"
        )
        headers = {
            "user-agent": _API_UA,
            "dreame-meta": meta,
            "accept-encoding": "gzip",
            "tenant-id": self._tenant_id,
            "authorization": f"Basic {_AUTH_BASIC}",
            "content-type": content_type,
        }
        if self._region and self._lang and self._ccode:
            headers["dreame-rlc"] = self._encrypt_rlc(
                f"{self._region}|{self._lang}|{self._ccode}"
            )
        return headers

    @staticmethod
    def _encrypt_rlc(value: str) -> str:
        raw = value.encode("utf-8")
        pad_len = 16 - (len(raw) % 16)
        padded = raw + bytes([pad_len]) * pad_len
        cipher = Cipher(algorithms.AES(_CLIENT_ID_BYTES), modes.ECB())
        encryptor = cipher.encryptor()
        return base64.b64encode(
            encryptor.update(padded) + encryptor.finalize()
        ).decode("ascii")

    def _set_login_data(self, data: dict[str, Any]) -> None:
        self._access_token = data.get("access_token")
        self._refresh_token = data.get("refresh_token") or self._refresh_token
        expires_in = int(data.get("expires_in") or 3600)
        self._expires_at = time.time() + expires_in
        self._uid = data.get("uid") or self._uid
        self._region = data.get("region") or self._region
        self._lang = data.get("lang") or self._lang
        self._ccode = data.get("country") or self._ccode
        self._tenant_id = data.get("tenant_id") or self._tenant_id

    def login(self) -> bool:
        """Login with the DreameHome account."""
        if self._refresh_token:
            try:
                if self._refresh_login():
                    return True
            except DreameCloudAuthError:
                self._refresh_token = None
            except DreameCloudError:
                pass

        password = hashlib.md5(
            f"{self.password}{_PASSWORD_SALT}".encode("utf-8")
        ).hexdigest()
        body = (
            "grant_type=password&scope=all&platform=ANDROID&type=account"
            f"&username={quote(self.username, safe='')}&password={password}"
        )
        if self._ccode and self._lang:
            body += f"&country={self._ccode}&lang={self._lang}"
        return self._login_request(body)

    def _refresh_login(self) -> bool:
        body = (
            "grant_type=refresh_token&scope=all&platform=ANDROID"
            f"&type=account&refresh_token={quote(self._refresh_token or '', safe='')}"
        )
        return self._login_request(body)

    def _login_request(self, body: str) -> bool:
        url = f"{self.api_url}/dreame-auth/oauth/token"
        headers = self._base_headers("application/x-www-form-urlencoded")
        try:
            response = requests.post(
                url, headers=headers, data=body, timeout=15
            )
        except requests.RequestException as ex:
            raise DreameCloudError(f"Cloud request failed: {ex}") from ex

        if response.status_code == 200:
            try:
                data = response.json()
            except ValueError as ex:
                raise DreameCloudError("Invalid login response") from ex
            if "access_token" in data and data.get("access_token"):
                self._set_login_data(data)
                return True
            raise DreameCloudAuthError(
                data.get("error_description")
                or data.get("error")
                or "Login failed"
            )
        if response.status_code in (400, 401, 403):
            raise DreameCloudAuthError(
                f"Dreame account login failed ({response.status_code})"
            )
        raise DreameCloudError(
            f"Dreame cloud error ({response.status_code}): "
            f"{response.text[:200]}"
        )

    def _ensure_login(self) -> None:
        if not self._access_token or (
            self._expires_at and time.time() > self._expires_at - 60
        ):
            self.login()

    def _spliced(self, obj: dict[str, Any], top: bool) -> str:
        parts = []
        for key in sorted(obj.keys()):
            value = obj[key]
            if isinstance(value, dict):
                inner = self._spliced(value, False)
                parts.append(f"{key}=[{inner}]" if inner else f"{key}=]")
            elif isinstance(value, list):
                if top:
                    parts.append(
                        f"{key}="
                        f"{json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)}"
                    )
            elif isinstance(value, bool):
                parts.append(f"{key}={'true' if value else 'false'}")
            elif value is None:
                parts.append(f"{key}=null")
            elif top:
                parts.append(f"{key}={value}")
            else:
                parts.append(
                    f"{key}={json.dumps(value, ensure_ascii=False)}"
                )
        return "&".join(parts)

    def _signed(self, params: dict[str, Any]) -> dict[str, Any]:
        timestamp = int(time.time() * 1000)
        base = f"{self._spliced(params, True)}{timestamp}{_CLIENT_ID}"
        result = dict(params)
        result["sign"] = hashlib.md5(base.encode("utf-8")).hexdigest()
        result["timestamp"] = timestamp
        return result

    def _api_call(
        self, path: str, params: dict[str, Any] | None = None, timeout: int = 15
    ) -> Any:
        self._ensure_login()
        body = None
        if isinstance(params, dict):
            body = json.dumps(
                self._signed(params), separators=(",", ":")
            )
        url = f"{self.api_url}/{path}"
        headers = self._base_headers("application/json")
        headers["dreame-auth"] = self._access_token or ""

        for attempt in range(2):
            try:
                response = requests.post(
                    url, headers=headers, data=body, timeout=timeout
                )
            except requests.RequestException as ex:
                raise DreameCloudError(f"Cloud request failed: {ex}") from ex

            if response.status_code == 200:
                try:
                    data = response.json()
                except ValueError as ex:
                    raise DreameCloudError("Invalid cloud response") from ex
                if isinstance(data, dict) and data.get("success") is False:
                    code = data.get("code")
                    if code in (401, "401"):
                        if attempt == 0:
                            self._access_token = None
                            self.login()
                            headers = self._base_headers("application/json")
                            headers["dreame-auth"] = self._access_token or ""
                            continue
                        raise DreameCloudAuthError("Cloud session invalid")
                return data

            if response.status_code == 401 and attempt == 0:
                self._access_token = None
                self.login()
                headers = self._base_headers("application/json")
                headers["dreame-auth"] = self._access_token or ""
                continue
            if response.status_code in (400, 401, 403):
                raise DreameCloudAuthError(
                    f"Cloud authentication failed ({response.status_code})"
                )
            raise DreameCloudError(
                f"Cloud API error ({response.status_code}): "
                f"{response.text[:200]}"
            )
        raise DreameCloudAuthError("Cloud authentication failed")

    def get_devices(self) -> list[dict[str, Any]]:
        """Return all Dreame vacuum devices bound to the account."""
        response = self._api_call("dreame-user-iot/iotuserbind/device/listV2")
        if not isinstance(response, dict) or response.get("code") != 0:
            return []
        data = response.get("data")
        if isinstance(data, dict):
            page = data.get("page")
            records = page.get("records") if isinstance(page, dict) else None
            if records is None:
                records = data.get("records")
        elif isinstance(data, list):
            records = data
        else:
            records = None
        if not isinstance(records, list):
            return []

        devices = []
        for record in records:
            if not isinstance(record, dict):
                continue
            info = record.get("deviceInfo")
            info = info if isinstance(info, dict) else {}
            model = str(record.get("model") or info.get("model") or "")
            category = str(info.get("categoryPath") or "")
            if "vacuum" not in model.lower() and "vacuum" not in category.lower():
                continue
            name = (
                record.get("customName")
                or info.get("displayName")
                or record.get("name")
                or model
            )
            devices.append(
                {
                    "did": str(record.get("did") or ""),
                    "mac": str(record.get("mac") or ""),
                    "model": model,
                    "name": str(name),
                    "bind_domain": str(record.get("bindDomain") or ""),
                    "version": str(record.get("ver") or ""),
                    "raw": record,
                }
            )
        return devices

    def send_command(
        self,
        did: str,
        bind_domain: str,
        method: str,
        params: Any = None,
        timeout: int = 15,
    ) -> Any:
        """Send a MIoT command to the device through the cloud."""
        host = ""
        if bind_domain:
            host = bind_domain.split(":")[0].split(".")[0]
        suffix = f"-{host}" if host else ""
        self._id += 1
        call_id = self._id
        outer = {
            "did": str(did),
            "id": call_id,
            "data": {
                "did": str(did),
                "id": call_id,
                "method": method,
                "params": params,
            },
        }
        response = self._api_call(
            f"dreame-iot-com{suffix}/device/sendCommand", outer, timeout
        )
        if not isinstance(response, dict):
            return None
        if response.get("code") not in (0, None):
            return None
        data = response.get("data")
        if isinstance(data, dict):
            return data.get("result")
        return None

    def get_properties(
        self, did: str, bind_domain: str, properties: list[tuple[int, int]]
    ) -> dict[tuple[int, int], Any]:
        """Fetch MIoT properties in one batch."""
        params = [
            {"did": str(did), "siid": siid, "piid": piid}
            for siid, piid in properties
        ]
        result = self.send_command(did, bind_domain, "get_properties", params)
        values: dict[tuple[int, int], Any] = {}
        if isinstance(result, list):
            for item in result:
                if not isinstance(item, dict):
                    continue
                if item.get("code", 0) not in (0, None):
                    continue
                try:
                    key = (int(item["siid"]), int(item["piid"]))
                except (KeyError, TypeError, ValueError):
                    continue
                values[key] = item.get("value")
        return values

    def set_properties(
        self,
        did: str,
        bind_domain: str,
        properties: list[tuple[int, int, Any]],
    ) -> bool:
        """Set MIoT properties in one batch."""
        params = [
            {
                "did": str(did),
                "siid": siid,
                "piid": piid,
                "value": value,
            }
            for siid, piid, value in properties
        ]
        result = self.send_command(did, bind_domain, "set_properties", params)
        return self._result_ok(result)

    def action(
        self,
        did: str,
        bind_domain: str,
        siid: int,
        aiid: int,
        in_params: list[Any] | None = None,
    ) -> bool:
        """Call a MIoT action."""
        result = self.send_command(
            did,
            bind_domain,
            "action",
            {
                "did": str(did),
                "siid": siid,
                "aiid": aiid,
                "in": in_params or [],
            },
        )
        return self._result_ok(result)

    @staticmethod
    def _result_ok(result: Any) -> bool:
        """Return True when a cloud command result contains no errors."""
        if result is None:
            return False
        if isinstance(result, bool):
            return result
        if isinstance(result, list):
            if not result:
                return True
            return all(
                not isinstance(item, dict)
                or item.get("code", 0) in (0, None)
                for item in result
            )
        if isinstance(result, dict):
            if result.get("code") not in (0, None):
                return False
            nested = result.get("result")
            if nested is not None and nested is not result:
                return DreameCloudClient._result_ok(nested)
            return True
        return True


class DreameCloudVacuum:
    """Cloud-backed vacuum adapter with the same interface as the local client."""

    # Same property ids as the local adapter so entities stay unchanged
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

    # Canonical states shared with the entity layer
    STATE_IDLE = 3
    STATE_CLEANING = 5
    STATE_SLEEPING = 6
    STATE_PAUSED = 7
    STATE_RETURNING = 8
    STATE_CHARGING = 9
    STATE_ERROR = 10
    STATE_MOPPING = 12
    STATE_DOCKED = 18

    FAN_SPEEDS = {
        "Quiet": 0,
        "Standard": 1,
        "Strong": 2,
        "Turbo": 3,
    }

    WATER_LEVELS = {
        "Low": 1,
        "Medium": 2,
        "High": 3,
    }

    _PROPERTY_IDS = [
        (2, 1),    # STATE
        (2, 2),    # ERROR
        (3, 1),    # BATTERY_LEVEL
        (4, 2),    # CLEANING_TIME (minutes)
        (4, 3),    # CLEANED_AREA (m2)
        (4, 4),    # SUCTION_LEVEL
        (4, 5),    # WATER_VOLUME
        (4, 6),    # WATER_TANK
        (4, 18),   # FAULTS
        (4, 27),   # CHILD_LOCK
        (4, 53),   # MOP_PAD_INSTALLED
        (5, 1),    # DND
        (9, 2),    # MAIN_BRUSH_LEFT
        (10, 2),   # SIDE_BRUSH_LEFT
        (11, 1),   # FILTER_LEFT
        (12, 2),   # TOTAL_CLEANING_TIME (minutes)
        (12, 3),   # CLEANING_COUNT
        (12, 4),   # TOTAL_CLEANED_AREA (m2)
        (18, 1),   # MOP_PAD_LEFT
    ]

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
        """Initialize the cloud vacuum adapter."""
        self.client = DreameCloudClient(username, password, country)
        self.did = str(did)
        self.mac = mac
        self.model = model
        self.name = name
        self.bind_domain = bind_domain
        self.version = version
        self._properties: dict[int, Any] = {}
        self._info = {
            "did": self.did,
            "mac": self.mac,
            "model": self.model,
            "fw_ver": self.version,
            "name": self.name,
        }

    def info(self) -> dict:
        """Return cached device info."""
        return self._info

    def get_device_info(self) -> dict:
        """Return cached device info."""
        return self._info

    def get_properties(self) -> dict[int, Any]:
        """Return cached properties in the local adapter format."""
        return self._properties

    @staticmethod
    def _as_float(value: Any, default: float = 0.0) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _as_int(value: Any, default: int = 0) -> int:
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _map_state(value: Any) -> int:
        state = DreameCloudVacuum._as_int(value, 2)
        if state in (1, 7, 9, 12, 15, 20, 23, 25, 26, 27, 28, 29, 30, 31, 32):
            return DreameCloudVacuum.STATE_CLEANING
        if state in (3, 21, 34, 39):
            return DreameCloudVacuum.STATE_PAUSED
        if state == 4:
            return DreameCloudVacuum.STATE_ERROR
        if state in (5, 10, 17, 18, 33, 35, 40, 41):
            return DreameCloudVacuum.STATE_RETURNING
        if state in (6, 8, 11, 13, 16, 19, 22, 24, 36, 37, 38, 42, 43, 44, 45):
            return DreameCloudVacuum.STATE_CHARGING
        return DreameCloudVacuum.STATE_IDLE

    def update(self) -> None:
        """Fetch current properties from the Dreame cloud."""
        values = self.client.get_properties(
            self.did, self.bind_domain, self._PROPERTY_IDS
        )
        if not values:
            raise DreameCloudError("No properties returned by the device")

        error = self._as_int(values.get((2, 2)), 0)
        if not error:
            error = self._as_int(values.get((4, 18)), 0)
        faults = self._as_int(values.get((4, 18)), 0)
        state = self._map_state(values.get((2, 1)))

        area_m2 = self._as_float(values.get((4, 3)), 0.0)
        cleaning_minutes = self._as_float(values.get((4, 2)), 0.0)
        total_area_m2 = self._as_float(values.get((12, 4)), 0.0)
        total_minutes = self._as_float(values.get((12, 2)), 0.0)
        water_tank = self._as_int(values.get((4, 6)), 0)
        mop_installed = values.get((4, 53))
        if mop_installed is None:
            mop_installed = water_tank in (1, 10, 99)

        self._properties = {
            self.PROP_STATE: state,
            self.PROP_ERROR: error or faults,
            self.PROP_BATTERY: self._as_int(values.get((3, 1)), 0),
            self.PROP_CLEAN_AREA: int(round(area_m2 * 10000)),
            self.PROP_CLEAN_TIME: int(round(cleaning_minutes * 60)),
            self.PROP_TOTAL_AREA: int(round(total_area_m2 * 10000)),
            self.PROP_WIFI_RSSI: 0,
            self.PROP_WIFI_SSID: "",
            self.PROP_MAIN_BRUSH_LIFE: self._as_int(values.get((9, 2)), 100),
            self.PROP_SIDE_BRUSH_LIFE: self._as_int(values.get((10, 2)), 100),
            self.PROP_FILTER_LIFE: self._as_int(values.get((11, 1)), 100),
            self.PROP_MOP_PAD_LIFE: self._as_int(values.get((18, 1)), 100),
            self.PROP_CLEANING_DAYS: 0,
            self.PROP_CLEANING_TIMES: self._as_int(values.get((12, 3)), 0),
            self.PROP_CLEANING_TOTAL_AREA: int(round(total_area_m2 * 10000)),
            self.PROP_CLEANING_TOTAL_TIME: int(round(total_minutes * 60)),
            self.PROP_FAN_SPEED: self._as_int(values.get((4, 4)), 1),
            self.PROP_WATER_LEVEL: self._as_int(values.get((4, 5)), 2),
            self.PROP_DUSTBIN_PRESENT: True,
            self.PROP_MOP_ATTACHED: bool(mop_installed),
            self.PROP_IS_LOCATED: True,
            self.PROP_MAP_NUMBER: 1,
        }

    def _action(self, siid: int, aiid: int, in_params: list[Any] | None = None) -> bool:
        try:
            return self.client.action(
                self.did, self.bind_domain, siid, aiid, in_params
            )
        except DreameCloudError as ex:
            _LOGGER.error("Cloud action %s.%s failed: %s", siid, aiid, ex)
            return False

    def _set(self, siid: int, piid: int, value: Any) -> bool:
        try:
            return self.client.set_properties(
                self.did, self.bind_domain, [(siid, piid, value)]
            )
        except DreameCloudError as ex:
            _LOGGER.error("Cloud set_property %s.%s failed: %s", siid, piid, ex)
            return False

    def start(self) -> bool:
        """Start cleaning."""
        return self._action(2, 1)

    def stop(self) -> bool:
        """Stop cleaning."""
        return self._action(4, 2)

    def pause(self) -> bool:
        """Pause cleaning."""
        return self._action(2, 2)

    def home(self) -> bool:
        """Return to dock."""
        return self._action(3, 1)

    def set_fan_speed(self, speed: str) -> bool:
        """Set suction level."""
        value = self.FAN_SPEEDS.get(speed)
        if value is None:
            _LOGGER.error("Invalid fan speed: %s", speed)
            return False
        return self._set(4, 4, value)

    def set_water_level(self, level: str) -> bool:
        """Set water volume."""
        value = self.WATER_LEVELS.get(level)
        if value is None:
            _LOGGER.error("Invalid water level: %s", level)
            return False
        return self._set(4, 5, value)

    def locate(self) -> bool:
        """Locate the vacuum."""
        return self._action(7, 1)

    def send_command(
        self, command: str, params: dict | list[Any] | None = None
    ) -> bool:
        """Send a raw command using the local command names."""
        if command in ("app_start", "start"):
            return self.start()
        if command in ("app_stop", "stop"):
            return self.stop()
        if command in ("app_pause", "pause"):
            return self.pause()
        if command in ("app_charge", "home", "return_to_base"):
            return self.home()
        if command in ("find_me", "locate"):
            return self.locate()
        if command == "set_custom_mode" and isinstance(params, list) and params:
            value = self._as_int(params[0], -1)
            for label, speed_value in self.FAN_SPEEDS.items():
                if speed_value == value:
                    return self.set_fan_speed(label)
            return False
        if command == "set_water_level" and isinstance(params, list) and params:
            value = self._as_int(params[0], -1)
            for label, level_value in self.WATER_LEVELS.items():
                if level_value == value:
                    return self.set_water_level(label)
            return False
        _LOGGER.error("Unsupported cloud command: %s", command)
        return False
