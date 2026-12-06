# ASCOM Alpaca Bridge

@docs/ha-integration-guidelines.md

## This project

- **Domain:** `ascom_alpaca_bridge` · `integration_type: hub` · `iot_class: local_polling`
- **Purpose:** Connects Home Assistant to ASCOM Alpaca servers (N.I.N.A., ASCOM Remote, simulators, …) and turns
  their devices (Telescope, Camera, Dome, Focuser, Rotator, CoverCalibrator, Switch, ObservingConditions,
  SafetyMonitor) into HA entities for monitoring and basic control.
- **Talks to:** the Alpaca REST API (`api/v1`, `management/v1`) over HTTP through `async_get_clientsession`;
  servers are found by Alpaca UDP discovery (`discovery.py`).
- **Platforms:** sensor, binary_sensor, switch, number, cover, button, select, camera (`PLATFORMS` in `const.py`).
- **Actions:** telescope, rotator, focuser, dome and camera commands in `services.yaml`
  (registered once in `async_setup` in `__init__.py`; they find the devices of the loaded entries).
- **Key files:** `coordinator.py` (polling, smart poll, commands), `base.py` (shared entity base), `identity.py`
  (unique IDs of devices), `camera.py` (ImageBytes, 16→8-bit stretch with Pillow; Home Assistant ships Pillow, so
  hassfest forbids listing it in `requirements`).
- **Minimum HA:** 2026.2.0 (`hacs.json`) · **Python:** 3.14
- **Status:** under development; the README warns that breaking changes are likely. Still ask before breaking
  `unique_id`s or config-entry data.

## Commands

```powershell
py -3.14 -m pytest                       # unit tests (stubs, no HA needed)
.\deploy.ps1 -DryRun                     # show the deploy, change nothing
.\deploy.ps1                             # deploy to the test HA and restart it (only when asked)
py -3.14 tests/live_check.py baseline    # live check against the test HA (read only; other modes change things)
```

`tests/live_check.py`, `tests/live_scenarios*.py` and `tests/stresstest.py` talk to the running test HA and Alpaca
simulators (URL and token from `deployconf.secrets`). Run them only when asked to.

## Deviations from the guidelines

- The translation key is not set per entity: `AlpacaEntity.translation_key` builds it from the unique ID
  (`<device type>_<suffix>`, e.g. `camera_ccdtemperature`). A new entity needs its name in `strings.json` /
  `translations/en.json` and its icon in `icons.json` under that key (`tests/test_modernization.py` checks it).
  Only the channels of an Alpaca Switch keep the device's own name (`_attr_name`).

## Open modernization

- [ ] GitHub releases (none yet; the author publishes them). Needed before any Marketplace distribution.
