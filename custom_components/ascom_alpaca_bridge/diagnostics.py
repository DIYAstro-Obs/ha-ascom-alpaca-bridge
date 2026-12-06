"""Diagnostics for Alpaca Bridge (Settings -> Devices & services -> ... -> Download diagnostics)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import CONF_HOST, CONF_UID_HOST
from .coordinator import AlpacaBridgeConfigEntry, AlpacaDataUpdateCoordinator
from .identity import fallback_uid

# The address of the server is in the user's network: a download may end up in a public issue
TO_REDACT = {CONF_HOST, CONF_UID_HOST}


def _unique_id(coordinator: AlpacaDataUpdateCoordinator, device: dict) -> str:
    """The unique ID of the device, unless it is built from the server address."""
    uid = coordinator.device_uid(device)
    if uid == fallback_uid(device, coordinator.uid_host):
        return "**REDACTED** (built from the server address)"
    return uid


def _plain(value: Any) -> Any:
    """The value as JSON can hold it (the polled data is numbers, strings, lists and dicts)."""
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_plain(item) for item in value]
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return repr(value)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: AlpacaBridgeConfigEntry
) -> dict[str, Any]:
    """The entry, the devices and what the last poll returned."""
    coordinator = entry.runtime_data
    return {
        "data": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "update_interval": coordinator.update_interval.total_seconds() if coordinator.update_interval else None,
            "max_sensor_age": coordinator.max_sensor_age,
        },
        "devices": [
            {
                "device_type": device.get("DeviceType"),
                "device_number": device.get("DeviceNumber"),
                "device_name": device.get("DeviceName"),
                "unique_id": _unique_id(coordinator, device),
            }
            for device in coordinator.devices
        ],
        "data_of_last_poll": _plain(coordinator.data or {}),
    }
