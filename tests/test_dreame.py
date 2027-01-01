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

AUTO_SETTINGS = [
    {"k": "AutoDry", "v": 1},
    {"k": "FillinLight", "v": 1},
    {"k": "LessColl", "v": 0},
    {"k": "StainIdentify", "v": 1},
    {"k": "SmartHost", "v": 1},
    {"k": "MaterialDirectionClean", "v": 1},
    {"k": "CarpetFineClean", "v": 0},
    {"k": "SbrushExtrSwitch", "v": 1},
    {"k": "MopExtrSwitch", "v": 1},
    {"k": "ExtrFreq", "v": 1},
    {"k": "LacuneMopScalable", "v": 1},
    {"k": "MopScalable2", "v": 1},
    {"k": "MonitorPromptLevel", "v": 1},
    {"k": "MonitorHumanFollow", "v": 1},
    {"k": "SuctionMax", "v": 0},
    {"k": "BackWashType", "v": 1},
    {"k": "CleanRoute", "v": 1},
]

DND_TASK_VALUE = json.dumps(
    [
        {
            "id": 0,
            "en": True,
            "st": "23:00",
            "et": "08:00",
            "wk": 127,
            "ss": 0,
        }
    ]
)

CLOUD_PROP_VALUES = {
    (2, 1): 1,
    (2, 2): 0,
    (3, 1): 88,
    (3, 2): 1,
    (3, 3): '{"enable":false,"startTime":"22:00","endTime":"08:00"}',
    (4, 1): 14,
    (4, 2): 20,
    (4, 3): 12.34,
    (4, 4): 2,
    (4, 5): 1,
    (4, 6): 10,
    (4, 7): 0,
    (4, 11): 1,
    (4, 12): 1,
    (4, 18): 0,
    (4, 20): 0,
    (4, 21): 1,
    (4, 22): 2863,
    (4, 23): 5632,
    (4, 25): 0,
    (4, 26): 0,
    (4, 27): 0,
    (4, 28): 3,
    (4, 34): 1,
    (4, 36): 6,
    (4, 37): 1,
    (4, 40): 2,
    (4, 41): 0,
    (4, 46): 1,
    (4, 48): "[]",
    (4, 49): 1,
    (4, 50): json.dumps(AUTO_SETTINGS, separators=(",", ":")),
    (4, 51): 1,
    (4, 53): True,
    (4, 58): 1,
    (4, 60): 0,
    (4, 63): 0,
    (4, 64): 0,
    (5, 1): True,
    (5, 2): "23:00",
    (5, 3): "08:00",
    (5, 4): DND_TASK_VALUE,
    (6, 7): 0,
    (6, 11): 0,
    (6, 14): 0,
    (7, 1): 60,
    (7, 5): 1,
    (7, 10): "ZH",
    (9, 1): 116,
    (9, 2): 85,
    (10, 1): 16,
    (10, 2): 76,
    (11, 1): 65,
    (11, 2): 120,
    (12, 1): 1755580927,
    (12, 2): 120,
    (12, 3): 482,
    (12, 4): 100.5,
    (15, 1): 2,
    (15, 2): 1,
    (15, 3): 1,
    (15, 5): 0,
    (16, 1): 20,
    (16, 2): 6,
    (18, 1): 55,
    (27, 1): 0,
    (27, 2): 0,
    (27, 3): 0,
    (27, 4): 0,
    (27, 5): 0,
    (27, 15): 1,
    (27, 28): 1,
    (28, 1): 16,
    (28, 2): 0,
    (28, 3): 2,
    (28, 4): 0,
    (28, 5): 2,
    (28, 8): 0,
    (28, 14): 1,
    (28, 15): 1,
    (28, 16): 1,
    (28, 18): 1,
    (28, 22): 1,
    (28, 27): 0,
    (28, 28): 1,
    (28, 29): 0,
    (28, 38): 1,
    (28, 47): 80,
    (28, 51): 0,
    (28, 52): 1,
    (28, 61): 0,
    (30, 1): 1,
    (30, 2): 1,
    (10001, 9): "101",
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
    assert counts.get("sensor") == 42
    assert counts.get("binary_sensor") == 5
    assert counts.get("button") == 18
    assert counts.get("select") == 20
    assert counts.get("switch") == 48
    assert counts.get("number") == 5
    assert counts.get("time") == 4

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


def _entity_id_for(by_unique, suffix):
    for uid, eid in by_unique.items():
        if uid == suffix or uid.endswith(f"_{suffix}"):
            return eid
    raise AssertionError(f"Entity not found for suffix {suffix}")


def _set_items(cloud_backend):
    return [
        item
        for _, _, body in cloud_backend.commands
        if body["data"]["method"] == "set_properties"
        for item in body["data"]["params"]
    ]


def _actions(cloud_backend):
    return [
        body["data"]["params"]
        for _, _, body in cloud_backend.commands
        if body["data"]["method"] == "action"
    ]


async def _setup_cloud_entry(hass, cloud_backend):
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
    await hass.async_block_till_done()
    entry = result["result"]
    assert entry.state is ConfigEntryState.LOADED
    ent_reg = er.async_get(hass)
    by_unique = {
        entity.unique_id: entity.entity_id
        for entity in er.async_entries_for_config_entry(
            ent_reg, entry.entry_id
        )
    }
    return entry, by_unique


async def test_cloud_s50_full_properties_and_settings(
    hass: HomeAssistant, cloud_backend
):
    entry, by_unique = await _setup_cloud_entry(hass, cloud_backend)

    def state_of(suffix):
        eid = _entity_id_for(by_unique, suffix)
        return hass.states.get(eid)

    # Read back the S50 Pro properties exposed by the new sensors.
    expected_sensor_states = {
        "cloud_sensor_state": "Sweeping",
        "cloud_sensor_status": "Sleeping",
        "cloud_sensor_relocation_status": "Located",
        "cloud_sensor_task_status": "Completed",
        "cloud_sensor_mop_pad_state": "Mop Installed",
        "cloud_sensor_dust_collection": "Available",
        "cloud_sensor_auto_empty_status": "Idle",
        "cloud_sensor_self_wash_base_status": "Idle",
        "cloud_sensor_low_water_warning": "No Warning",
        "cloud_sensor_drainage_status": "Idle",
        "cloud_sensor_task_type": "Standard",
        "cloud_sensor_charging_status": "Charging Completed",
        "cloud_sensor_main_brush_time_left": "116",
        "cloud_sensor_side_brush_time_left": "16",
        "cloud_sensor_filter_time_left": "120",
        "cloud_sensor_sensor_dirty_left": "20",
        "cloud_sensor_sensor_dirty_time_left": "6",
        "cloud_sensor_wheel_dirty_left": "1",
        "cloud_sensor_wheel_dirty_time_left": "1",
        "cloud_sensor_cleaning_count": "482",
        "cloud_sensor_clean_water_tank_status": "Installed",
        "cloud_sensor_dirty_water_tank_status": "Installed",
        "cloud_sensor_dust_bag_status": "Installed",
        "cloud_sensor_detergent_status": "Installed",
        "cloud_sensor_station_drainage_status": "Idle",
        "cloud_sensor_hot_water_status": "Enabled",
        "cloud_sensor_cleaning_progress": "0",
        "cloud_sensor_drying_progress": "0",
        "cloud_sensor_firmware_version": "4.3.9_3884",
    }
    for suffix, expected in expected_sensor_states.items():
        state = state_of(suffix)
        assert state is not None, suffix
        assert state.state == expected, (suffix, state.state)
    first_date = state_of("cloud_sensor_first_cleaning_date")
    assert first_date is not None and first_date.state.startswith("2025-08-19")

    expected_binary_states = {
        "binary_sensor_charging_state": "off",
        "binary_sensor_mechanical_foot_status": "on",
        "binary_sensor_lds_status": "off",
        "binary_sensor_problem": "off",
        "binary_sensor_maintenance": "on",
    }
    for suffix, expected in expected_binary_states.items():
        state = state_of(suffix)
        assert state is not None, suffix
        assert state.state == expected, (suffix, state.state)

    expected_select_states = {
        "select_fan_speed": "Strong",
        "select_water_level": "Low",
        "select_cleaning_mode": "Sweeping & Mopping",
        "select_carpet_cleaning": "Ignore",
        "select_drying_time": "2h",
        "select_voice_assistant_language": "ZH",
        "select_low_lying_area_frequency": "Weekly",
        "select_mop_pad_humidity": "Moist",
        "select_mop_extend_frequency": "Intelligent",
        "select_self_clean_frequency": "By Area",
        "select_cleaning_route": "Standard",
        "select_battery_charge_level": "80%",
        "select_cleangenius": "Routine Cleaning",
        "select_cleangenius_mode": "Vacuum & Mop",
        "select_water_temperature": "Normal",
        "select_auto_lds_coverage": "Extreme",
        "select_obstacle_crossing": "Synchronized",
        "select_streaming_voice_prompt": "Strong",
        "select_auto_empty_mode": "High Frequency",
        "select_washing_mode": "Standard",
    }
    for suffix, expected in expected_select_states.items():
        state = state_of(suffix)
        assert state is not None, suffix
        assert state.state == expected, (suffix, state.state)

    expected_switch_states = {
        "switch_resume_cleaning": "on",
        "switch_carpet_boost": "on",
        "switch_obstacle_avoidance": "on",
        "switch_customized_cleaning": "off",
        "switch_child_lock": "off",
        "switch_dnd": "on",
        "switch_dnd_disable_resume_cleaning": "on",
        "switch_dnd_disable_auto_empty": "on",
        "switch_dnd_reduce_volume": "on",
        "switch_multi_floor_map": "off",
        "switch_self_clean": "on",
        "switch_auto_water_refilling": "on",
        "switch_intelligent_recognition": "on",
        "switch_auto_drying": "on",
        "switch_mop_washing_with_detergent": "on",
        "switch_mopping_with_detergent": "on",
        "switch_voice_assistant": "on",
        "switch_ai_obstacle_detection": "on",
        "switch_ai_obstacle_image_upload": "on",
        "switch_ai_obstacle_picture": "on",
        "switch_ai_pet_detection": "off",
        "switch_ai_furniture_detection": "on",
        "switch_ai_fluid_detection": "on",
        "switch_fuzzy_obstacle_detection": "on",
        "switch_pet_picture": "on",
        "switch_pet_focused_detection": "off",
        "switch_large_particles_boost": "on",
        "switch_fill_light": "on",
        "switch_collision_avoidance": "off",
        "switch_stain_avoidance": "on",
        "switch_floor_direction_cleaning": "on",
        "switch_intensive_carpet_cleaning": "off",
        "switch_side_reach": "on",
        "switch_mop_extend": "on",
        "switch_gap_cleaning_extension": "on",
        "switch_mopping_under_furnitures": "on",
        "switch_off_peak_charging": "off",
        "switch_human_follow": "on",
        "switch_max_suction_power": "off",
        "switch_clean_carpets_first": "off",
        "switch_smart_mop_washing": "on",
        "switch_silent_drying": "off",
        "switch_hair_compression": "on",
        "switch_side_brush_carpet_rotate": "off",
        "switch_ring_light_always_on": "off",
        "switch_dynamic_obstacle_cleaning": "on",
        "switch_lds_state": "off",
        "switch_camera_light_brightness_auto": "on",
    }
    for suffix, expected in expected_switch_states.items():
        state = state_of(suffix)
        assert state is not None, suffix
        assert state.state == expected, (suffix, state.state)

    for suffix, expected in {
        "number_volume": 60,
        "number_self_clean_area": 22,
        "number_self_clean_time": 22,
        "number_camera_light_brightness": 100,
        "number_wetness_level": 16,
    }.items():
        state = state_of(suffix)
        assert state is not None, suffix
        assert float(state.state) == expected, (suffix, state.state)

    assert state_of("time_dnd_start").state.startswith("23:00")
    assert state_of("time_dnd_end").state.startswith("08:00")
    assert state_of("time_off_peak_charging_start").state.startswith("22:00")
    assert state_of("time_off_peak_charging_end").state.startswith("08:00")

    # Write settings via select / switch / number / time services.
    await hass.services.async_call(
        "select",
        "select_option",
        {
            "entity_id": state_of("select_cleaning_mode").entity_id,
            "option": "Sweeping",
        },
        blocking=True,
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {
            "entity_id": state_of("select_mop_pad_humidity").entity_id,
            "option": "Wet",
        },
        blocking=True,
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {
            "entity_id": state_of("select_self_clean_frequency").entity_id,
            "option": "By Time",
        },
        blocking=True,
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {
            "entity_id": state_of("select_auto_empty_mode").entity_id,
            "option": "Off",
        },
        blocking=True,
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {
            "entity_id": state_of("select_battery_charge_level").entity_id,
            "option": "100%",
        },
        blocking=True,
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {
            "entity_id": state_of("select_obstacle_crossing").entity_id,
            "option": "Intelligent",
        },
        blocking=True,
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {
            "entity_id": state_of("select_washing_mode").entity_id,
            "option": "Deep",
        },
        blocking=True,
    )
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": state_of("switch_auto_drying").entity_id},
        blocking=True,
    )
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": state_of("switch_ai_obstacle_detection").entity_id},
        blocking=True,
    )
    await hass.services.async_call(
        "switch",
        "turn_on",
        {"entity_id": state_of("switch_ai_pet_detection").entity_id},
        blocking=True,
    )
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": state_of("switch_camera_light_brightness_auto").entity_id},
        blocking=True,
    )
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": state_of("switch_dnd").entity_id},
        blocking=True,
    )
    await hass.services.async_call(
        "switch",
        "turn_on",
        {"entity_id": state_of("switch_off_peak_charging").entity_id},
        blocking=True,
    )
    await hass.services.async_call(
        "switch",
        "turn_on",
        {"entity_id": state_of("switch_stain_avoidance").entity_id},
        blocking=True,
    )
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": state_of("number_volume").entity_id, "value": 75},
        blocking=True,
    )
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": state_of("number_wetness_level").entity_id, "value": 20},
        blocking=True,
    )
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": state_of("number_self_clean_area").entity_id, "value": 25},
        blocking=True,
    )
    await hass.services.async_call(
        "number",
        "set_value",
        {
            "entity_id": state_of("number_camera_light_brightness").entity_id,
            "value": 80,
        },
        blocking=True,
    )
    from datetime import time as dt_time

    await hass.services.async_call(
        "time",
        "set_value",
        {"entity_id": state_of("time_dnd_start").entity_id, "time": dt_time(22, 30)},
        blocking=True,
    )
    await hass.services.async_call(
        "time",
        "set_value",
        {"entity_id": state_of("time_dnd_end").entity_id, "time": dt_time(7, 15)},
        blocking=True,
    )
    await hass.services.async_call(
        "time",
        "set_value",
        {
            "entity_id": state_of("time_off_peak_charging_start").entity_id,
            "time": dt_time(21, 30),
        },
        blocking=True,
    )
    await hass.services.async_call(
        "time",
        "set_value",
        {
            "entity_id": state_of("time_off_peak_charging_end").entity_id,
            "time": dt_time(6, 45),
        },
        blocking=True,
    )

    sets = _set_items(cloud_backend)

    def has_set(siid, piid, value):
        return any(
            item["siid"] == siid
            and item["piid"] == piid
            and item.get("value") == value
            for item in _set_items(cloud_backend)
        )

    assert has_set(4, 23, 5634)  # cleaning_mode Sweeping
    assert has_set(28, 1, 27)  # mop_pad_humidity Wet
    assert has_set(4, 50, '{"k":"BackWashType","v":2}')
    assert has_set(15, 1, 0)  # auto_empty_mode Off
    assert has_set(28, 47, 100)  # battery_charge_level
    assert has_set(28, 38, 2)  # obstacle crossing intelligent
    assert has_set(4, 46, 2) and has_set(28, 22, 0)  # washing mode Deep
    assert has_set(4, 50, '{"k":"AutoDry","v":0}')
    assert has_set(4, 22, 2861)  # AI obstacle detection off
    assert has_set(4, 22, 2877)  # AI pet detection on
    assert has_set(10001, 9, "40")  # camera light brightness auto off
    assert has_set(4, 50, '{"k":"StainIdentify","v":2}')
    assert has_set(7, 1, 75)
    assert has_set(28, 1, 20)
    assert has_set(4, 23, 6400)  # self_clean_area 25
    assert has_set(10001, 9, "80")

    dnd_payloads = [
        json.loads(item["value"])
        for item in sets
        if item["siid"] == 5 and item["piid"] == 4
    ]
    assert any(task[0]["en"] is False for task in dnd_payloads)
    assert any(task[0]["st"] == "22:30" for task in dnd_payloads)
    assert any(task[0]["et"] == "07:15" for task in dnd_payloads)

    off_peak_payloads = [
        json.loads(item["value"])
        for item in sets
        if item["siid"] == 3 and item["piid"] == 3
    ]
    assert any(payload["enable"] is True for payload in off_peak_payloads)
    assert any(payload["startTime"] == "21:30" for payload in off_peak_payloads)
    assert any(payload["endTime"] == "06:45" for payload in off_peak_payloads)

    # Press every S50 action button and verify the cloud command.
    for suffix in (
        "button_reset_main_brush",
        "button_reset_side_brush",
        "button_reset_filter",
        "button_reset_sensor",
        "button_reset_wheel",
        "button_start_auto_empty",
        "button_clear_warning",
        "button_start_fast_mapping",
        "button_start_mapping",
        "button_self_clean",
        "button_manual_drying",
        "button_water_tank_draining",
        "button_empty_water_tank",
        "button_base_station_self_repair",
        "button_base_station_cleaning",
        "button_reload_shortcuts",
    ):
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": state_of(suffix).entity_id},
            blocking=True,
        )

    actions = _actions(cloud_backend)
    action_ids = [(item["siid"], item["aiid"]) for item in actions]
    for expected in (
        (9, 1),
        (10, 1),
        (11, 1),
        (16, 1),
        (30, 1),
        (15, 1),
        (4, 3),
        (4, 1),
        (4, 4),
    ):
        assert expected in action_ids
    start_mapping = [
        item
        for item in actions
        if item["siid"] == 4 and item["aiid"] == 1
    ]
    assert any(
        {"piid": 1, "value": 21} in item.get("in", [])
        for item in start_mapping
    )
    assert any(
        {"piid": 1, "value": 2} in item.get("in", [])
        and {"piid": 10, "value": "3"} in item.get("in", [])
        for item in start_mapping
    )
    wash_actions = [
        item
        for item in actions
        if item["siid"] == 4 and item["aiid"] == 4
    ]
    wash_params = [
        param.get("value")
        for item in wash_actions
        for param in item.get("in", [])
        if param.get("piid") == 10
    ]
    for expected in ("1,1", "3,1", "7,1", "9,1", "5,1"):
        assert expected in wash_params
    assert has_set(99, 8, '{"bittest":[17,0]}')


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
