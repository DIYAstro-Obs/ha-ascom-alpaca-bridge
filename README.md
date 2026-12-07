# ASCOM Alpaca Bridge for Home Assistant

Home Assistant integration for monitoring and basic control of astronomical equipment via the ASCOM Alpaca protocol.

![Alpaca Bridge Logo](custom_components/ascom_alpaca_bridge/brand/icon@2x.png)


> [!WARNING]
> **Under development.** This project is still under active development. Breaking changes are possible and even likely: configuration, entity names and IDs may change from one version to the next, and you may have to set things up again.

> [!IMPORTANT]
> This integration is primarily designed for **observatory monitoring**. While device control (Telescope, Camera, etc.) is implemented, these features should be considered **experimental**.
> 
> **Disclaimer:** This software is provided **"as-is"**. It has only been tested using **ASCOM Simulators**. Use it with real hardware at your own risk.

This project is not affiliated with or endorsed by the ASCOM Initiative.

## Core Functions

- **Monitoring:** Read status and telemetry from Telescope, Camera, Dome, Focuser, Rotator, Cover, ObservingConditions, and SafetyMonitor.
- **Camera Handling (Experimental):**
    - Uses Alpaca `ImageBytes` for data transfer.
    - Automatic 16-bit to 8-bit image stretching for dashboard previews.
    - **Caching:** Requests new images only when `ImageReady` is True.
    - **Retries:** Exponential backoff for `ImageBytes` HTTP requests.
- **Dynamic Updates:**
    - Real-time updates for numeric limits (Gain, Offset, Exposure).
    - Dynamic option lists for Filter Wheels and Readout Modes.
- **Custom Services (Experimental):**
    - `slew_to_coordinates`, `slew_to_alt_az`, `telescope_pulseguide`: Telescope.
    - `rotator_move`, `rotator_sync`, `focuser_move`: Rotator and focuser.
    - `dome_slew_az`, `dome_slew_alt`, `dome_sync_az`: Dome.
    - `camera_start_exposure`, `camera_set_roi`, `camera_pulseguide`: Camera.
    - With several devices of one type the service needs the optional `device_id` (also as `target: device_id:`, with exactly one device of the type); services refuse a device that does not support the function.
- **Reliability:**
    - Home Assistant retries the setup when the Alpaca server does not answer at startup.
    - A command that the device refuses is reported as an error in the Home Assistant UI.
    - Entities are unavailable while the server does not answer; an error or unknown shutter / cover status is shown as unknown, not as open.
    - The cover of a dome or flat panel has a position only at its ends: 100 when open, 0 when closed. While it moves, or when its status is an error or unknown, it has none (ASCOM reports no position).
    - Automatic `ClientTransactionID` reset at 2,000,000,000.

## Installation

<!-- ha-marketplace:exclude-start -->
The integration is installed manually. It is not offered in the Home Assistant Marketplace (the successor of HACS) for now.

1. Download this repository (**Code** -> **Download ZIP**) and unpack it.
2. Copy the `custom_components/ascom_alpaca_bridge` folder into the `custom_components` folder of your Home Assistant configuration (next to `configuration.yaml`; create `custom_components` if it does not exist).
3. Restart Home Assistant.

To update, replace the folder with the new version and restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Configuration

1. In Home Assistant: **Settings** -> **Devices & Services**.
2. **Add Integration** -> **ASCOM Alpaca Bridge**.
3. Enter the IP and Port (default: 11111) of the Alpaca server.

The address and the device list can be changed later with **Reconfigure** on the integration entry. A device taken out of the list is removed from Home Assistant with its entities. The polling interval (at least 5 seconds) and the maximum sensor age are options of the entry.

**Diagnostics** (the entry's menu, **Download diagnostics**) contain the settings, the devices and the values of the last poll. The address of the Alpaca server is replaced by `**REDACTED**`.

Since December 2026 the sky brightness of ObservingConditions reports in `lx` (before: `lux`) with the device class "illuminance", and the rain rate has the device class "precipitation intensity". If Home Assistant already has long-term statistics of the sky brightness, it reports the changed unit once under **Settings** -> **Repairs**.

The user interface is English only; the project does not provide translations. Entity names are relative to the device: Home Assistant shows the device name in front of them, and they follow when you rename the device. The camera and the cover of a dome or flat panel carry the name of their device.

<!-- ha-marketplace:exclude-start -->
## Development Deployment

For developers looking to quickly deploy changes to their Home Assistant instance, a `deploy.ps1` script is included. It copies the integration to `/config/custom_components/` via SCP and restarts Home Assistant Core.

**Setup:**
1. Copy the provided `deployconf` file to `deployconf.secrets` (ignored by git).
2. Set the SSH connection in `deployconf.secrets`:

| Key | Purpose |
|-----|---------|
| `SSH_URL` | Host or `host:port` of the SSH add-on (required, port defaults to 22) |
| `SSH_USER` | SSH user (default `root`) |
| `SSH_PW` | Optional SSH password. Stored in plain text, so use it only for test systems. Leave empty to be asked on every deploy. |

`HA_URL` and `HA_TOKEN` in the same file are used by the diagnostic script (see below), not by `deploy.ps1`.

**Running the Deployment:**
```powershell
.\deploy.ps1 -DryRun   # shows target, auth mode and steps without connecting
.\deploy.ps1
```

## Testing & Diagnostics

A robust diagnostic script is included in `tests/stresstest.py` to verify connectivity and measure real-world UI latency between Home Assistant and the Alpaca devices.

**Setup:**
The diagnostic tool uses the same `deployconf.secrets` file as the deployment script. Ensure your Long-Lived Access Token is configured correctly:
```env
HA_URL=http://<YOUR_HA_IP>:8123
HA_TOKEN=your_long_lived_token
```


**Running the Test:**
```powershell
# List all connected entities
python .\tests\stresstest.py --mode audit

# Monitor live state changes across the integration
python .\tests\stresstest.py --mode monitor

# Actively test round-trip latency by vigorously toggling all Switches, Sliders (Numbers), and Dropdowns (Selects)
python .\tests\stresstest.py --mode stress
```
<!-- ha-marketplace:exclude-end -->

---
*Note: This integration is intended for status monitoring and simple remote checks. For active imaging, EAA, or complex sequencing, professional software like N.I.N.A., SGP, or KStars is required.*
