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
  (registered in `__init__.py`).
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

- Runtime data is in `hass.data[DOMAIN][entry.entry_id]` (the coordinator), not in `entry.runtime_data`.
- Entities set `_attr_name` from the device name instead of `has_entity_name` + `translation_key`.
- Actions are registered in `async_setup_entry`, not in `async_setup`.

## Open modernization

- [ ] GitHub releases (none yet; the author publishes them). Needed before any Marketplace distribution.
- [ ] Check the first runs of `.github/workflows/hassfest.yaml` and `validate.yaml` (hacs/action) on GitHub and
      fix what they report. `tests/test_manifest.py` covers the manifest rules locally.
- [ ] Move to `entry.runtime_data`.
- [ ] Entity names via `has_entity_name` + `translation_key` (changes entity IDs: plan with the author first).
- [ ] Register actions once in `async_setup`.
- [ ] Add `diagnostics.py`.
