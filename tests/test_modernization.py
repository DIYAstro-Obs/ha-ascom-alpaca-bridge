"""Block 6 (2026-12-06): runtime data, actions in async_setup, translated errors, stale devices, diagnostics,
device classes and the DeviceInfo dataclass."""
import importlib
import json
import pathlib
import re

import pytest

import ha_stubs
from helpers import FakeAlpaca, device, loaded_entry, make_coordinator, run

bridge = importlib.import_module("ascom_alpaca_bridge")
const = importlib.import_module("ascom_alpaca_bridge.const")
diagnostics = importlib.import_module("ascom_alpaca_bridge.diagnostics")
sensor = importlib.import_module("ascom_alpaca_bridge.sensor")
DOMAIN = const.DOMAIN
COMPONENT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ascom_alpaca_bridge"
PLATFORM_NAMES = ("binary_sensor", "button", "camera", "cover", "number", "select", "sensor", "switch")


def strings():
    return json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))


# ---- translated errors ---------------------------------------------------------------------------------------
def test_every_translation_key_of_an_error_has_a_message():
    used = set()
    for path in COMPONENT.glob("*.py"):
        used |= set(re.findall(r'translation_key="([a-z_]+)"', path.read_text(encoding="utf-8")))
    assert used, "the errors are translated"
    assert used <= set(strings()["exceptions"]), used - set(strings()["exceptions"])


def test_the_english_translation_has_the_same_messages():
    english = json.loads((COMPONENT / "translations" / "en.json").read_text(encoding="utf-8"))
    assert english["exceptions"] == strings()["exceptions"]


def test_a_refused_command_shows_the_message_of_the_device():
    alpaca = FakeAlpaca()
    coordinator = make_coordinator(alpaca, [device("Focuser")])
    alpaca.put_errors["move"] = (1025, "Position out of range")
    with pytest.raises(ha_stubs.HomeAssistantError) as err:
        run(coordinator.send_command("focuser", 0, "move", {"Position": "99999"}))
    assert err.value.translation_key == "command_failed"
    assert str(err.value) == "focuser 0: move failed: Position out of range (Alpaca error 1025)"


# ---- stale devices -------------------------------------------------------------------------------------------
def registry_with_devices(coordinator):
    current = coordinator.device_uid(coordinator.devices[0])
    registry = coordinator.hass.device_registry
    registry.add("current", {(DOMAIN, current)}, {"entry"})
    registry.add("dropped", {(DOMAIN, "10.0.0.5_focuser_0")}, {"entry"})
    registry.add("other_entry", {(DOMAIN, "elsewhere")}, {"other"})
    registry.add("foreign", {("some_other_domain", "x")}, {"entry"})
    return registry


def test_a_reconfigure_that_drops_a_device_removes_it_from_the_registry():
    coordinator = make_coordinator(FakeAlpaca(), [device("Camera")])
    registry = registry_with_devices(coordinator)
    bridge._remove_stale_devices(coordinator.hass, loaded_entry(coordinator), coordinator)
    assert sorted(registry.devices) == ["current", "foreign", "other_entry"]


def test_only_a_stale_device_can_be_deleted_in_the_ui():
    coordinator = make_coordinator(FakeAlpaca(), [device("Camera")])
    registry = registry_with_devices(coordinator)
    entry = loaded_entry(coordinator)
    assert run(bridge.async_remove_config_entry_device(coordinator.hass, entry, registry.devices["dropped"])) is True
    assert run(bridge.async_remove_config_entry_device(coordinator.hass, entry, registry.devices["current"])) is False


# ---- diagnostics ---------------------------------------------------------------------------------------------
def test_the_diagnostics_hide_the_server_address():
    named = device("Camera", 0)
    named["UniqueID"] = "cam-1234"
    unnamed = device("Focuser", 0)
    unnamed["UniqueID"] = ""
    coordinator = make_coordinator(FakeAlpaca(), [named, unnamed])
    coordinator.data = {"camera_0": {"ccdtemperature": -10.0, "capabilities": {"canabortexposure": True}}}
    entry = loaded_entry(
        coordinator,
        data={"host": "10.0.0.5", "port": 11111, "uid_host": "10.0.0.5:11111", "devices": [named, unnamed]},
        options={"scan_interval": 10},
    )

    result = run(diagnostics.async_get_config_entry_diagnostics(coordinator.hass, entry))
    text = json.dumps(result)
    assert "10.0.0.5" not in text
    assert result["data"]["port"] == 11111
    assert [d["unique_id"] for d in result["devices"]] == ["cam-1234", "**REDACTED** (built from the server address)"]
    assert result["data_of_last_poll"]["camera_0"]["ccdtemperature"] == -10.0


# ---- entities ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", PLATFORM_NAMES)
def test_every_platform_states_its_parallel_updates(name):
    assert importlib.import_module(f"ascom_alpaca_bridge.{name}").PARALLEL_UPDATES == 0


@pytest.mark.parametrize(
    "prop, device_class, unit",
    [
        ("rainrate", "precipitation_intensity", "mm/h"),
        ("skybrightness", "illuminance", "lx"),
    ],
)
def test_observing_conditions_with_a_unit_have_the_device_class(prop, device_class, unit):
    coordinator = make_coordinator(FakeAlpaca(), [device("ObservingConditions")])
    coordinator.data = {"observingconditions_0": {prop: 1.0}}
    added = []
    run(sensor.async_setup_entry(coordinator.hass, loaded_entry(coordinator), lambda items: added.extend(items)))
    [entity] = [e for e in added if e._attr_unique_id.endswith(f"_{prop}")]
    assert (entity._attr_device_class, entity._attr_native_unit_of_measurement) == (device_class, unit)


def test_the_device_info_is_the_dataclass():
    coordinator = make_coordinator(FakeAlpaca(), [device("Camera")])
    coordinator.data = {"camera_0": {"driverversion": "1.2"}}
    added = []
    run(sensor.async_setup_entry(coordinator.hass, loaded_entry(coordinator), lambda items: added.extend(items)))
    info = added[0].device_info
    assert isinstance(info, ha_stubs.DeviceInfo)
    assert info.identifiers == {(DOMAIN, coordinator.device_uid(coordinator.devices[0]))}


def test_nothing_keeps_entry_data_in_hass_data():
    for path in COMPONENT.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "hass.data[DOMAIN]" not in text and "hass.data.get(DOMAIN" not in text, path.name


# ---- names relative to the device, from the translations -----------------------------------------------------
def _all_entities():
    from test_platforms import DEVICE_TYPES, _alpaca

    coordinator = make_coordinator(_alpaca(), [device(t) for t in DEVICE_TYPES])
    run(coordinator.async_refresh())
    entry = loaded_entry(coordinator, "e")
    for platform in PLATFORM_NAMES:
        module = importlib.import_module(f"ascom_alpaca_bridge.{platform}")
        added = []
        run(module.async_setup_entry(coordinator.hass, entry, lambda items: added.extend(items)))
        for entity in added:
            yield platform, entity


def test_every_entity_has_a_translated_name_or_its_own():
    entities = strings()["entity"]
    seen = set()
    for platform, entity in _all_entities():
        seen.add(type(entity).__name__)
        assert entity._attr_has_entity_name is True
        key = entity.translation_key
        if key is None:
            assert hasattr(entity, "_attr_name"), type(entity).__name__
        else:
            assert re.fullmatch(r"[a-z0-9_]+", key), key
            assert key in entities[platform], (platform, key)
    assert {"AlpacaCamera", "AlpacaCover", "AlpacaSwitch", "AlpacaSafetyMonitor"} <= seen


def test_the_main_entities_have_the_device_name_and_channels_their_own():
    names = {type(entity).__name__: entity._attr_name for _, entity in _all_entities() if hasattr(entity, "_attr_name")}
    assert names["AlpacaCamera"] is None and names["AlpacaCover"] is None
    channel_names = [entity._attr_name for _, entity in _all_entities() if type(entity).__name__ == "AlpacaSwitch"]
    assert channel_names and all(not name.startswith("Switch 0 ") for name in channel_names)


def test_names_and_icons_are_not_set_in_the_code():
    allowed = re.compile(r"self\._attr_name = (None|name)\b")
    for path in COMPONENT.glob("*.py"):
        if path.name == "base.py":
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            assert "_attr_icon" not in line, (path.name, line)
            if "self._attr_name =" in line:
                assert allowed.search(line), (path.name, line)


def test_every_icon_belongs_to_a_translated_entity():
    icons = json.loads((COMPONENT / "icons.json").read_text(encoding="utf-8"))["entity"]
    entities = strings()["entity"]
    for platform, keys in icons.items():
        assert set(keys) <= set(entities[platform]), platform
