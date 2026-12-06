"""Fixes of the review of 2026-12-06: the light field of an exposure, device_id as a list (target), the camera
image when a download fails and the discovery socket. The reconfigure without a second reload is tested in
test_config_flow.py and test_options.py."""
import asyncio
import importlib
import types

import pytest
import voluptuous as vol

from ha_stubs import ServiceValidationError
from helpers import FakeAlpaca, device, image_bytes, make_coordinator, run

bridge = importlib.import_module("ascom_alpaca_bridge")
const = importlib.import_module("ascom_alpaca_bridge.const")
discovery = importlib.import_module("ascom_alpaca_bridge.discovery")
DOMAIN = const.DOMAIN


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    async def instant(_seconds, *args, **kwargs):
        return None

    monkeypatch.setattr(asyncio, "sleep", instant)


def _setup(devices, data):
    alpaca = FakeAlpaca()
    coordinator = make_coordinator(alpaca, devices)
    coordinator.data = data
    hass = coordinator.hass
    hass.data[DOMAIN] = {"entry": coordinator}
    bridge._register_services(hass)
    return alpaca, hass, coordinator


def _call(hass, name, **data):
    handler, schema = hass.services.registered[(DOMAIN, name)]
    return run(handler(types.SimpleNamespace(data=schema(data))))


# ---- light: "false" is a dark frame ----------------------------------------------------------------------------
@pytest.mark.parametrize("value", ["false", "off", "no", "0", 0])
def test_a_dark_frame_given_as_text_stays_a_dark_frame(value):
    """vol.Coerce(bool) made bool("false") == True: a dark frame became a light frame."""
    alpaca, hass, _ = _setup([device("Camera")], {"camera_0": {}})
    _call(hass, "camera_start_exposure", duration=30, light=value)
    assert alpaca.last_put("startexposure")["Light"] == "False"


@pytest.mark.parametrize("value", ["true", "on", "yes", "1"])
def test_a_light_frame_given_as_text(value):
    alpaca, hass, _ = _setup([device("Camera")], {"camera_0": {}})
    _call(hass, "camera_start_exposure", duration=30, light=value)
    assert alpaca.last_put("startexposure")["Light"] == "True"


def test_a_light_value_that_is_no_boolean_is_refused():
    alpaca, hass, _ = _setup([device("Camera")], {"camera_0": {}})
    with pytest.raises(vol.Invalid):
        _call(hass, "camera_start_exposure", duration=30, light="maybe")
    assert alpaca.puts == []


# ---- device_id as a list (a call with target: device_id) --------------------------------------------------
def test_a_device_id_list_from_a_target_selects_the_device():
    devices = [device("Camera", 0), device("Camera", 1)]
    alpaca, hass, coordinator = _setup(devices, {"camera_0": {}, "camera_1": {}})
    hass.device_registry.add("second", [(DOMAIN, coordinator.device_uid(devices[1]))])

    _call(hass, "camera_start_exposure", duration=5, device_id=["second"])

    assert [(p[0], p[1]) for p in alpaca.puts] == [("camera", 1)]


def test_a_target_with_two_cameras_is_refused_and_exposes_none():
    devices = [device("Camera", 0), device("Camera", 1)]
    alpaca, hass, coordinator = _setup(devices, {"camera_0": {}, "camera_1": {}})
    hass.device_registry.add("first", [(DOMAIN, coordinator.device_uid(devices[0]))])
    hass.device_registry.add("second", [(DOMAIN, coordinator.device_uid(devices[1]))])

    with pytest.raises(ServiceValidationError, match="several"):
        _call(hass, "camera_start_exposure", duration=5, device_id=["first", "second"])
    assert alpaca.puts == []


def test_an_unknown_device_in_a_target_list_is_refused():
    devices = [device("Camera", 0)]
    alpaca, hass, coordinator = _setup(devices, {"camera_0": {}})
    hass.device_registry.add("first", [(DOMAIN, coordinator.device_uid(devices[0]))])

    with pytest.raises(ServiceValidationError, match="Unknown device"):
        _call(hass, "camera_start_exposure", duration=5, device_id=["first", "nope"])
    assert alpaca.puts == []


# ---- camera: a failed download keeps the last image ---------------------------------------------------------------
def test_a_failed_download_keeps_showing_the_last_image():
    pytest.importorskip("PIL")
    camera_mod = importlib.import_module("ascom_alpaca_bridge.camera")
    alpaca = FakeAlpaca()
    alpaca.image = image_bytes([i * 5000 for i in range(12)])
    dev = device("Camera")
    coordinator = make_coordinator(alpaca, [dev])
    coordinator.data = {"camera_0": {"camerastate": 0, "imageready": True, "lastexposurestarttime": "t1"}}
    camera = camera_mod.AlpacaCamera(coordinator, dev)
    first = run(camera.async_camera_image())
    assert first

    # a new exposure is ready, but its download fails (busy server, timeout)
    coordinator.data["camera_0"]["lastexposurestarttime"] = "t2"

    async def failed_download():
        return None

    camera._download = failed_download
    assert run(camera.async_camera_image()) == first


# ---- discovery: the socket is closed when the endpoint cannot be created --------------------------------------------
class FakeSocket:
    def __init__(self, *args):
        self.closed = False
        FakeSocket.last = self

    def setsockopt(self, *args):
        pass

    def setblocking(self, flag):
        pass

    def close(self):
        self.closed = True


def test_the_discovery_socket_is_closed_when_the_endpoint_fails(monkeypatch):
    # only the socket module of the discovery: asyncio itself needs real sockets
    real = discovery.socket
    monkeypatch.setattr(
        discovery,
        "socket",
        types.SimpleNamespace(
            socket=FakeSocket,
            AF_INET=real.AF_INET,
            SOCK_DGRAM=real.SOCK_DGRAM,
            SOL_SOCKET=real.SOL_SOCKET,
            SO_BROADCAST=real.SO_BROADCAST,
        ),
    )

    async def failing_endpoint(*args, **kwargs):
        raise OSError("no network")

    async def scenario():
        loop = asyncio.get_running_loop()
        monkeypatch.setattr(loop, "create_datagram_endpoint", failing_endpoint)
        return await discovery.async_discover_alpaca_servers(timeout=0)

    assert asyncio.run(scenario()) == []
    assert FakeSocket.last.closed
