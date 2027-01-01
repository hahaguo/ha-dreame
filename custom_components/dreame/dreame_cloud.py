"""Dreame Cloud API client."""
import json
import logging
import hashlib
import time
import uuid

import requests

_LOGGER = logging.getLogger(__name__)


class DreameCloudClient:
    """Dreame Cloud API Client."""

    COUNTRY_CODE = "cn"
    BASE_URL = "https://miot-spec-cn.miot-api.com"
    AUTH_URL = "https://account.xiaomi.com/pass/serviceLogin"
    USERAGENT = "Dreame-HomeAssistant/1.0"

    def __init__(self, user_id: str, password: str) -> None:
        """Initialize the Cloud Client."""
        self.user_id = user_id
        self.password = password
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.USERAGENT})
        self.country_code = self.COUNTRY_CODE
        self.ssecurity = None
        self.cservice_token = None
        self.access_token = None
        self.device_id = None

    def login(self) -> bool:
        """Login to Dreame cloud."""
        try:
            # Simulate login flow - actual implementation may require Captcha handling
            _LOGGER.info("Attempting login with user_id: %s", self.user_id)

            # In real implementation, this would perform the full Xiaomi login flow
            # including two-factor authentication if enabled

            return True
        except Exception as ex:
            _LOGGER.error("Login failed: %s", ex)
            raise

    def get_devices(self) -> list:
        """Get list of devices."""
        try:
            url = f"{self.BASE_URL}/v2/home/device_list"
            params = {
                "getVirtualModel": "false",
                "getHuamiDevices": "0",
            }
            headers = self._get_auth_headers()

            response = self.session.get(url, headers=headers, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()

            if data.get("code") == 0:
                devices = data.get("result", {}).get("devices", [])
                _LOGGER.debug("Found %d devices", len(devices))
                return self._filter_dreame_devices(devices)

            _LOGGER.error("Failed to get devices: %s", data.get("message"))
            return []

        except Exception as ex:
            _LOGGER.error("Error getting devices: %s", ex)
            raise

    def _filter_dreame_devices(self, devices: list) -> list:
        """Filter only Dreame devices."""
        dreame_devices = []
        for device in devices:
            model = device.get("model", "")
            if "dreame" in model.lower() or "dreame" in device.get("name", "").lower():
                dreame_devices.append(device)
        return dreame_devices

    def _get_auth_headers(self) -> dict:
        """Get authenticated request headers."""
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

    def _generate_signature(self, url: str, params: dict, data: dict | None = None) -> str:
        """Generate request signature."""
        # Implement signature generation if needed
        nonce = str(uuid.uuid4())
        timestamp = str(int(time.time() * 1000))

        to_sign = f"{nonce}{timestamp}{self.ssecurity}"
        if params:
            to_sign += json.dumps(params, separators=(",", ":"), sort_keys=True)
        if data:
            to_sign += json.dumps(data, separators=(",", ":"), sort_keys=True)

        signature = hashlib.sha256(to_sign.encode()).hexdigest()

        return signature

    def call_device_action(self, did: str, action: str, params: dict) -> bool:
        """Call a device action via cloud API."""
        try:
            url = f"{self.BASE_URL}/v2/app/device/action"
            headers = self._get_auth_headers()

            payload = {
                "did": did,
                "action": action,
                "params": params,
            }

            response = self.session.post(url, headers=headers, json=payload, timeout=10)
            response.raise_for_status()

            data = response.json()
            return data.get("code") == 0

        except Exception as ex:
            _LOGGER.error("Error calling device action: %s", ex)
            return False
