"""Tests for the Dreame Vacuum integration."""
import json
import logging
from datetime import timedelta

import pytest
import requests

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    translation,
)
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dreame.const import DOMAIN

TOKEN = "a" * 32

PROPS = {
    4: 85,
    3: 5,
    5: 0,
    16: 1234500,
    17: 600,
    18: 5000000,
    6: -50,
    7: "MyWiFi",
    10: 90,
    11: 80,
    12: 70,
    13: 60,
    14: 12,
    15: 34,
    19: 9876500,
    20: 7200,
    21: 103,
    22: 202,
    23: True,
    24: True,
    25: True,
    26: 2,
}

CLOUD_PROP_VALUES = {
    (2, 1): 1,
    (2, 2): 0,
    (3, 1): 88,
    (4, 2): 20,
    (4, 3): 12.34,
    (4, 4): 2,
    (4, 5): 1,
    (4, 6): 10,
    (4, 18): 0,
    (4, 27): 0,
    (4, 53): True,
    (5, 1): False,
    (9, 2): 85,
    (10, 2): 76,
    (11, 1): 65,
    (12, 2): 120,
    (12, 3): 7,
    (12, 4): 100.5,
    (18, 1): 55,
}


class FakeResponse:
    def __init__(self, payload, status_code=200, text=None):
        self._payload = payload
        self.status_code = status_code
        self.text = text if text is not None else json.dumps(payload)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


class FakeLocalBackend:
    def __init__(self):
        self.calls = []
        self.fail = False

    def post(self, url, json=None, headers=None, timeout=None):
        if self.fail:
            raise requests.ConnectionError("connection refused")
        method = json["method"]
        params = json["params"]
        self.calls.append((method, params))
        if method == "miIO.info":
            return FakeResponse(
                {
                    "result": {
                        "did": "123",
                        "model": "dreame.vacuum.p2150a",
                        "fw_ver": "1.0.0",
                        "mac": "AA:BB:CC:DD:EE:FF",
                    }
                }
            )
        if method == "get_prop":
            return FakeResponse({"result": [PROPS.get(p) for p in params]})
        if method in (
            "app_start",
            "app_stop",
            "app_pause",
            "app_charge",
            "find_me",
            "set_custom_mode",
            "set_water_level",
            "test_cmd",
        ):
            return FakeResponse({"result": []})
        return FakeResponse({"error": {"code": -1, "message": "unknown"}})


class FakeCloudBackend:
    def __init__(self):
        self.login_requests = []
        self.commands = []
        self.auth_fail = False
        self.return_props = True
        self.devices = [
            {
                "did": 661229405,
                "mac": "AA:BB:CC:DD:EE:01",
                "model": "dreame.vacuum.r9506",
                "customName": "菲佣",
                "bindDomain": "10000.mt.cn.iot.dreame.tech:19973",
                "ver": "4.3.9_3884",
                "deviceInfo": {
                    "model": "dreame.vacuum.r9506",
                    "displayName": "菲佣",
                    "categoryPath": "/lifeapps/vacuum",
                },
            }
        ]

    def post(self, url, headers=None, data=None, timeout=None):
        if url.endswith("/dreame-auth/oauth/token"):
            self.login_requests.append((url, headers, data))
            if self.auth_fail:
                return FakeResponse(
                    {"error": "invalid_user", "error_description": "username or password error"},
                    status_code=400,
                )
            return FakeResponse(
                {
                    "access_token": "access-token",
                    "refresh_token": "refresh-token",
                    "expires_in": 3600,
                    "uid": "123",
                    "region": "cn",
                    "lang": "zh",
                    "country": "cn",
                    "tenant_id": "000000",
                }
            )
        if "device/listV2" in url:
            return FakeResponse(
                {
                    "code": 0,
                    "success": True,
                    "data": {"page": {"records": self.devices}},
                }
            )
        if "sendCommand" in url:
            body = json.loads(data)
            self.commands.append((url, headers, body))
            method = body["data"]["method"]
            params = body["data"]["params"]
            if method == "get_properties":
                if not self.return_props:
                    result = []
                else:
                    result = [
                        {
                            "did": item["did"],
                            "siid": item["siid"],
                            "piid": item["piid"],
                            "code": 0,
                            "value": CLOUD_PROP_VALUES.get(
                                (item["siid"], item["piid"])
                            ),
                        }
                        for item in params
                    ]
            elif method == "set_properties":
                result = [
                    {
                        "did": item["did"],
                        "siid": item["siid"],
                        "piid": item["piid"],
                        "code": 0,
                    }
                    for item in params
                ]
            elif method == "action":
                result = [
                    {
                        "did": params["did"],
                        "siid": params["siid"],
                        "aiid": params["aiid"],
                        "code": 0,
                        "out": [],
                    }
                ]
            else:
                return FakeResponse(
                    {"code": -1, "success": False, "msg": "unknown method"}
                )
            return FakeResponse(
                {
                    "code": 0,
                    "success": True,
                    "data": {"id": body["id"], "result": result},
                }
            )
        return FakeResponse({"code": -1, "success": False, "msg": "unknown"})


@pytest.fixture
def local_backend():
    fake = FakeLocalBackend()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("custom_components.dreame.miio.requests.post", fake.post)
        yield fake


@pytest.fixture
def cloud_backend():
    fake = FakeCloudBackend()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(
            "custom_components.dreame.dreame_cloud.requests.post", fake.post
        )
        yield fake


async def _start_local_flow(hass: HomeAssistant):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] == "menu"
    assert result["step_id"] == "user"
    assert set(result["menu_options"]) == {"local", "cloud"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "local"}
    )
    assert result["type"] == "form"
    assert result["step_id"] == "local"
    return result


async def _start_cloud_flow(hass: HomeAssistant):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "cloud"}
    )
    assert result["type"] == "form"
    assert result["step_id"] == "cloud"
    return result


async def test_translations(hass: HomeAssistant):
    en = await translation.async_get_translations(hass, "en", "config", [DOMAIN])
    zh = await translation.async_get_translations(hass, "zh-Hans", "config", [DOMAIN])
    assert en["component.dreame.config.step.user.title"] == "Dreame Vacuum"
    assert zh["component.dreame.config.step.user.title"] == "追觅扫地机器人"
    assert en["component.dreame.config.step.user.menu_options.local"]
    assert en["component.dreame.config.step.user.menu_options.cloud"]
    assert en["component.dreame.config.step.local.data.host"]
    assert en["component.dreame.config.step.cloud.data.username"]
    assert en["component.dreame.config.step.cloud.data.password"]
    assert en["component.dreame.config.step.cloud.data.country"]
    assert en["component.dreame.config.error.cannot_connect"]
    assert en["component.dreame.config.error.invalid_auth"]
    assert en["component.dreame.config.abort.already_configured"]
    opts = await translation.async_get_translations(hass, "en", "options", [DOMAIN])
    assert opts["component.dreame.options.step.init.data.scan_interval"]


async def test_local_config_flow_success(hass: HomeAssistant, local_backend):
    result = await _start_local_flow(hass)
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "192.168.1.50", "token": TOKEN, "name": "Test Vac"},
    )
    assert result["type"] == "create_entry"
    assert result["title"] == "Test Vac"
    assert result["data"]["host"] == "192.168.1.50"
    await hass.async_block_till_done()
    entry = result["result"]
    assert entry.state is ConfigEntryState.LOADED
    assert ("miIO.info", []) in local_backend.calls


async def test_local_config_flow_invalid_token(hass: HomeAssistant):
    result = await _start_local_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "192.168.1.50", "token": "not-a-token", "name": "Test Vac"},
    )
    assert result["type"] == "form"
    assert result["errors"]["base"] == "invalid_token"


async def test_local_config_flow_cannot_connect(hass: HomeAssistant, local_backend):
    local_backend.fail = True
    result = await _start_local_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "192.168.1.50", "token": TOKEN, "name": "Test Vac"},
    )
    assert result["type"] == "form"
    assert result["errors"]["base"] == "cannot_connect"


async def test_local_config_flow_duplicate_aborts(
    hass: HomeAssistant, local_backend
):
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        data={"host": "192.168.1.50", "token": TOKEN, "name": "Test Vac"},
    )
    entry.add_to_hass(hass)
    result = await _start_local_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "192.168.1.50", "token": TOKEN, "name": "Test Vac 2"},
    )
    assert result["type"] == "abort"
    assert result["reason"] == "already_configured"


async def test_cloud_config_flow_single_device(
    hass: HomeAssistant, cloud_backend
):
    result = await _start_cloud_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "username": "user@example.com",
            "password": "secret",
            "country": "cn",
        },
    )
    assert result["type"] == "create_entry"
    assert result["title"] == "菲佣"
    data = result["data"]
    assert data["account_type"] == "dreame"
    assert data["username"] == "user@example.com"
    assert data["did"] == "661229405"
    assert data["model"] == "dreame.vacuum.r9506"
    await hass.async_block_till_done()
    entry = result["result"]
    assert entry.state is ConfigEntryState.LOADED
    assert cloud_backend.login_requests
    assert any("sendCommand" in url for url, _, _ in cloud_backend.commands)

    states = hass.states.async_all()
    counts = {}
    for state in states:
        domain = state.entity_id.split(".")[0]
        counts[domain] = counts.get(domain, 0) + 1
    assert counts.get("vacuum") == 1
    assert counts.get("sensor") == 11
    assert counts.get("button") == 2
    assert counts.get("select") == 2
    assert counts.get("switch") == 2

    vacuum_eid = next(
        s.entity_id for s in states if s.entity_id.startswith("vacuum.")
    )
    vs = hass.states.get(vacuum_eid)
    assert vs.state == "cleaning"
    assert vs.attributes["fan_speed"] == "Strong"
    assert vs.attributes["area"] == pytest.approx(12.34)
    assert vs.attributes["time"] == pytest.approx(20)
    assert vs.attributes["error_code"] == 0

    by_unique = {}
    ent_reg = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
        by_unique[entity.unique_id] = entity.entity_id
    battery_eid = next(
        eid for eid in by_unique.values() if eid.endswith("_battery")
    )
    assert hass.states.get(battery_eid).state == "88"
    area_eid = next(
        eid for eid in by_unique.values() if eid.endswith("_cleaning_area")
    )
    assert hass.states.get(area_eid).state == "12.34"
    brush_eid = next(
        eid for eid in by_unique.values() if eid.endswith("_main_brush_life")
    )
    assert hass.states.get(brush_eid).state == "85"
    select_eids = [
        eid for eid in by_unique.values() if eid.startswith("select.")
    ]
    assert hass.states.get(next(
        eid for eid in select_eids if eid.endswith("_fan_speed")
    )).state == "Strong"
    assert hass.states.get(next(
        eid for eid in select_eids if eid.endswith("_water_level")
    )).state == "Low"

    await hass.services.async_call(
        "vacuum", "start", {"entity_id": vacuum_eid}, blocking=True
    )
    await hass.services.async_call(
        "vacuum", "pause", {"entity_id": vacuum_eid}, blocking=True
    )
    await hass.services.async_call(
        "vacuum", "stop", {"entity_id": vacuum_eid}, blocking=True
    )
    await hass.services.async_call(
        "vacuum", "return_to_base", {"entity_id": vacuum_eid}, blocking=True
    )
    await hass.services.async_call(
        "vacuum", "locate", {"entity_id": vacuum_eid}, blocking=True
    )
    await hass.services.async_call(
        "vacuum",
        "set_fan_speed",
        {"entity_id": vacuum_eid, "fan_speed": "Turbo"},
        blocking=True,
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": next(
            eid for eid in select_eids if eid.endswith("_water_level")
        ), "option": "High"},
        blocking=True,
    )
    actions = [
        (body["data"]["params"]["siid"], body["data"]["params"]["aiid"])
        for _, _, body in cloud_backend.commands
        if body["data"]["method"] == "action"
    ]
    assert (2, 1) in actions and (2, 2) in actions and (4, 2) in actions
    assert (3, 1) in actions and (7, 1) in actions
    sets = [
        body["data"]["params"][0]
        for _, _, body in cloud_backend.commands
        if body["data"]["method"] == "set_properties"
    ]
    assert any(item["siid"] == 4 and item["piid"] == 4 and item["value"] == 3 for item in sets)
    assert any(item["siid"] == 4 and item["piid"] == 5 and item["value"] == 3 for item in sets)


async def test_cloud_config_flow_select_device(
    hass: HomeAssistant, cloud_backend
):
    cloud_backend.devices.append(
        {
            "did": 661229406,
            "mac": "AA:BB:CC:DD:EE:02",
            "model": "dreame.vacuum.r9506",
            "customName": "次卧",
            "bindDomain": "10000.mt.cn.iot.dreame.tech:19973",
            "deviceInfo": {"displayName": "次卧"},
        }
    )
    result = await _start_cloud_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"username": "user@example.com", "password": "secret", "country": "cn"},
    )
    assert result["type"] == "form"
    assert result["step_id"] == "select_device"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"device": "1: 次卧 (dreame.vacuum.r9506)"},
    )
    assert result["type"] == "create_entry"
    assert result["title"] == "次卧"
    await hass.async_block_till_done()


async def test_cloud_config_flow_invalid_auth(
    hass: HomeAssistant, cloud_backend
):
    cloud_backend.auth_fail = True
    result = await _start_cloud_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"username": "user@example.com", "password": "bad", "country": "cn"},
    )
    assert result["type"] == "form"
    assert result["errors"]["base"] == "invalid_auth"


async def test_cloud_config_flow_no_devices(
    hass: HomeAssistant, cloud_backend
):
    cloud_backend.devices = [
        {"model": "dreame.other.device", "did": "1", "deviceInfo": {}}
    ]
    result = await _start_cloud_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"username": "user@example.com", "password": "secret", "country": "cn"},
    )
    assert result["type"] == "form"
    assert result["errors"]["base"] == "no_devices"


async def test_local_setup_entry_entities_and_services(
    hass: HomeAssistant, local_backend, caplog
):
    caplog.set_level(logging.WARNING)
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        data={"host": "192.168.1.50", "token": TOKEN, "name": "Test Vac"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED

    states = hass.states.async_all()
    counts = {}
    for state in states:
        domain = state.entity_id.split(".")[0]
        counts[domain] = counts.get(domain, 0) + 1
    assert counts.get("vacuum") == 1
    assert counts.get("sensor") == 11
    assert counts.get("button") == 2
    assert counts.get("select") == 2
    assert counts.get("switch") == 2

    vacuum_eid = next(
        s.entity_id for s in states if s.entity_id.startswith("vacuum.")
    )
    vs = hass.states.get(vacuum_eid)
    assert vs.state == "cleaning"
    assert vs.attributes["fan_speed"] == "Strong"
    assert vs.attributes["area"] == pytest.approx(123.45)
    assert vs.attributes["time"] == pytest.approx(10)
    assert vs.attributes["error_code"] == 0

    by_unique = {}
    ent_reg = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
        by_unique[entity.unique_id] = entity.entity_id
    state_by_uid = {
        uid: hass.states.get(eid).state for uid, eid in by_unique.items()
    }
    assert state_by_uid[f"{TOKEN}_battery"] == "85"
    assert state_by_uid[f"{TOKEN}_area"] == "123.45"
    assert state_by_uid[f"{TOKEN}_cleaning_time"] == "10"
    assert state_by_uid[f"{TOKEN}_error"] == "No Error"
    assert state_by_uid[f"{TOKEN}_wifi_rssi"] == "-50"
    assert state_by_uid[f"{TOKEN}_main_brush"] == "90"
    assert state_by_uid[f"{TOKEN}_total_area"] == "987.65"
    assert state_by_uid[f"{TOKEN}_total_time"] == "2.0"

    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_device(identifiers={(DOMAIN, entry.entry_id)})
    assert device is not None
    assert device.model == "dreame.vacuum.p2150a"
    assert device.sw_version == "1.0.0"
    assert device.name == "Test Vac"

    await hass.services.async_call(
        "vacuum", "start", {"entity_id": vacuum_eid}, blocking=True
    )
    await hass.services.async_call(
        "vacuum", "pause", {"entity_id": vacuum_eid}, blocking=True
    )
    await hass.services.async_call(
        "vacuum", "stop", {"entity_id": vacuum_eid}, blocking=True
    )
    await hass.services.async_call(
        "vacuum", "return_to_base", {"entity_id": vacuum_eid}, blocking=True
    )
    await hass.services.async_call(
        "vacuum",
        "set_fan_speed",
        {"entity_id": vacuum_eid, "fan_speed": "Turbo"},
        blocking=True,
    )
    await hass.services.async_call(
        "vacuum", "locate", {"entity_id": vacuum_eid}, blocking=True
    )
    await hass.services.async_call(
        "vacuum",
        "send_command",
        {"entity_id": vacuum_eid, "command": "test_cmd", "params": [1]},
        blocking=True,
    )
    methods = [m for m, _ in local_backend.calls]
    assert "app_start" in methods and "app_pause" in methods and "app_stop" in methods
    assert "app_charge" in methods and "find_me" in methods
    assert ("set_custom_mode", [104]) in local_backend.calls
    assert ("test_cmd", [1]) in local_backend.calls

    fan_eid = by_unique[f"{TOKEN}_select_fan_speed"]
    water_eid = by_unique[f"{TOKEN}_select_water_level"]
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": fan_eid, "option": "Strong"},
        blocking=True,
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": water_eid, "option": "High"},
        blocking=True,
    )
    assert ("set_custom_mode", [103]) in local_backend.calls
    assert ("set_water_level", [203]) in local_backend.calls

    for uid, eid in by_unique.items():
        if uid.startswith(f"{TOKEN}_button_"):
            await hass.services.async_call(
                "button", "press", {"entity_id": eid}, blocking=True
            )
    assert [m for m, _ in local_backend.calls].count("find_me") >= 3

    for uid, eid in by_unique.items():
        if uid.startswith(f"{TOKEN}_switch_"):
            await hass.services.async_call(
                "switch", "turn_on", {"entity_id": eid}, blocking=True
            )
            assert hass.states.get(eid).state == "on"
            await hass.services.async_call(
                "switch", "turn_off", {"entity_id": eid}, blocking=True
            )
            assert hass.states.get(eid).state == "off"

    opt = await hass.config_entries.options.async_init(entry.entry_id)
    assert opt["type"] == "form"
    assert opt["step_id"] == "init"
    opt = await hass.config_entries.options.async_configure(
        opt["flow_id"], {"scan_interval": 15}
    )
    assert opt["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.options["scan_interval"] == 15
    assert entry.state is ConfigEntryState.LOADED
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    assert coordinator.update_interval == timedelta(minutes=15)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    vs_after = hass.states.get(vacuum_eid)
    assert vs_after is None or vs_after.state == STATE_UNAVAILABLE
    assert entry.entry_id not in hass.data.get(DOMAIN, {})

    errors = [r.message for r in caplog.records if r.levelno >= logging.ERROR]
    assert not errors


async def test_local_setup_entry_unreachable(hass: HomeAssistant, local_backend):
    local_backend.fail = True
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        data={"host": "192.168.1.50", "token": TOKEN, "name": "Test Vac"},
    )
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert not hass.states.async_all()


async def test_local_send_command_failure(hass: HomeAssistant, local_backend):
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        data={"host": "192.168.1.50", "token": TOKEN, "name": "Test Vac"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    vacuum_eid = next(
        s.entity_id
        for s in hass.states.async_all()
        if s.entity_id.startswith("vacuum.")
    )
    local_backend.fail = True
    with pytest.raises(Exception):
        await hass.services.async_call(
            "vacuum",
            "send_command",
            {"entity_id": vacuum_eid, "command": "test_cmd", "params": []},
            blocking=True,
        )


async def test_coordinator_update_failure_marks_unavailable(
    hass: HomeAssistant, local_backend
):
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        data={"host": "192.168.1.50", "token": TOKEN, "name": "Test Vac"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    local_backend.fail = True
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert not coordinator.last_update_success
    vacuum_eid = next(
        s.entity_id
        for s in hass.states.async_all()
        if s.entity_id.startswith("vacuum.")
    )
    assert hass.states.get(vacuum_eid).state == STATE_UNAVAILABLE


async def test_migrate_entry(hass: HomeAssistant, local_backend):
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=1,
        data={"host": "192.168.1.50", "token": TOKEN, "name": "Test Vac"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.version == 2
    assert entry.state is ConfigEntryState.LOADED
