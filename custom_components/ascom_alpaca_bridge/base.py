"""Base entity for Alpaca Bridge."""
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import DeviceInfo

from .coordinator import AlpacaDataUpdateCoordinator
from .const import DOMAIN


class AlpacaEntity(CoordinatorEntity):
    """Base class for Alpaca entities.

    The name is relative to the device (Home Assistant puts the device name in front). It comes from the
    translations: the key is `<device type>_<what the unique ID adds to the device's>`, for example
    `camera_ccdtemperature` (strings.json, icons.json). An entity whose name comes from the device (the
    channels of an Alpaca Switch) sets `_attr_name` instead; the main entity of a device sets it to None.
    """

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: AlpacaDataUpdateCoordinator,
        device: dict,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.device = device
        self.dev_type = device["DeviceType"]
        self.dev_num = device["DeviceNumber"]
        self.dev_key = f"{self.dev_type.lower()}_{self.dev_num}"
        
        # The Alpaca UniqueId can be missing, generic or shared by several devices: the coordinator decides
        uid = coordinator.device_uid(device)

        self._device_uid = uid
        self._attr_unique_id = uid
        
        # Attempt to get a friendly name
        name = device.get("DeviceName")
        if not name:
             name = f"Alpaca {self.dev_type} {self.dev_num}"
             
        self._device_name = name
        self._server_name = device.get("ServerName", "Alpaca Server")

    @property
    def translation_key(self) -> str | None:
        """The key of the name and icon in strings.json / icons.json (None when the name is set directly)."""
        if hasattr(self, "_attr_name"):
            return None
        unique_id = self._attr_unique_id or ""
        prefix = f"{self._device_uid}_"
        if not unique_id.startswith(prefix):
            return None
        return f"{self.dev_type.lower()}_{unique_id[len(prefix):]}"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device registry information for this entity."""
        data = self.coordinator.data.get(self.dev_key, {})
        version = data.get("driverversion")
        
        sw_version = self._server_name
        if version and version != "Unknown":
            sw_version = f"{self._server_name} (Driver v{version})"

        return DeviceInfo(
            identifiers={(DOMAIN, self._device_uid)},
            name=self._device_name,
            manufacturer="ASCOM Alpaca",
            model=self.dev_type,
            sw_version=sw_version,
            configuration_url=f"http://{self.coordinator.host}:{self.coordinator.port}"
        )
