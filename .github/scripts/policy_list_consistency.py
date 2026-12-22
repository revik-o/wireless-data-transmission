import json
import re
import tomllib
from collections import Counter
from pathlib import Path

CARGO_DENY_PATH = Path("desktop/deny.toml")
NPM_LICENSE_POLICY_PATH = Path("desktop/frontend/license-policy.json")
GRADLE_SHIPPED_LICENSES_PATH = Path("android/config/licenses/shipped-licenses.json")
GRADLE_BUILD_AND_TEST_LICENSES_PATH = Path("android/config/licenses/build-and-test-licenses.json")
CAPABILITIES_DIRECTORY = Path("desktop/src-tauri/capabilities")
RELEASE_POLICY_PATH = Path("tools/package-check/release-policy.json")
IPC_COMMAND_NAMES_PATH = Path("desktop/crates/wdt-ipc-contract/src/ipc_command_names.rs")
TAURI_BUILD_SCRIPT_PATH = Path("desktop/src-tauri/build.rs")
EXCEPTIONS_PATH = Path(".github/scripts/policy_list_exceptions.json")

GRADLE_BUILD_AND_TEST_LIST = "gradle-build-and-test"
GRADLE_SHIPPED_LIST = "gradle-shipped"
HANDLER_LIST_NAME = "WITH_HANDLER"
HANDLER_LIST_REFERENCE = f"IpcCommandNames::{HANDLER_LIST_NAME}"
APPLICATION_PERMISSION_PREFIX = "allow-"
PLUGIN_PERMISSION_SEPARATOR = ":"

HANDLER_LIST_PATTERN = re.compile(rf"pub const {HANDLER_LIST_NAME}: [^=]+= &\[(?P<members>.*?)\];", re.DOTALL)
HANDLER_MEMBER_PATTERN = re.compile(r"Self::(?P<constant>[A-Z0-9_]+)")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def find_repeated(entries: list) -> set:
    return {entry for entry, count in Counter(entries).items() if count > 1}


def describe_entries(entries) -> str:
    return ", ".join(sorted(str(entry) for entry in entries))


def compare_lists(first_label: str, first_entries: list, second_label: str, second_entries: list) -> list[str]:
    differences = []
    for label, entries in ((first_label, first_entries), (second_label, second_entries)):
        repeated = find_repeated(entries)
        if repeated:
            differences.append(f"{label} holds an entry twice: {describe_entries(repeated)}")
    first_only = set(first_entries) - set(second_entries)
    second_only = set(second_entries) - set(first_entries)
    if first_only:
        differences.append(f"{first_label} holds entries that {second_label} lacks: {describe_entries(first_only)}")
    if second_only:
        differences.append(f"{second_label} holds entries that {first_label} lacks: {describe_entries(second_only)}")
    return differences


def read_cargo_deny_licenses(root: Path) -> list[str]:
    configuration = tomllib.loads((root / CARGO_DENY_PATH).read_text(encoding="utf-8"))
    return list(configuration["licenses"]["allow"])


def read_npm_license_policy(root: Path) -> tuple[list[str], list[str]]:
    policy = read_json(root / NPM_LICENSE_POLICY_PATH)
    return list(policy["shippedLicenses"]), list(policy["buildAndTestExtraLicenses"])


def read_gradle_licenses(path: Path) -> tuple[list[str], list[tuple[str, str]]]:
    plain_licenses = []
    named_modules = []
    for entry in read_json(path)["allowedLicenses"]:
        if "moduleName" in entry:
            named_modules.append((entry["moduleName"], entry["moduleLicense"]))
        else:
            plain_licenses.append(entry["moduleLicense"])
    return plain_licenses, named_modules


def read_license_exceptions(root: Path, list_name: str) -> list[tuple[str, str]]:
    return [
        (exception["moduleName"], exception["moduleLicense"])
        for exception in read_json(root / EXCEPTIONS_PATH)["licenseExceptions"]
        if exception["list"] == list_name
    ]


def collect_license_differences(root: Path) -> list[str]:
    cargo_licenses = read_cargo_deny_licenses(root)
    npm_shipped, npm_extra = read_npm_license_policy(root)
    gradle_shipped, gradle_shipped_modules = read_gradle_licenses(root / GRADLE_SHIPPED_LICENSES_PATH)
    gradle_build_and_test, gradle_build_and_test_modules = read_gradle_licenses(root / GRADLE_BUILD_AND_TEST_LICENSES_PATH)
    differences = []
    differences += compare_lists(str(CARGO_DENY_PATH), cargo_licenses, f"{NPM_LICENSE_POLICY_PATH} shippedLicenses", npm_shipped)
    differences += compare_lists(str(GRADLE_SHIPPED_LICENSES_PATH), gradle_shipped, f"{NPM_LICENSE_POLICY_PATH} shippedLicenses", npm_shipped)
    differences += compare_lists(
        str(GRADLE_BUILD_AND_TEST_LICENSES_PATH),
        gradle_build_and_test,
        f"{NPM_LICENSE_POLICY_PATH} shippedLicenses and buildAndTestExtraLicenses",
        npm_shipped + npm_extra,
    )
    differences += compare_lists(
        f"{GRADLE_SHIPPED_LICENSES_PATH} named modules",
        gradle_shipped_modules,
        f"{EXCEPTIONS_PATH} entries of {GRADLE_SHIPPED_LIST}",
        read_license_exceptions(root, GRADLE_SHIPPED_LIST),
    )
    differences += compare_lists(
        f"{GRADLE_BUILD_AND_TEST_LICENSES_PATH} named modules",
        gradle_build_and_test_modules,
        f"{EXCEPTIONS_PATH} entries of {GRADLE_BUILD_AND_TEST_LIST}",
        read_license_exceptions(root, GRADLE_BUILD_AND_TEST_LIST),
    )
    return differences


def read_capability_permissions(root: Path) -> list[str]:
    permissions = []
    for path in sorted((root / CAPABILITIES_DIRECTORY).glob("*.json")):
        permissions += read_json(path)["permissions"]
    return permissions


def read_handler_permissions(root: Path) -> list[str]:
    source = (root / IPC_COMMAND_NAMES_PATH).read_text(encoding="utf-8")
    members = HANDLER_LIST_PATTERN.search(source).group("members")
    permissions = []
    for member in HANDLER_MEMBER_PATTERN.finditer(members):
        command = re.search(rf"pub const {member.group('constant')}: [^=]+= \"(?P<command>[a-z0-9_]+)\";", source).group("command")
        permissions.append(APPLICATION_PERMISSION_PREFIX + command.replace("_", "-"))
    return permissions


def collect_permission_differences(root: Path) -> list[str]:
    capability_permissions = read_capability_permissions(root)
    release_policy = read_json(root / RELEASE_POLICY_PATH)["permissions"]
    differences = compare_lists(
        f"{CAPABILITIES_DIRECTORY} permissions", capability_permissions, f"{RELEASE_POLICY_PATH} allowed", release_policy["allowed"]
    )
    differences += compare_lists(
        f"{CAPABILITIES_DIRECTORY} application permissions",
        [permission for permission in capability_permissions if PLUGIN_PERMISSION_SEPARATOR not in permission],
        f"{IPC_COMMAND_NAMES_PATH} {HANDLER_LIST_NAME}",
        read_handler_permissions(root),
    )
    if HANDLER_LIST_REFERENCE not in (root / TAURI_BUILD_SCRIPT_PATH).read_text(encoding="utf-8"):
        differences.append(f"{TAURI_BUILD_SCRIPT_PATH} no longer generates the permissions from {HANDLER_LIST_REFERENCE}")
    forbidden_but_granted = set(release_policy["forbidden"]) & (set(release_policy["allowed"]) | set(capability_permissions))
    if forbidden_but_granted:
        differences.append(f"{RELEASE_POLICY_PATH} forbids permissions that are also allowed: {describe_entries(forbidden_but_granted)}")
    return differences


def collect_differences(root: Path) -> list[str]:
    return collect_license_differences(root) + collect_permission_differences(root)
