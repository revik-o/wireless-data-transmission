import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import policy_list_consistency as consistency

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
COPIED_PATHS = (
    consistency.CARGO_DENY_PATH,
    consistency.NPM_LICENSE_POLICY_PATH,
    consistency.GRADLE_SHIPPED_LICENSES_PATH,
    consistency.GRADLE_BUILD_AND_TEST_LICENSES_PATH,
    consistency.RELEASE_POLICY_PATH,
    consistency.IPC_COMMAND_NAMES_PATH,
    consistency.TAURI_BUILD_SCRIPT_PATH,
    consistency.EXCEPTIONS_PATH,
)
FORBIDDEN_LICENSE = "GPL-3.0-only"
EXTRA_PERMISSION = "core:window:allow-set-focus"


def replace_text(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{old!r} must occur exactly once in {path}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def edit_json(path: Path, edit) -> None:
    document = json.loads(path.read_text(encoding="utf-8"))
    edit(document)
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


def remove_value(values: list, value) -> None:
    values.remove(value)


def remove_plain_license(document: dict, license_name: str) -> None:
    document["allowedLicenses"].remove({"moduleLicense": license_name})


def add_plain_license(document: dict, license_name: str) -> None:
    document["allowedLicenses"].append({"moduleLicense": license_name})


def copy_sources(destination: Path) -> None:
    for relative_path in COPIED_PATHS:
        (destination / relative_path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPOSITORY_ROOT / relative_path, destination / relative_path)
    capabilities_directory = destination / consistency.CAPABILITIES_DIRECTORY
    capabilities_directory.mkdir(parents=True, exist_ok=True)
    for capability_path in (REPOSITORY_ROOT / consistency.CAPABILITIES_DIRECTORY).glob("*.json"):
        shutil.copy2(capability_path, capabilities_directory / capability_path.name)


def first_capability_path(root: Path) -> Path:
    return sorted((root / consistency.CAPABILITIES_DIRECTORY).glob("*.json"))[0]


MUTATIONS = {
    "removing a license from deny.toml": lambda root: replace_text(root / consistency.CARGO_DENY_PATH, '    "ISC",\n', ""),
    "adding a license to deny.toml": lambda root: replace_text(
        root / consistency.CARGO_DENY_PATH, "allow = [\n    \"Apache-2.0\",", f'allow = [\n    "{FORBIDDEN_LICENSE}",\n    "Apache-2.0",'
    ),
    "removing a shipped license from the npm policy": lambda root: edit_json(
        root / consistency.NPM_LICENSE_POLICY_PATH, lambda document: remove_value(document["shippedLicenses"], "MIT")
    ),
    "adding a shipped license to the npm policy": lambda root: edit_json(
        root / consistency.NPM_LICENSE_POLICY_PATH, lambda document: document["shippedLicenses"].append(FORBIDDEN_LICENSE)
    ),
    "removing a build and test license from the npm policy": lambda root: edit_json(
        root / consistency.NPM_LICENSE_POLICY_PATH, lambda document: remove_value(document["buildAndTestExtraLicenses"], "EPL-2.0")
    ),
    "adding a build and test license to the npm policy": lambda root: edit_json(
        root / consistency.NPM_LICENSE_POLICY_PATH, lambda document: document["buildAndTestExtraLicenses"].append(FORBIDDEN_LICENSE)
    ),
    "removing a license from the Gradle shipped list": lambda root: edit_json(
        root / consistency.GRADLE_SHIPPED_LICENSES_PATH, lambda document: remove_plain_license(document, "Zlib")
    ),
    "adding a license to the Gradle shipped list": lambda root: edit_json(
        root / consistency.GRADLE_SHIPPED_LICENSES_PATH, lambda document: add_plain_license(document, FORBIDDEN_LICENSE)
    ),
    "removing a license from the Gradle build and test list": lambda root: edit_json(
        root / consistency.GRADLE_BUILD_AND_TEST_LICENSES_PATH, lambda document: remove_plain_license(document, "BlueOak-1.0.0")
    ),
    "adding a license to the Gradle build and test list": lambda root: edit_json(
        root / consistency.GRADLE_BUILD_AND_TEST_LICENSES_PATH, lambda document: add_plain_license(document, FORBIDDEN_LICENSE)
    ),
    "removing a named module from the Gradle build and test list": lambda root: edit_json(
        root / consistency.GRADLE_BUILD_AND_TEST_LICENSES_PATH,
        lambda document: document["allowedLicenses"].remove({"moduleName": "oro:oro", "moduleLicense": "Apache-1.1"}),
    ),
    "adding a named module to the Gradle build and test list": lambda root: edit_json(
        root / consistency.GRADLE_BUILD_AND_TEST_LICENSES_PATH,
        lambda document: document["allowedLicenses"].append({"moduleName": "example:module", "moduleLicense": FORBIDDEN_LICENSE}),
    ),
    "removing an entry from the exception table": lambda root: edit_json(
        root / consistency.EXCEPTIONS_PATH, lambda document: document["licenseExceptions"].pop()
    ),
    "removing a permission from the capability file": lambda root: edit_json(
        first_capability_path(root), lambda document: remove_value(document["permissions"], "core:event:allow-listen")
    ),
    "adding a permission to the capability file": lambda root: edit_json(
        first_capability_path(root), lambda document: document["permissions"].append(EXTRA_PERMISSION)
    ),
    "removing a permission from the release policy": lambda root: edit_json(
        root / consistency.RELEASE_POLICY_PATH, lambda document: remove_value(document["permissions"]["allowed"], "allow-get-backend-readiness")
    ),
    "adding a permission to the release policy": lambda root: edit_json(
        root / consistency.RELEASE_POLICY_PATH, lambda document: document["permissions"]["allowed"].append(EXTRA_PERMISSION)
    ),
    "removing a command from the handler list": lambda root: replace_text(
        root / consistency.IPC_COMMAND_NAMES_PATH, "        Self::WATCH_TRANSFER_PROGRESS,\n", ""
    ),
    "adding a command to the handler list": lambda root: replace_text(
        root / consistency.IPC_COMMAND_NAMES_PATH, "        Self::REPORT_FRONTEND_STARTUP_FAILURE,\n    ];", "        Self::REPORT_FRONTEND_STARTUP_FAILURE,\n        Self::SEND_FILES,\n    ];"
    ),
    "generating the permissions from another list": lambda root: replace_text(
        root / consistency.TAURI_BUILD_SCRIPT_PATH, consistency.HANDLER_LIST_REFERENCE, "IpcCommandNames::ALL"
    ),
}


class CommittedListsAgreeTest(unittest.TestCase):
    def test_the_license_lists_of_cargo_npm_and_gradle_agree(self):
        self.assertEqual(consistency.collect_license_differences(REPOSITORY_ROOT), [])

    def test_the_capability_the_release_policy_and_the_command_list_agree(self):
        self.assertEqual(consistency.collect_permission_differences(REPOSITORY_ROOT), [])

    def test_every_exception_names_its_list_and_gives_a_reason(self):
        exceptions = json.loads((REPOSITORY_ROOT / consistency.EXCEPTIONS_PATH).read_text(encoding="utf-8"))["licenseExceptions"]
        names = [exception["name"] for exception in exceptions]

        self.assertEqual(len(names), len(set(names)))
        for exception in exceptions:
            self.assertIn(exception["list"], (consistency.GRADLE_SHIPPED_LIST, consistency.GRADLE_BUILD_AND_TEST_LIST))
            self.assertGreater(len(exception["reason"]), 40, exception["name"])

    def test_the_handler_list_yields_the_application_permissions_of_the_capability(self):
        handler_permissions = consistency.read_handler_permissions(REPOSITORY_ROOT)

        self.assertIn("allow-get-backend-readiness", handler_permissions)
        self.assertIn("allow-report-content-security-policy-violation", handler_permissions)
        self.assertNotIn("allow-send-files", handler_permissions)


class ChangedListIsReportedTest(unittest.TestCase):
    def test_every_single_change_to_one_list_is_reported(self):
        for description, mutate in MUTATIONS.items():
            with self.subTest(description), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                copy_sources(root)
                self.assertEqual(consistency.collect_differences(root), [])

                mutate(root)

                self.assertNotEqual(consistency.collect_differences(root), [])


class CompareListsTest(unittest.TestCase):
    def test_equal_lists_in_another_order_have_no_differences(self):
        self.assertEqual(consistency.compare_lists("first", ["a", "b"], "second", ["b", "a"]), [])

    def test_an_entry_missing_from_the_second_list_names_both_lists_and_the_entry(self):
        self.assertEqual(consistency.compare_lists("first", ["a", "b"], "second", ["a"]), ["first holds entries that second lacks: b"])

    def test_an_entry_missing_from_the_first_list_names_both_lists_and_the_entry(self):
        self.assertEqual(consistency.compare_lists("first", ["a"], "second", ["a", "b"]), ["second holds entries that first lacks: b"])

    def test_an_entry_listed_twice_is_reported(self):
        self.assertEqual(consistency.compare_lists("first", ["a", "a"], "second", ["a"]), ["first holds an entry twice: a"])


if __name__ == "__main__":
    unittest.main()
