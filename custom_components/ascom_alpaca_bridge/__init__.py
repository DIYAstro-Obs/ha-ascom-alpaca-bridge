"""The Alpaca Bridge integration."""
import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import (
    DOMAIN, PLATFORMS, CONF_HOST, CONF_PORT, CONF_DEVICES, CONF_UID_HOST, DEFAULT_SCAN_INTERVAL, LOGGER,
    CONF_MAX_SENSOR_AGE, DEFAULT_MAX_SENSOR_AGE,
    SERVICE_SLEW_TO_COORDINATES, SERVICE_SLEW_TO_ALT_AZ, SERVICE_ROTATOR_MOVE, SERVICE_ROTATOR_SYNC,
    SERVICE_FOCUSER_MOVE, SERVICE_DOME_SLEW_AZ, SERVICE_DOME_SLEW_ALT, SERVICE_DOME_SYNC_AZ,
    SERVICE_CAMERA_START_EXPOSURE, SERVICE_CAMERA_PULSEGUIDE, SERVICE_CAMERA_SET_ROI,
    SERVICE_TELESCOPE_PULSEGUIDE,
)
from .coordinator import AlpacaBridgeConfigEntry, AlpacaDataUpdateCoordinator

CONF_SCAN_INTERVAL = "scan_interval"

# Set up from the UI only; async_setup exists for the actions
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# Every service takes an optional `device_id`: with one device of the type it is not needed, with several it
# says which one is meant. A call with `target: device_id: ...` sends a list, the field of the UI a string.
DEVICE_ID = {vol.Optional("device_id"): vol.All(cv.ensure_list, [cv.string])}

PULSEGUIDE_FIELDS = {
    vol.Required("direction"): vol.All(vol.Coerce(int), vol.Range(min=0, max=3)),
    vol.Required("duration"): vol.All(vol.Coerce(int), vol.Range(min=1, max=30000)),
}

# camera_set_roi: ASCOM has the subframe as four properties: (property, parameter name, service field)
ROI_PROPERTIES = (
    ("numx", "NumX", "num_x"),
    ("numy", "NumY", "num_y"),
    ("startx", "StartX", "start_x"),
    ("starty", "StartY", "start_y"),
)

SERVICE_NAMES = (
    SERVICE_SLEW_TO_COORDINATES, SERVICE_SLEW_TO_ALT_AZ, SERVICE_ROTATOR_MOVE, SERVICE_ROTATOR_SYNC,
    SERVICE_FOCUSER_MOVE, SERVICE_DOME_SLEW_AZ, SERVICE_DOME_SLEW_ALT, SERVICE_DOME_SYNC_AZ,
    SERVICE_CAMERA_START_EXPOSURE, SERVICE_CAMERA_PULSEGUIDE, SERVICE_CAMERA_SET_ROI,
    SERVICE_TELESCOPE_PULSEGUIDE,
)


# --- finding the device a service call is meant for --------------------------------------------------
def _loaded_coordinators(hass: HomeAssistant):
    """The coordinators of the entries that are set up."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            yield entry.runtime_data


def _devices_of_type(hass: HomeAssistant, dev_type: str):
    for coordinator in _loaded_coordinators(hass):
        for device in coordinator.devices:
            if device["DeviceType"].lower() == dev_type:
                yield coordinator, device


def _resolve_device(hass: HomeAssistant, call: ServiceCall, dev_type: str):
    """The (coordinator, device) a service call is for. Several candidates without device_id are an error:
    a slew or an exposure must not go to every mount or camera."""
    candidates = list(_devices_of_type(hass, dev_type))
    device_ids = call.data.get("device_id") or []
    if device_ids:
        uids = set()
        for device_id in device_ids:
            registered = dr.async_get(hass).async_get(device_id)
            if registered is None:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="unknown_device",
                    translation_placeholders={"device_id": device_id},
                )
            uids |= {identifier[1] for identifier in registered.identifiers if identifier[0] == DOMAIN}
        candidates = [(c, d) for c, d in candidates if c.device_uid(d) in uids]
        if not candidates:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="not_a_device_of_type",
                translation_placeholders={"device_type": dev_type},
            )
    if not candidates:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="no_device_of_type",
            translation_placeholders={"device_type": dev_type},
        )
    if len(candidates) > 1:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="several_devices",
            translation_placeholders={"device_type": dev_type},
        )
    return candidates[0]


def _register(hass, name, dev_type, fields, command, params, capability=None):
    """Register a service that sends one command to the device.

    `params` turns the call data into the Alpaca parameters; `capability` is the can... property the device
    has to report.
    """

    async def _handle(call: ServiceCall) -> None:
        coordinator, device = _resolve_device(hass, call, dev_type)
        number = device["DeviceNumber"]
        caps = (coordinator.data or {}).get(f"{dev_type}_{number}", {}).get("capabilities", {})
        if capability and not caps.get(capability):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="not_supported",
                translation_placeholders={"device_type": dev_type, "action": name, "capability": capability},
            )
        if name in (SERVICE_SLEW_TO_COORDINATES, SERVICE_SLEW_TO_ALT_AZ):
            await coordinator.prepare_slew(dev_type, number, altaz=name == SERVICE_SLEW_TO_ALT_AZ)
        LOGGER.debug("Service %s: %s", name, call.data)
        await coordinator.send_command(dev_type, number, command, params(call.data))
        await coordinator.async_refresh()

    hass.services.async_register(DOMAIN, name, _handle, schema=vol.Schema({**DEVICE_ID, **fields}))


def _register_services(hass: HomeAssistant) -> None:
    _register(
        hass, SERVICE_SLEW_TO_COORDINATES, "telescope",
        {
            vol.Required("ra"): vol.All(vol.Coerce(float), vol.Range(min=0, max=24)),
            vol.Required("dec"): vol.All(vol.Coerce(float), vol.Range(min=-90, max=90)),
        },
        "slewtocoordinatesasync",
        lambda d: {"RightAscension": str(d["ra"]), "Declination": str(d["dec"])},
        capability="canslewasync",
    )
    _register(
        hass, SERVICE_SLEW_TO_ALT_AZ, "telescope",
        {
            vol.Required("alt"): vol.All(vol.Coerce(float), vol.Range(min=0, max=90)),
            vol.Required("az"): vol.All(vol.Coerce(float), vol.Range(min=0, max=360)),
        },
        "slewtoaltazasync",
        lambda d: {"Altitude": str(d["alt"]), "Azimuth": str(d["az"])},
        capability="canslewaltazasync",
    )
    _register(
        hass, SERVICE_TELESCOPE_PULSEGUIDE, "telescope", PULSEGUIDE_FIELDS, "pulseguide",
        lambda d: {"Direction": str(d["direction"]), "Duration": str(d["duration"])},
        capability="canpulseguide",
    )
    _register(
        hass, SERVICE_ROTATOR_MOVE, "rotator", {vol.Required("position"): vol.Coerce(float)}, "move",
        lambda d: {"Position": str(d["position"])},
    )
    _register(
        hass, SERVICE_ROTATOR_SYNC, "rotator",
        {vol.Required("position"): vol.All(vol.Coerce(float), vol.Range(min=0, max=360))}, "sync",
        lambda d: {"Position": str(d["position"])},
    )
    _register(
        hass, SERVICE_FOCUSER_MOVE, "focuser", {vol.Required("position"): vol.Coerce(int)}, "move",
        lambda d: {"Position": str(int(d["position"]))},
    )
    _register(
        hass, SERVICE_DOME_SLEW_AZ, "dome",
        {vol.Required("azimuth"): vol.All(vol.Coerce(float), vol.Range(min=0, max=360))}, "slewtoazimuth",
        lambda d: {"Azimuth": str(d["azimuth"])},
        capability="cansetazimuth",
    )
    _register(
        hass, SERVICE_DOME_SLEW_ALT, "dome",
        {vol.Required("altitude"): vol.All(vol.Coerce(float), vol.Range(min=0, max=90))}, "slewtoaltitude",
        lambda d: {"Altitude": str(d["altitude"])},
        capability="cansetaltitude",
    )
    _register(
        hass, SERVICE_DOME_SYNC_AZ, "dome",
        {vol.Required("azimuth"): vol.All(vol.Coerce(float), vol.Range(min=0, max=360))}, "synctoazimuth",
        lambda d: {"Azimuth": str(d["azimuth"])},
        capability="cansyncazimuth",
    )
    _register(
        hass, SERVICE_CAMERA_START_EXPOSURE, "camera",
        {
            vol.Required("duration"): vol.All(vol.Coerce(float), vol.Range(min=0.0)),
            # cv.boolean, not vol.Coerce(bool): bool("false") is True, a dark frame would become a light frame
            vol.Optional("light", default=True): cv.boolean,
        },
        "startexposure",
        lambda d: {"Duration": str(d["duration"]), "Light": str(d["light"])},
    )
    _register(
        hass, SERVICE_CAMERA_PULSEGUIDE, "camera", PULSEGUIDE_FIELDS, "pulseguide",
        lambda d: {"Direction": str(d["direction"]), "Duration": str(d["duration"])},
        capability="canpulseguide",
    )

    async def _handle_camera_set_roi(call: ServiceCall) -> None:
        """The four subframe values are sent one after the other (ASCOM has no single call for them)."""
        coordinator, device = _resolve_device(hass, call, "camera")
        for prop, param, field in ROI_PROPERTIES:
            await coordinator.send_command("camera", device["DeviceNumber"], prop, {param: str(call.data[field])})
        await coordinator.async_refresh()

    hass.services.async_register(
        DOMAIN, SERVICE_CAMERA_SET_ROI, _handle_camera_set_roi,
        schema=vol.Schema({
            **DEVICE_ID,
            vol.Required("start_x"): vol.All(vol.Coerce(int), vol.Range(min=0)),
            vol.Required("start_y"): vol.All(vol.Coerce(int), vol.Range(min=0)),
            vol.Required("num_x"): vol.All(vol.Coerce(int), vol.Range(min=1)),
            vol.Required("num_y"): vol.All(vol.Coerce(int), vol.Range(min=1)),
        }),
    )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions once; they find the devices of all loaded entries when they are called."""
    _register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: AlpacaBridgeConfigEntry) -> bool:
    """Set up Alpaca Bridge from a config entry."""
    host = entry.data[CONF_HOST]
    port = entry.data[CONF_PORT]
    devices = entry.data.get(CONF_DEVICES, [])
    scan_interval = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    max_sensor_age = entry.options.get(CONF_MAX_SENSOR_AGE, DEFAULT_MAX_SENSOR_AGE)

    coordinator = AlpacaDataUpdateCoordinator(
        hass, host, port, devices, scan_interval, max_sensor_age, uid_host=entry.data.get(CONF_UID_HOST)
    )

    # raises ConfigEntryNotReady when the server does not answer: Home Assistant retries the setup
    await coordinator.async_config_entry_first_refresh()

    # what the coordinator was built from: the update listener reloads the entry when it changes (reconfigure)
    coordinator.entry_data = dict(entry.data)

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # After the platforms: every device of the current list has its entities by now
    _remove_stale_devices(hass, entry, coordinator)

    # Listen for options updates (e.g. polling interval change)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    return True


def _current_device_uids(coordinator: AlpacaDataUpdateCoordinator) -> set[str]:
    return {coordinator.device_uid(device) for device in coordinator.devices}


def _is_stale(device_entry: dr.DeviceEntry, current: set[str]) -> bool:
    """A device of this integration whose Alpaca device is no longer in the entry's device list."""
    uids = {identifier[1] for identifier in device_entry.identifiers if identifier[0] == DOMAIN}
    return bool(uids) and not uids & current


def _remove_stale_devices(
    hass: HomeAssistant, entry: AlpacaBridgeConfigEntry, coordinator: AlpacaDataUpdateCoordinator
) -> None:
    """Remove the devices a reconfigure took out of the device list: they would stay without entities."""
    registry = dr.async_get(hass)
    current = _current_device_uids(coordinator)
    for device_entry in dr.async_entries_for_config_entry(registry, entry.entry_id):
        if _is_stale(device_entry, current):
            LOGGER.debug("Removing device %s, it is no longer in the device list", device_entry.id)
            registry.async_remove_device(device_entry.id)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: AlpacaBridgeConfigEntry, device_entry: dr.DeviceEntry
) -> bool:
    """Allow deleting a device in the UI only when it is no longer in the entry's device list."""
    return _is_stale(device_entry, _current_device_uids(entry.runtime_data))


async def _async_update_listener(hass: HomeAssistant, entry: AlpacaBridgeConfigEntry) -> None:
    """Handle an update of the entry: a new server or device list (reconfigure) reloads it, options apply at once."""
    coordinator = entry.runtime_data
    if dict(entry.data) != coordinator.entry_data:
        LOGGER.debug("Server address or device list changed, reloading")
        await hass.config_entries.async_reload(entry.entry_id)
        return
    new_interval = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    LOGGER.debug("Updating scan interval to %s seconds", new_interval)
    coordinator.set_scan_interval(new_interval)
    coordinator.max_sensor_age = entry.options.get(CONF_MAX_SENSOR_AGE, DEFAULT_MAX_SENSOR_AGE)


async def async_unload_entry(hass: HomeAssistant, entry: AlpacaBridgeConfigEntry) -> bool:
    """Unload a config entry. The actions stay: without a loaded entry they answer that no device is configured."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        entry.runtime_data.cancel_smart_poll()
    return unload_ok
