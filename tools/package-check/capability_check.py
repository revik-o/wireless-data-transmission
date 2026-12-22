import argparse
import json
import sys
from pathlib import Path

from release_policy import read_release_policy_section

REMOTE_ACCESS_SWITCH = "dangerousRemoteDomainIpcAccess"
REMOTE_FIELD = "remote"
SCOPE_FIELDS = ("windows", "webviews")
PERMISSION_SCOPE_FIELDS = ("allow", "deny")
PERMISSION_SCOPE_VALUE_KEYS = ("path", "url", "cmd")
WILDCARD_CHARACTER = "*"
RECURSIVE_WILDCARD = "**"
CAPABILITY_SUFFIX = ".json"
ASSET_PROTOCOL_FIELD = "assetProtocol"
EXIT_CODE_SUCCESS = 0
EXIT_CODE_FAILURE = 1


class CapabilityCheckError(Exception):
    pass


def read_permission_policy() -> dict:
    return read_release_policy_section("permissions")


def contains_key(value: object, key: str) -> bool:
    if isinstance(value, dict):
        return key in value or any(contains_key(member, key) for member in value.values())
    if isinstance(value, list):
        return any(contains_key(member, key) for member in value)
    return False


def as_entries(value: object) -> list:
    if value is None:
        return []
    return [value] if isinstance(value, (str, dict)) else list(value)


def scope_values_with_wildcard(scope_entries: list) -> list[str]:
    values = []
    for entry in scope_entries:
        if isinstance(entry, dict):
            values.extend(
                entry[key] for key in PERMISSION_SCOPE_VALUE_KEYS if isinstance(entry.get(key), str) and WILDCARD_CHARACTER in entry[key]
            )
        elif isinstance(entry, str) and WILDCARD_CHARACTER in entry:
            values.append(entry)
    return values


def judge_permission(label: str, permission: object, permission_policy: dict) -> list[str]:
    identifier = permission.get("identifier") if isinstance(permission, dict) else permission
    if not isinstance(identifier, str):
        return [f"{label} has a permission that is neither a text nor an object with an identifier"]
    if identifier in permission_policy["forbidden"]:
        return [f"{label} grants the forbidden permission {identifier}"]
    failures = []
    if identifier not in permission_policy["allowed"]:
        failures.append(f"{label} grants the permission {identifier}, which the release policy does not allow")
    if isinstance(permission, dict):
        for field in PERMISSION_SCOPE_FIELDS:
            for value in scope_values_with_wildcard(as_entries(permission.get(field))):
                failures.append(f"{label} gives {identifier} a {field} scope with the wildcard {value}")
    return failures


def judge_capability(label: str, capability: dict, permission_policy: dict | None = None) -> list[str]:
    permission_policy = permission_policy or read_permission_policy()
    failures = []
    if capability.get(REMOTE_FIELD):
        failures.append(f"{label} grants access to remote URLs")
    for field in SCOPE_FIELDS:
        for entry in as_entries(capability.get(field)):
            if isinstance(entry, str) and WILDCARD_CHARACTER in entry:
                failures.append(f"{label} names the wildcard {field[:-1]} {entry}")
    if contains_key(capability, REMOTE_ACCESS_SWITCH):
        failures.append(f"{label} sets {REMOTE_ACCESS_SWITCH}")
    for permission in capability.get("permissions") or []:
        failures.extend(judge_permission(label, permission, permission_policy))
    return failures


def contains_recursive_wildcard(value: object) -> bool:
    if isinstance(value, str):
        return RECURSIVE_WILDCARD in value
    if isinstance(value, dict):
        return any(contains_recursive_wildcard(member) for member in value.values())
    if isinstance(value, list):
        return any(contains_recursive_wildcard(member) for member in value)
    return False


def judge_asset_protocol(security: dict) -> list[str]:
    asset_protocol = security.get(ASSET_PROTOCOL_FIELD) or {}
    failures = []
    if asset_protocol.get("enable"):
        failures.append(f"tauri.conf.json enables the {ASSET_PROTOCOL_FIELD}")
    if contains_recursive_wildcard(asset_protocol.get("scope")):
        failures.append(f"tauri.conf.json gives the {ASSET_PROTOCOL_FIELD} a scope with {RECURSIVE_WILDCARD}")
    return failures


def judge_security_configuration(configuration: dict, permission_policy: dict | None = None) -> list[str]:
    security = configuration.get("app", {}).get("security", {})
    failures = []
    if contains_key(security, REMOTE_ACCESS_SWITCH):
        failures.append(f"tauri.conf.json sets {REMOTE_ACCESS_SWITCH}")
    failures.extend(judge_asset_protocol(security))
    for position, entry in enumerate(as_entries(security.get("capabilities"))):
        if isinstance(entry, dict):
            label = f"tauri.conf.json:capabilities[{position}]:{entry.get('identifier', 'unnamed')}"
            failures.extend(judge_capability(label, entry, permission_policy))
    return failures


def read_json_object(path: Path) -> dict:
    parsed = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict):
        raise CapabilityCheckError(f"{path} does not hold a JSON object")
    return parsed


def read_capability_files(capabilities_directory: Path) -> dict[str, dict]:
    paths = sorted(path for path in capabilities_directory.rglob("*") if path.is_file())
    unreadable = [str(path.relative_to(capabilities_directory)) for path in paths if path.suffix != CAPABILITY_SUFFIX]
    if unreadable:
        raise CapabilityCheckError(f"{capabilities_directory} holds files that this check cannot read: {', '.join(unreadable)}")
    if not paths:
        raise CapabilityCheckError(f"{capabilities_directory} holds no capability file")
    return {str(path.relative_to(capabilities_directory)): read_json_object(path) for path in paths}


def read_generated_capabilities(generated_path: Path) -> dict[str, dict]:
    generated = read_json_object(generated_path)
    return {f"{generated_path.name}:{identifier}": capability for identifier, capability in generated.items() if isinstance(capability, dict)}


def collect_failures(capabilities_directory: Path, generated_path: Path | None, configuration_path: Path | None, permission_policy: dict | None = None) -> list[str]:
    permission_policy = permission_policy or read_permission_policy()
    capabilities = read_capability_files(capabilities_directory)
    if generated_path is not None:
        capabilities.update(read_generated_capabilities(generated_path))
    failures = []
    for label, capability in capabilities.items():
        failures.extend(judge_capability(label, capability, permission_policy))
    if configuration_path is not None:
        failures.extend(judge_security_configuration(read_json_object(configuration_path), permission_policy))
    return failures


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check that the Tauri capabilities grant only the permissions on the release policy, no remote URL access and no wildcard window (D-57).")
    parser.add_argument("--capabilities-directory", type=Path, required=True)
    parser.add_argument("--generated-capabilities", type=Path)
    parser.add_argument("--configuration", type=Path)
    return parser.parse_args(arguments)


def main(arguments: list[str]) -> int:
    parsed = parse_arguments(arguments)
    try:
        failures = collect_failures(parsed.capabilities_directory, parsed.generated_capabilities, parsed.configuration)
    except (OSError, ValueError, CapabilityCheckError) as failure:
        print(f"capability check failed: {failure}", file=sys.stderr)
        return EXIT_CODE_FAILURE
    for failure in failures:
        print(f"capability check failed: {failure}", file=sys.stderr)
    if not failures:
        print("capability check passed")
    return EXIT_CODE_FAILURE if failures else EXIT_CODE_SUCCESS


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
