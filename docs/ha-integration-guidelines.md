# Guidelines for DIYAstro-Obs Home Assistant integrations

> Shared file. It is identical in every integration repo of DIYAstro-Obs: change it in one repo, then copy it
> to the others. Nothing project-specific goes here; that belongs in the repo's `CLAUDE.md`.
> As of 2026-12-06 · Home Assistant 2026.12 · prepared for the Home Assistant Marketplace, not distributed there

## 1. Background

- **Distribution decision (2026-12-06):** the integrations are **not** distributed through the Home Assistant
  Marketplace for now, but every repo is kept ready for it: valid `manifest.json` and `hacs.json`, `brand/`, complete
  `translations/en.json`, releases, and CI that passes hassfest and `hacs/action`. Do not submit a repo to the
  catalog (`hacs/default`), add Marketplace install links or announce a Marketplace installation unless the author
  decides to distribute.
- The **Marketplace** is built into HA since 2026.11 and replaces the HACS integration. It keeps the HACS catalog,
  the `hacs.json` format and `hacs/action`. Text for users says "Marketplace", not "HACS".
- The HACS integration is blocked on HA 2026.11 and later. Code never reads `hass.data["hacs"]`, `hacs.*` files in
  `.storage` or `hacs_dispatch_*` signals.
- The minimum HA version is `homeassistant` in `hacs.json`. Use a newer HA API only after raising that minimum.

## 2. Repository layout

```
<repo>/
├── custom_components/<domain>/
│   ├── __init__.py, const.py, config_flow.py, coordinator.py, <platform>.py
│   ├── manifest.json
│   ├── services.yaml           # only when the integration registers actions
│   ├── strings.json            # if present: identical to translations/en.json
│   ├── brand/icon.png, brand/icon@2x.png
│   └── translations/en.json    # complete
├── tests/                      # unit tests: pytest with tests/ha_stubs.py, no HA install needed
├── docs/ha-integration-guidelines.md
├── deploy.ps1, deployconf      # deploy to the test HA; values in deployconf.secrets (never in git)
├── hacs.json, README.md, LICENSE, CLAUDE.md
```

- One integration per repo. Everything it needs at runtime lives in `custom_components/<domain>/`: the Marketplace
  installs only that folder.
- Custom integrations are not translated on Lokalise: HA reads `translations/*.json`. When you change `strings.json`,
  make the same change in `translations/en.json` (the two files stay identical). Placeholders are never put in
  single quotes (`'{name}'`): hassfest refuses that; use double quotes or none.
- Constants (`DOMAIN`, `CONF_*`, `PLATFORMS`, defaults) live in `const.py`.

## 3. `manifest.json`

- Required: `domain`, `name`, `version`, `documentation`, `issue_tracker`, `codeowners`; plus `config_flow: true`,
  `integration_type` and `iot_class`.
- `domain` never changes once published.
- `version` is SemVer (`0.30.0`). The Marketplace refuses an install without a valid version.
- `requirements` lists only packages HA does not already ship (hassfest refuses e.g. `Pillow`, `aiohttp`), with a
  minimum or pinned version.
- Key order as hassfest expects it: `domain`, `name`, then the rest alphabetically.
- If a version constant is duplicated in code (e.g. `SERVER_VERSION`, `SAFETY_DRIVER_VERSION`), bump it together
  with `manifest.json`.

## 4. `hacs.json`

- Keys in use: `name` (required), `render_readme`, `hacs`, `homeassistant` (minimum HA version, e.g. `"2026.2.0"`).
- Further keys only when needed: `zip_release` + `filename`, `persistent_directory`, `hide_default_branch`.

## 5. Versions and releases

- A release is: bump `version` in `manifest.json` (and any version constant), commit as
  `chore: version X.Y.Z`, then publish a **GitHub release** whose tag matches the version.
- The Marketplace reads only published releases; a bare git tag is not enough. Without any release users get the
  latest commit of the default branch, shown by its hash.
- Test versions are published as GitHub **pre-releases**. Old releases are never deleted (users can roll back).
- Claude creates tags or releases only when asked to.

## 6. Code rules

Based on the Home Assistant Core `AGENTS.md` and the Integration Quality Scale.

**Setup and lifecycle**
- Setup only through a config flow; settings through an options flow. No YAML setup.
- The config flow tests the connection and prevents duplicates (`async_set_unique_id` +
  `_abort_if_unique_id_configured()`).
- Runtime data: target is `entry.runtime_data` (typed: `type MyConfigEntry = ConfigEntry[MyData]`). Existing code
  still uses `hass.data[DOMAIN][entry.entry_id]`; new code follows the pattern the repo uses until it is migrated.
  Keys in `hass.data` that other integrations read are an interface (see `CLAUDE.md`) and need extra care.
- `async_unload_entry` releases everything; listeners go through `entry.async_on_unload`.
- A change to the structure of config-entry data needs a migration (`async_migrate_entry`, `VERSION` /
  `MINOR_VERSION` in the config flow).

**Fetching data**
- Polling goes through a `DataUpdateCoordinator`; entities extend `CoordinatorEntity`.
- Everything is async. No blocking I/O in the event loop (no `requests`, no `time.sleep`, no synchronous file reads);
  where unavoidable use `hass.async_add_executor_job`.
- HTTP uses `async_get_clientsession(hass)`, never a separate `aiohttp.ClientSession`.
- Errors: `ConfigEntryNotReady` during setup, `ConfigEntryAuthFailed` for credentials, `UpdateFailed` in the
  coordinator, `HomeAssistantError` / `ServiceValidationError` in actions.

**Entities**
- Every entity has a stable `unique_id`. A published `unique_id` never changes: users would lose their entities and
  history.
- Naming with `_attr_has_entity_name = True`, `translation_key` and translations under
  `entity.<platform>.<key>.name`.
- Devices through `DeviceInfo` with stable `identifiers`.
- Use the fitting `device_class`, `state_class`, `native_unit_of_measurement` and constants from
  `homeassistant.const`.
- An unreachable device makes the entity `unavailable`, never a fake `0` or empty value.

**Actions (services)**
- Registered once in `async_setup`, not per config entry; described in `services.yaml` and translated.

**Style**
- Python 3.14 (the version HA uses). Full type hints, PEP 8, PEP 257, English code, comments and docs.
- Logging: `logging.getLogger(__name__)` or `__package__`, `%s` placeholders (no f-strings), no trailing period, never
  credentials or tokens.
- Comments explain *why*, not *what*.

**Diagnostics**
- `diagnostics.py` with `async_redact_data`: passwords, tokens, locations and e-mail addresses are always redacted.

## 7. Tests

- Unit tests run without a Home Assistant install: `tests/ha_stubs.py` replaces the HA modules the integration
  imports, `tests/conftest.py` loads it. Command: `py -3.14 -m pytest` in the repo root.
- When the code uses an HA API the stubs do not cover yet, extend `ha_stubs.py` so that it behaves like the real class
  where the tests depend on it.
- Cover at least: config and options flow (including errors and aborts), setup and unload, coordinator errors, and
  every bug fix with a test that fails without the fix.
- No real network access in unit tests. Scripts that talk to a running HA (names not starting with `test_`) are
  run only when asked to.
- Run the tests after every code change and before every commit that changes code.

## 8. Deployment to the test system

- `deploy.ps1` copies `custom_components/<domain>` to the test HA through SSH and restarts HA Core.
  `.\deploy.ps1 -DryRun` shows what it would do.
- Values come from `deployconf.secrets` (template: `deployconf`). Never read out, print, commit or copy that file.
- Deploy only when asked to: it restarts Home Assistant.

## 9. CI (GitHub Actions)

- `.github/workflows/validate.yaml`: `uses: "hacs/action@main"` with `category: "integration"`, without `ignore`, so
  the repo stays ready for the catalog.
- `.github/workflows/hassfest.yaml`: `actions/checkout@v7`, then `uses: "home-assistant/actions/hassfest@master"`.
- Optional: a workflow that runs `pytest`.

## 10. README

- Describes features, installation, configuration, entities and actions, and known limits.
- Installation describes what is offered today (manual installation). No HACS instructions: HACS is blocked on HA
  2026.11 and later. A Marketplace section and the My link `marketplace_repository` (`owner`, `repository`,
  `category`) are added only once the author decides to distribute.
- GitHub-only sections (manual installation, development) are wrapped in
  `<!-- ha-marketplace:exclude-start -->` … `<!-- ha-marketplace:exclude-end -->`, so the README is ready for the
  Marketplace view; on GitHub the markers are invisible.

## 11. Working rules for AI assistants

- Read `CLAUDE.md` and the files concerned before changing code; follow the conventions already in the repo.
- Ask the author before any change that breaks existing installations: `domain`, `unique_id`, config-entry data,
  removing entities, or a `hass.data` interface another integration reads. Once agreed, it needs a migration and a
  note in the release notes.
- Ask before adding dependencies.
- After a change, run the tests; if that was not possible, say so explicitly.
- Commit messages: Conventional Commits in English (`feat:`, `fix:`, `test:`, `docs:`, `chore:`), one topic per
  commit.
- Do not commit, push, deploy or release without being asked to.
- Contributions to Home Assistant's own repositories (Core, brands, default catalog) follow the
  [Open Home Foundation AI Policy](https://contributors.home-assistant.io/start/ai-policy/): no autonomous PRs or
  issues, and the author must understand and be able to explain every change.

## Sources

- Marketplace: https://contributors.home-assistant.io/marketplace/
- Publishing an integration: https://contributors.home-assistant.io/marketplace/guides/integrations/
- Repository structure: https://contributors.home-assistant.io/marketplace/reference/repository-structure/
- hacs.json: https://contributors.home-assistant.io/marketplace/reference/hacs-json/
- Validation: https://contributors.home-assistant.io/marketplace/reference/validation/
- Releases: https://contributors.home-assistant.io/marketplace/guides/releases/
- Integration Quality Scale: https://developers.home-assistant.io/docs/core/integration-quality-scale/
- Home Assistant Core AGENTS.md: https://github.com/home-assistant/core/blob/dev/AGENTS.md
