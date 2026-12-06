"""manifest.json and hacs.json as hassfest and the Marketplace validation expect them, checked locally so that a
mistake shows up before CI runs (see docs/ha-integration-guidelines.md, sections 3 and 4)."""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFESTS = list((ROOT / "custom_components").glob("*/manifest.json"))


def _manifest() -> tuple[pathlib.Path, dict]:
    assert len(MANIFESTS) == 1, "one integration per repo"
    path = MANIFESTS[0]
    return path, json.loads(path.read_text(encoding="utf-8"))


def test_manifest_has_the_required_keys():
    path, manifest = _manifest()
    for key in ("domain", "name", "version", "documentation", "issue_tracker", "codeowners",
                "config_flow", "integration_type", "iot_class"):
        assert key in manifest, key
    assert manifest["domain"] == path.parent.name


def test_manifest_key_order_is_domain_name_then_alphabetical():
    _, manifest = _manifest()
    keys = list(manifest)
    assert keys[:2] == ["domain", "name"]
    assert keys[2:] == sorted(keys[2:])


def test_manifest_has_no_homeassistant_key():
    # hassfest rejects it in a custom integration; the minimum HA version lives in hacs.json.
    _, manifest = _manifest()
    assert "homeassistant" not in manifest


def test_manifest_version_is_semver():
    _, manifest = _manifest()
    assert re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"])


# Packages Home Assistant itself depends on: hassfest refuses them in the requirements of a custom integration.
HA_SHIPS = {"aiohttp", "jinja2", "pillow", "pyyaml", "requests", "voluptuous"}


def test_manifest_requirements_do_not_repeat_packages_home_assistant_ships():
    _, manifest = _manifest()
    for requirement in manifest.get("requirements", []):
        name = re.split(r"[<>=!~\[; ]", requirement, maxsplit=1)[0].strip().lower()
        assert name not in HA_SHIPS, requirement


def test_translations_have_no_placeholder_inside_single_quotes():
    # hassfest: "the string should not contain placeholders inside single quotes" (ICU message format).
    path, _ = _manifest()
    files = [path.parent / "strings.json", *(path.parent / "translations").glob("*.json")]
    for file in files:
        if file.exists():
            found = re.findall(r"'\{[^}]*\}'", file.read_text(encoding="utf-8"))
            assert not found, f"{file.name}: {found}"


def test_hacs_json_names_the_minimum_home_assistant_version():
    hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
    assert hacs["name"]
    assert re.fullmatch(r"\d{4}\.\d+\.\d+", hacs["homeassistant"])
