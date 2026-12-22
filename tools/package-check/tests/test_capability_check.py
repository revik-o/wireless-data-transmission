import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from capability_check import CapabilityCheckError, collect_failures, judge_capability, judge_security_configuration, main

CLEAN_CAPABILITY = {"identifier": "main-window", "windows": ["main"], "permissions": ["core:event:allow-listen"]}
COMMITTED_CAPABILITIES_DIRECTORY = Path(__file__).resolve().parents[3] / "desktop" / "src-tauri" / "capabilities"


class JudgeCapabilityTest(unittest.TestCase):
    def test_a_capability_for_one_named_window_passes(self):
        self.assertEqual(judge_capability("main-window.json", CLEAN_CAPABILITY), [])

    def test_a_capability_with_remote_urls_fails(self):
        capability = {**CLEAN_CAPABILITY, "remote": {"urls": ["https://example.invalid"]}}

        self.assertEqual(judge_capability("main-window.json", capability), ["main-window.json grants access to remote URLs"])

    def test_a_capability_with_an_empty_remote_object_passes(self):
        self.assertEqual(judge_capability("main-window.json", {**CLEAN_CAPABILITY, "remote": {}}), [])

    def test_a_capability_for_every_window_fails(self):
        capability = {**CLEAN_CAPABILITY, "windows": ["*"]}

        self.assertEqual(judge_capability("main-window.json", capability), ["main-window.json names the wildcard window *"])

    def test_a_capability_for_a_window_pattern_fails(self):
        capability = {**CLEAN_CAPABILITY, "windows": ["main", "popup-*"]}

        self.assertEqual(judge_capability("main-window.json", capability), ["main-window.json names the wildcard window popup-*"])

    def test_a_capability_for_every_webview_fails(self):
        capability = {**CLEAN_CAPABILITY, "webviews": ["*"]}

        self.assertEqual(judge_capability("main-window.json", capability), ["main-window.json names the wildcard webview *"])

    def test_a_capability_with_the_remote_access_switch_fails(self):
        capability = {**CLEAN_CAPABILITY, "remote": {"dangerousRemoteDomainIpcAccess": []}}

        self.assertIn("main-window.json sets dangerousRemoteDomainIpcAccess", judge_capability("main-window.json", capability))

    def test_a_configuration_with_the_remote_access_switch_fails(self):
        configuration = {"app": {"security": {"dangerousRemoteDomainIpcAccess": [{"domain": "example.invalid"}]}}}

        self.assertEqual(judge_security_configuration(configuration), ["tauri.conf.json sets dangerousRemoteDomainIpcAccess"])

    def test_an_inline_capability_with_a_wildcard_window_in_the_configuration_fails(self):
        configuration = {"app": {"security": {"capabilities": ["main-window", {"identifier": "inline", "windows": ["*"]}]}}}

        self.assertEqual(
            judge_security_configuration(configuration),
            ["tauri.conf.json:capabilities[1]:inline names the wildcard window *"],
        )

    def test_an_inline_capability_with_remote_urls_in_the_configuration_fails(self):
        configuration = {"app": {"security": {"capabilities": [{"identifier": "inline", "windows": ["main"], "remote": {"urls": ["https://example.invalid"]}}]}}}

        self.assertEqual(judge_security_configuration(configuration), ["tauri.conf.json:capabilities[0]:inline grants access to remote URLs"])

    def test_an_inline_capability_with_an_unlisted_permission_in_the_configuration_fails(self):
        configuration = {"app": {"security": {"capabilities": [{"identifier": "inline", "windows": ["main"], "permissions": ["shell:default"]}]}}}

        self.assertEqual(
            judge_security_configuration(configuration),
            ["tauri.conf.json:capabilities[0]:inline grants the permission shell:default, which the release policy does not allow"],
        )

    def test_an_inline_capability_for_one_named_window_in_the_configuration_passes(self):
        configuration = {"app": {"security": {"capabilities": ["main-window", {"identifier": "inline", "windows": ["main"]}]}}}

        self.assertEqual(judge_security_configuration(configuration), [])

    def test_a_bare_string_window_is_judged_as_one_entry(self):
        self.assertEqual(judge_capability("main-window.json", {**CLEAN_CAPABILITY, "windows": "main"}), [])

    def test_a_bare_string_wildcard_window_is_reported_once(self):
        self.assertEqual(
            judge_capability("main-window.json", {**CLEAN_CAPABILITY, "windows": "*"}),
            ["main-window.json names the wildcard window *"],
        )

    def test_a_bare_string_wildcard_webview_is_reported_once(self):
        self.assertEqual(
            judge_capability("main-window.json", {**CLEAN_CAPABILITY, "webviews": "*"}),
            ["main-window.json names the wildcard webview *"],
        )

    def test_a_configuration_without_the_remote_access_switch_passes(self):
        self.assertEqual(judge_security_configuration({"app": {"security": {"csp": "default-src 'self'"}}}), [])


class JudgePermissionTest(unittest.TestCase):
    def capability_with(self, *permissions) -> dict:
        return {**CLEAN_CAPABILITY, "permissions": list(permissions)}

    def test_an_unlisted_permission_text_fails(self):
        failures = judge_capability("main-window.json", self.capability_with("fs:default"))

        self.assertEqual(failures, ["main-window.json grants the permission fs:default, which the release policy does not allow"])

    def test_an_unlisted_permission_object_fails(self):
        failures = judge_capability("main-window.json", self.capability_with({"identifier": "fs:allow-read-file", "allow": [{"path": "$HOME/a.txt"}]}))

        self.assertEqual(failures, ["main-window.json grants the permission fs:allow-read-file, which the release policy does not allow"])

    def test_a_listed_permission_object_with_a_literal_scope_passes(self):
        permission = {"identifier": "core:window:allow-close", "allow": [{"path": "$APPDATA/a.txt"}], "deny": [{"url": "http://ipc.localhost"}]}

        self.assertEqual(judge_capability("main-window.json", self.capability_with(permission)), [])

    def test_a_listed_permission_object_with_a_wildcard_scope_fails(self):
        for field in ("allow", "deny"):
            for key, value in (("path", "$HOME/*"), ("path", "$HOME/**"), ("url", "https://*.example.com"), ("cmd", "*")):
                with self.subTest(field=field, key=key, value=value):
                    permission = {"identifier": "core:window:allow-close", field: [{key: value}]}

                    self.assertEqual(
                        judge_capability("main-window.json", self.capability_with(permission)),
                        [f"main-window.json gives core:window:allow-close a {field} scope with the wildcard {value}"],
                    )

    def test_a_forbidden_permission_fails_even_when_the_list_names_it(self):
        permission_policy = {"allowed": ["core:window:allow-create", "core:webview:allow-create-webview-window"], "forbidden": ["core:window:allow-create", "core:webview:allow-create-webview-window"]}
        for identifier in permission_policy["forbidden"]:
            with self.subTest(identifier=identifier):
                failures = judge_capability("main-window.json", self.capability_with(identifier), permission_policy)

                self.assertEqual(failures, [f"main-window.json grants the forbidden permission {identifier}"])

    def test_the_committed_policy_forbids_the_window_creation_permissions(self):
        for identifier in ("core:window:allow-create", "core:webview:allow-create-webview-window"):
            with self.subTest(identifier=identifier):
                failures = judge_capability("main-window.json", self.capability_with(identifier))

                self.assertEqual(failures, [f"main-window.json grants the forbidden permission {identifier}"])

    def test_a_permission_that_is_neither_text_nor_object_fails(self):
        failures = judge_capability("main-window.json", self.capability_with(7))

        self.assertEqual(failures, ["main-window.json has a permission that is neither a text nor an object with an identifier"])


class JudgeAssetProtocolTest(unittest.TestCase):
    def judge(self, asset_protocol: dict) -> list[str]:
        return judge_security_configuration({"app": {"security": {"assetProtocol": asset_protocol}}})

    def test_an_enabled_asset_protocol_fails(self):
        self.assertEqual(self.judge({"enable": True}), ["tauri.conf.json enables the assetProtocol"])

    def test_a_disabled_asset_protocol_with_a_literal_scope_passes(self):
        self.assertEqual(self.judge({"enable": False, "scope": ["$APPDATA/thumbnails"]}), [])

    def test_a_recursive_wildcard_scope_fails(self):
        self.assertEqual(self.judge({"scope": ["$HOME/**"]}), ["tauri.conf.json gives the assetProtocol a scope with **"])

    def test_a_recursive_wildcard_in_an_allow_scope_fails(self):
        self.assertEqual(self.judge({"scope": {"allow": ["**"], "deny": []}}), ["tauri.conf.json gives the assetProtocol a scope with **"])

    def test_a_configuration_without_an_asset_protocol_passes(self):
        self.assertEqual(judge_security_configuration({"app": {"security": {"csp": "default-src 'self'"}}}), [])


class CollectFailuresTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix="wdt-capability-check-test-"))
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        self.capabilities_directory = self.directory / "capabilities"
        self.capabilities_directory.mkdir()

    def write_capability(self, name: str, capability: dict) -> None:
        target_path = self.capabilities_directory / name
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(json.dumps(capability), encoding="utf-8")

    def write_generated(self, generated: dict) -> Path:
        generated_path = self.directory / "capabilities.json"
        generated_path.write_text(json.dumps(generated), encoding="utf-8")
        return generated_path

    def test_the_committed_capabilities_pass(self):
        self.assertEqual(collect_failures(COMMITTED_CAPABILITIES_DIRECTORY, None, None), [])

    def test_a_generated_capability_with_remote_urls_fails(self):
        self.write_capability("main-window.json", CLEAN_CAPABILITY)
        generated_path = self.write_generated({"main-window": {**CLEAN_CAPABILITY, "remote": {"urls": ["https://example.invalid"]}}})

        failures = collect_failures(self.capabilities_directory, generated_path, None)

        self.assertEqual(failures, ["capabilities.json:main-window grants access to remote URLs"])

    def test_a_generated_capability_that_matches_the_source_passes(self):
        self.write_capability("main-window.json", CLEAN_CAPABILITY)
        generated_path = self.write_generated({"main-window": {**CLEAN_CAPABILITY, "local": True}})

        self.assertEqual(collect_failures(self.capabilities_directory, generated_path, None), [])

    def test_a_generated_capability_with_an_unlisted_permission_fails(self):
        self.write_capability("main-window.json", CLEAN_CAPABILITY)
        generated_path = self.write_generated({"main-window": {**CLEAN_CAPABILITY, "permissions": ["fs:default"]}})

        failures = collect_failures(self.capabilities_directory, generated_path, None)

        self.assertEqual(failures, ["capabilities.json:main-window grants the permission fs:default, which the release policy does not allow"])

    def test_a_capability_file_in_a_subdirectory_is_judged(self):
        self.write_capability("nested/extra.json", {**CLEAN_CAPABILITY, "windows": ["*"]})
        self.write_capability("main-window.json", CLEAN_CAPABILITY)

        failures = collect_failures(self.capabilities_directory, None, None)

        self.assertEqual(failures, [f"{Path('nested') / 'extra.json'} names the wildcard window *"])

    def test_a_capability_file_in_another_format_in_a_subdirectory_is_rejected(self):
        (self.capabilities_directory / "nested").mkdir()
        self.write_capability("main-window.json", CLEAN_CAPABILITY)
        (self.capabilities_directory / "nested" / "extra.json5").write_text("{}", encoding="utf-8")

        with self.assertRaises(CapabilityCheckError):
            collect_failures(self.capabilities_directory, None, None)

    def test_a_directory_without_a_capability_file_is_rejected(self):
        with self.assertRaises(CapabilityCheckError):
            collect_failures(self.capabilities_directory, None, None)

    def test_a_capability_file_in_another_format_is_rejected(self):
        self.write_capability("main-window.json", CLEAN_CAPABILITY)
        (self.capabilities_directory / "extra.toml").write_text("identifier = 'extra'\n", encoding="utf-8")

        with self.assertRaises(CapabilityCheckError):
            collect_failures(self.capabilities_directory, None, None)


class MainTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix="wdt-capability-check-main-test-"))
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        self.capabilities_directory = self.directory / "capabilities"
        self.capabilities_directory.mkdir()

    def write_capability(self, capability: dict) -> None:
        (self.capabilities_directory / "main-window.json").write_text(json.dumps(capability), encoding="utf-8")

    def test_the_exit_code_is_zero_for_a_clean_capability(self):
        self.write_capability(CLEAN_CAPABILITY)

        self.assertEqual(main(["--capabilities-directory", str(self.capabilities_directory)]), 0)

    def test_the_exit_code_is_one_for_a_wildcard_window(self):
        self.write_capability({**CLEAN_CAPABILITY, "windows": ["*"]})

        self.assertEqual(main(["--capabilities-directory", str(self.capabilities_directory)]), 1)

    def test_the_exit_code_is_one_when_the_directory_is_missing(self):
        self.assertEqual(main(["--capabilities-directory", str(self.directory / "missing")]), 1)

    def test_the_exit_code_is_one_for_an_inline_capability_with_a_wildcard_window(self):
        self.write_capability(CLEAN_CAPABILITY)
        configuration_path = self.directory / "tauri.conf.json"
        configuration_path.write_text(json.dumps({"app": {"security": {"capabilities": [{"identifier": "inline", "windows": ["*"]}]}}}), encoding="utf-8")

        self.assertEqual(main(["--capabilities-directory", str(self.capabilities_directory), "--configuration", str(configuration_path)]), 1)

    def test_the_exit_code_is_one_for_a_configuration_with_the_remote_access_switch(self):
        self.write_capability(CLEAN_CAPABILITY)
        configuration_path = self.directory / "tauri.conf.json"
        configuration_path.write_text(json.dumps({"app": {"security": {"dangerousRemoteDomainIpcAccess": []}}}), encoding="utf-8")

        self.assertEqual(main(["--capabilities-directory", str(self.capabilities_directory), "--configuration", str(configuration_path)]), 1)


if __name__ == "__main__":
    unittest.main()
