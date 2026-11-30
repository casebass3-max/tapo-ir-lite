"""Offline regressions for the shared adapter, flow and entity boundaries."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from enum import Enum, IntFlag, auto
import importlib
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).parents[1] / "custom_components" / "tapo_ir_lite"
PACKAGE = "runtime_test_pkg"


class HAError(Exception):
    pass


class Modes(str, Enum):
    OFF = "off"
    COOL = "cool"
    HEAT = "heat"
    HEATING = "heating"
    COOLING = "cooling"


class Features(IntFlag):
    TURN_ON = auto()
    TURN_OFF = auto()
    TARGET_TEMPERATURE = auto()
    FAN_MODE = auto()
    SWING_MODE = auto()


class EntryState(Enum):
    LOADED = auto()
    SETUP_RETRY = auto()


class CoordinatorEntity:
    def __class_getitem__(cls, _item):
        return cls

    def __init__(self, coordinator):
        self.coordinator = coordinator

    @property
    def available(self):
        return self.coordinator.last_update_success

    def async_write_ha_state(self):
        pass


class DataCoordinator:
    def __class_getitem__(cls, _item):
        return cls

    def __init__(self, hass, logger, **kwargs):
        self.hass = hass
        self.config_entry = kwargs["config_entry"]
        self.always_update = kwargs["always_update"]
        self.data = {}
        self.last_update_success = True
        self.last_exception = None
        self.shutdown_called = False

    def async_set_updated_data(self, value):
        self.data = value

    async def async_refresh(self):
        try:
            self.data = await self._async_update_data()
            self.last_update_success = True
        except HAError as err:
            self.last_update_success = False
            self.last_exception = err

    async def async_shutdown(self):
        self.shutdown_called = True


class ClimateEntity:
    @property
    def min_temp(self):
        return self._attr_min_temp

    @property
    def max_temp(self):
        return self._attr_max_temp


class Flow:
    def __init_subclass__(cls, **kwargs):
        pass


def module(name, **attributes):
    result = ModuleType(name)
    result.__path__ = []
    result.__dict__.update(attributes)
    sys.modules[name] = result
    return result


def load_runtime():
    package = module(PACKAGE)
    package.__path__ = [str(ROOT)]
    module("homeassistant")
    module("homeassistant.core", HomeAssistant=object, callback=lambda fn: fn)
    module("homeassistant.config_entries", ConfigEntry=object, ConfigEntryState=EntryState,
           SIGNAL_CONFIG_ENTRY_CHANGED="entry_changed", ConfigEntryChange=SimpleNamespace(UPDATED="updated"),
           ConfigFlow=Flow, OptionsFlow=Flow, ConfigFlowResult=dict)
    module("homeassistant.const", Platform=SimpleNamespace(BUTTON="button", CLIMATE="climate", REMOTE="remote", SENSOR="sensor"),
           ATTR_TEMPERATURE="temperature", UnitOfTemperature=SimpleNamespace(CELSIUS="C"),
           EVENT_HOMEASSISTANT_STOP="stop")
    module("homeassistant.exceptions", HomeAssistantError=HAError, ConfigEntryAuthFailed=HAError, ConfigEntryNotReady=HAError)
    module("homeassistant.helpers")
    module("homeassistant.helpers.device_registry", DeviceInfo=dict, DeviceEntry=object, async_get=Mock())
    module("homeassistant.helpers.entity_registry", async_get=Mock())
    module("homeassistant.helpers.entity", EntityCategory=SimpleNamespace(CONFIG="config", DIAGNOSTIC="diagnostic"),
           entity_sources=Mock())
    module("homeassistant.helpers.dispatcher", async_dispatcher_connect=Mock())
    module("homeassistant.helpers.typing", ConfigType=dict)
    module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
    module("homeassistant.helpers.update_coordinator", CoordinatorEntity=CoordinatorEntity,
           DataUpdateCoordinator=DataCoordinator, UpdateFailed=HAError)
    module("homeassistant.helpers.issue_registry", async_create_issue=Mock(), async_delete_issue=Mock(),
           IssueSeverity=SimpleNamespace(WARNING="warning"))
    module("homeassistant.util")
    module("homeassistant.util.dt", utcnow=lambda: datetime.now(timezone.utc))
    module("homeassistant.components")
    module("homeassistant.components.button", ButtonEntity=type("ButtonEntity", (), {}))
    module("homeassistant.components.remote", RemoteEntity=type("RemoteEntity", (), {}))
    module("homeassistant.components.climate", ClimateEntity=ClimateEntity)
    module("homeassistant.components.climate.const", ClimateEntityFeature=Features, HVACAction=Modes, HVACMode=Modes)
    selector_names = ("NumberSelector", "NumberSelectorConfig", "SelectSelector", "SelectSelectorConfig",
                      "SelectOptionDict", "TextSelector", "TextSelectorConfig")
    module("homeassistant.helpers.selector", **{name: Mock() for name in selector_names},
           NumberSelectorMode=SimpleNamespace(BOX="box"), SelectSelectorMode=SimpleNamespace(DROPDOWN="dropdown"),
           TextSelectorType=SimpleNamespace(EMAIL="email", PASSWORD="password", TEXT="text"))
    module("voluptuous", Schema=lambda value: value,
           Required=lambda value, **kwargs: value, Optional=lambda value, **kwargs: value,
           All=lambda *args: args, Length=Mock(), Coerce=Mock(), Range=Mock())
    module("homeassistant.helpers.config_validation", string=str, boolean=bool, ensure_list=list,
           config_entry_only_config_schema=lambda domain: {"domain": domain})
    modules = {
        name: importlib.import_module(f"{PACKAGE}.{name}")
        for name in ("errors", "parsing", "shared_api", "coordinator", "button", "remote", "climate", "config_flow")
    }
    spec = importlib.util.spec_from_file_location(f"{PACKAGE}.lifecycle", ROOT / "__init__.py")
    lifecycle = importlib.util.module_from_spec(spec)
    lifecycle.__package__ = PACKAGE
    spec.loader.exec_module(lifecycle)
    modules["lifecycle"] = lifecycle
    return SimpleNamespace(**modules)


with patch.dict(sys.modules):
    runtime = load_runtime()


def shared_runtime(children=(), healthy=True):
    """Build a fake core TP-Link entry whose coordinator must never refresh."""
    hub = SimpleNamespace(children=list(children), _info={"device_id": "hub"}, host="hub.local")
    parent = SimpleNamespace(device=hub, last_update_success=healthy,
                             async_refresh=AsyncMock(), async_request_refresh=AsyncMock())
    entry = SimpleNamespace(state=EntryState.LOADED, runtime_data=SimpleNamespace(parent_coordinator=parent),
                            title="Hub", entry_id="core", unique_id=None)
    hass = SimpleNamespace(config_entries=SimpleNamespace(async_get_entry=lambda _: entry))
    return hass, parent


def ir_child(device_id="remote", query=None):
    return SimpleNamespace(
        _info={"device_id": device_id, "category": "ir.remote",
               "key_list": [{"name": "power", "id": 1}]},
        protocol=SimpleNamespace(query=query or AsyncMock(return_value={})),
    )


class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    def coordinator(self, api=None):
        api = api or SimpleNamespace(
            host="test.invalid", hub_id="hub", identifier_domain="tplink",
            hub_name="Hub", hub_model="H110", hub_fw="test",
            async_control_ac=AsyncMock(),
        )
        return runtime.coordinator.TapoIrCoordinator(
            SimpleNamespace(bus=SimpleNamespace(async_fire=Mock())),
            SimpleNamespace(entry_id="ir"), api, 300,
        )

    async def test_shared_read_never_forces_parent_refresh(self):
        hass, parent = shared_runtime([ir_child()])
        api = runtime.shared_api.TapoIrSharedApi(hass, "core")
        await api.async_connect()
        devices = await api.async_enumerate()
        self.assertEqual([d["device_id"] for d in devices], ["remote"])
        self.assertEqual([k["name"] for k in devices[0]["keys"]], ["power"])
        parent.async_refresh.assert_not_awaited()
        parent.async_request_refresh.assert_not_awaited()

    async def test_shared_read_rejects_unhealthy_parent(self):
        hass, _parent = shared_runtime([ir_child()], healthy=False)
        api = runtime.shared_api.TapoIrSharedApi(hass, "core")
        with self.assertRaises(runtime.errors.TapoIrConnectionError):
            await api.async_get_raw_devices()

    async def test_send_refused_while_parent_unhealthy(self):
        query = AsyncMock(return_value={})
        hass, _parent = shared_runtime([ir_child(query=query)], healthy=False)
        api = runtime.shared_api.TapoIrSharedApi(hass, "core")
        with self.assertRaises(runtime.errors.TapoIrConnectionError):
            await api.async_fire("remote", "power")
        query.assert_not_awaited()

    async def test_hub_identity_matches_between_flow_and_runtime(self):
        hass, parent = shared_runtime([ir_child()])
        parent.device.device_id = "attr-id"
        parent.device._info = {"device_id": "info-id"}
        entry = hass.config_entries.async_get_entry("core")
        hass.config_entries.async_entries = lambda _domain: [entry]
        api = runtime.shared_api.TapoIrSharedApi(hass, "core")
        await api.async_connect()
        hubs = runtime.shared_api.discover_shared_hubs(hass)
        self.assertEqual(hubs[0].hub_id, api.hub_id)
        self.assertEqual(api.hub_id, "attr-id")

    async def test_fire_sends_only_stored_key_once(self):
        query = AsyncMock(return_value={})
        hass, _parent = shared_runtime([ir_child(query=query)])
        api = runtime.shared_api.TapoIrSharedApi(hass, "core")
        await api.async_fire("remote", "power")
        query.assert_awaited_once_with(
            {"multipleRequest": {"requests": [{"method": "sendIrCmdById", "params": {"name": "power"}}]}}
        )

    async def test_send_failure_is_not_retried(self):
        query = AsyncMock(side_effect=OSError("offline"))
        hass, _parent = shared_runtime([ir_child(query=query)])
        api = runtime.shared_api.TapoIrSharedApi(hass, "core")
        with self.assertRaises(runtime.errors.TapoIrConnectionError):
            await api.async_fire("remote", "power")
        self.assertEqual(query.await_count, 1)

    async def test_non_allowlisted_hub_method_is_refused_before_sending(self):
        query = AsyncMock(return_value={})
        hass, _parent = shared_runtime([ir_child(query=query)])
        api = runtime.shared_api.TapoIrSharedApi(hass, "core")
        for method in ("deleteRemote", "setKeyInfo", "addIrRemoteDevice", "startIrReceiveMode"):
            with self.subTest(method=method), self.assertRaises(runtime.errors.TapoIrConnectionError):
                await api._async_send("remote", method, {})
        query.assert_not_awaited()

    async def test_flow_aborts_without_shared_hub_and_never_asks_credentials(self):
        flow = runtime.config_flow.TapoIrConfigFlow()
        flow.hass = object()
        flow.async_abort = Mock(return_value={"type": "abort"})
        flow.async_show_form = Mock()
        with patch.object(runtime.config_flow, "discover_shared_hubs", return_value=[]):
            await flow.async_step_user()
        flow.async_abort.assert_called_once_with(reason="no_shared_hub")
        flow.async_show_form.assert_not_called()
        self.assertFalse(hasattr(flow, "async_step_direct"))
        self.assertFalse(hasattr(flow, "async_step_reauth"))

    async def test_flow_offers_loaded_shared_hubs(self):
        flow = runtime.config_flow.TapoIrConfigFlow()
        flow.hass = object()
        flow.async_show_form = Mock(return_value={})
        hubs = [SimpleNamespace(entry_id="hub")]
        with patch.object(runtime.config_flow, "discover_shared_hubs", return_value=hubs), \
             patch.object(runtime.config_flow, "_shared_schema", return_value={}) as schema:
            await flow.async_step_user()
        schema.assert_called_once_with(hubs)

    async def test_failed_setup_raises_not_ready(self):
        api = SimpleNamespace(async_connect=AsyncMock(side_effect=runtime.errors.TapoIrConnectionError("offline")))
        entry = SimpleNamespace(options={}, data={}, entry_id="entry", title="Hub")
        with patch.object(runtime.lifecycle, "_build_api", return_value=api):
            with self.assertRaises(HAError):
                await runtime.lifecycle.async_setup_entry(object(), entry)

    async def test_failed_first_refresh_shuts_down_coordinator(self):
        api = SimpleNamespace(async_connect=AsyncMock())
        coordinator = SimpleNamespace(async_config_entry_first_refresh=AsyncMock(side_effect=HAError("offline")),
                                      async_shutdown=AsyncMock())
        entry = SimpleNamespace(options={}, data={}, entry_id="entry", title="Hub")
        with patch.object(runtime.lifecycle, "_build_api", return_value=api), \
             patch.object(runtime.lifecycle, "TapoIrCoordinator", return_value=coordinator):
            with self.assertRaises(HAError):
                await runtime.lifecycle.async_setup_entry(object(), entry)
        coordinator.async_shutdown.assert_awaited_once()

    async def test_concurrent_ac_changes_preserve_both_fields(self):
        coordinator = self.coordinator()
        coordinator.data = {"ac": {"ac_state": {"P": 1, "M": 0, "T": 22, "S": 1, "D": 0}}}
        async def send(*args, **kwargs):
            await asyncio.sleep(0)
        coordinator.api.async_control_ac.side_effect = send
        await asyncio.gather(coordinator.async_control_ac("ac", temp=24),
                             coordinator.async_control_ac("ac", wind_speed=3))
        state = coordinator.data["ac"]["ac_state"]
        self.assertEqual((state["T"], state["S"]), (24, 3))

    async def test_numeric_key_identity_survives_protocol_rename(self):
        coordinator = self.coordinator()
        key = {"id": 1, "name": "old", "label": "Power", "icon": "mdi:power"}
        device = {"device_id": "remote", "name": "Remote", "keys": [key]}
        button = runtime.button.TapoIrKeyButton(coordinator, device, key, "remote_key_1")
        coordinator.data = {"remote": {**device, "keys": [{**key, "name": "new"}]}}
        coordinator.async_fire = AsyncMock()
        self.assertTrue(button.available)
        await button.async_press()
        coordinator.async_fire.assert_awaited_once_with("remote", "new")

    async def test_remote_resolves_exact_names_and_validates_before_transmission(self):
        coordinator = self.coordinator()
        keys = [
            {"name": "power", "label": "Source", "slug": "source"},
            {"name": "source", "label": "Input", "slug": "input"},
        ]
        device = {"device_id": "remote", "name": "Remote", "keys": keys}
        coordinator.data = {"remote": device}
        remote = runtime.remote.TapoIrRemote(coordinator, device)
        remote.entity_id = "remote.test"
        coordinator.async_fire = AsyncMock()
        self.assertEqual(remote._resolve_key("source"), "source")
        with self.assertRaises(HAError):
            await remote.async_send_command(["power", "invalid"])
        coordinator.async_fire.assert_not_awaited()
        with patch.object(runtime.remote.asyncio, "sleep", new_callable=AsyncMock) as sleep:
            await remote.async_send_command(["power"], num_repeats=2, delay_secs=1)
            sleep.assert_awaited_once_with(1)

    async def test_remote_bounds_repeats_and_delay(self):
        coordinator = self.coordinator()
        device = {"device_id": "remote", "name": "Remote",
                  "keys": [{"name": "power", "label": "Power", "slug": "power"}]}
        coordinator.data = {"remote": device}
        remote = runtime.remote.TapoIrRemote(coordinator, device)
        remote.entity_id = "remote.test"
        coordinator.async_fire = AsyncMock()
        for kwargs in ({"num_repeats": 21}, {"num_repeats": 0}, {"delay_secs": 5.1},
                       {"delay_secs": -1}, {"delay_secs": float("inf")}):
            with self.subTest(kwargs=kwargs), self.assertRaises(HAError):
                await remote.async_send_command(["power"], **kwargs)
        with self.assertRaises(HAError):
            await remote.async_send_command(["power"] * 2, num_repeats=16)
        coordinator.async_fire.assert_not_awaited()

    async def test_climate_unknown_and_combined_mode_temperature(self):
        coordinator = self.coordinator()
        device = {"device_id": "ac", "name": "AC", "ac_state": {}}
        coordinator.data = {"ac": device}
        climate = runtime.climate.TapoIrAcClimate(coordinator, device)
        self.assertIsNone(climate.hvac_mode)
        self.assertIsNone(climate.hvac_action)
        coordinator.async_control_ac = AsyncMock()
        await climate.async_set_temperature(temperature=23, hvac_mode=Modes.HEAT)
        coordinator.async_control_ac.assert_awaited_once_with("ac", temp=23, power=True, mode=1)

if __name__ == "__main__":
    unittest.main()
