"""Tests for the Dreame Vacuum integration."""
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


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class FakeBackend:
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


@pytest.fixture
def backend():
    fake = FakeBackend()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("custom_components.dreame.miio.requests.post", fake.post)
        yield fake


async def test_translations(hass: HomeAssistant):
    en = await translation.async_get_translations(hass, "en", "config", [DOMAIN])
    zh = await translation.async_get_translations(hass, "zh-Hans", "config", [DOMAIN])
    assert en["component.dreame.config.step.user.title"] == "Dreame Vacuum"
    assert zh["component.dreame.config.step.user.title"] == "追觅扫地机器人"
    assert en["component.dreame.config.error.cannot_connect"]
    assert en["component.dreame.config.abort.already_configured"]
    opts = await translation.async_get_translations(hass, "en", "options", [DOMAIN])
    assert opts["component.dreame.options.step.init.data.scan_interval"]


async def test_config_flow_success(hass: HomeAssistant, backend):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] == "form"
    assert result["step_id"] == "user"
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
    assert ("miIO.info", []) in backend.calls


async def test_config_flow_invalid_token(hass: HomeAssistant):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "192.168.1.50", "token": "not-a-token", "name": "Test Vac"},
    )
    assert result["type"] == "form"
    assert result["errors"]["base"] == "invalid_token"


async def test_config_flow_cannot_connect(hass: HomeAssistant, backend):
    backend.fail = True
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "192.168.1.50", "token": TOKEN, "name": "Test Vac"},
    )
    assert result["type"] == "form"
    assert result["errors"]["base"] == "cannot_connect"


async def test_config_flow_duplicate_aborts(hass: HomeAssistant, backend):
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        data={"host": "192.168.1.50", "token": TOKEN, "name": "Test Vac"},
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "192.168.1.50", "token": TOKEN, "name": "Test Vac 2"},
    )
    assert result["type"] == "abort"
    assert result["reason"] == "already_configured"


async def test_setup_entry_entities_and_services(
    hass: HomeAssistant, backend, caplog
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
    methods = [m for m, _ in backend.calls]
    assert "app_start" in methods and "app_pause" in methods and "app_stop" in methods
    assert "app_charge" in methods and "find_me" in methods
    assert ("set_custom_mode", [104]) in backend.calls
    assert ("test_cmd", [1]) in backend.calls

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
    assert ("set_custom_mode", [103]) in backend.calls
    assert ("set_water_level", [203]) in backend.calls

    for uid, eid in by_unique.items():
        if uid.startswith(f"{TOKEN}_button_"):
            await hass.services.async_call(
                "button", "press", {"entity_id": eid}, blocking=True
            )
    assert [m for m, _ in backend.calls].count("find_me") >= 3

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


async def test_setup_entry_unreachable(hass: HomeAssistant, backend):
    backend.fail = True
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


async def test_send_command_failure(hass: HomeAssistant, backend):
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
    backend.fail = True
    with pytest.raises(Exception):
        await hass.services.async_call(
            "vacuum",
            "send_command",
            {"entity_id": vacuum_eid, "command": "test_cmd", "params": []},
            blocking=True,
        )


async def test_coordinator_update_failure_marks_unavailable(
    hass: HomeAssistant, backend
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
    backend.fail = True
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert not coordinator.last_update_success
    vacuum_eid = next(
        s.entity_id
        for s in hass.states.async_all()
        if s.entity_id.startswith("vacuum.")
    )
    assert hass.states.get(vacuum_eid).state == STATE_UNAVAILABLE


async def test_migrate_entry(hass: HomeAssistant, backend):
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
