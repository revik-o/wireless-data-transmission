import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from derived_policy_check import STYLE_NONCE_TOKEN, judge_policy, main, read_directives

RELEASE_POLICY = (
    "default-src 'self'; connect-src 'self' ipc: http://ipc.localhost; style-src 'self' 'report-sample'; "
    "script-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; form-action 'none'"
)
NONCED_INDEX = (
    f'<html><head><style nonce="{STYLE_NONCE_TOKEN}">body{{margin:0}}</style>'
    f'<link rel="stylesheet" href="styles.css" nonce="{STYLE_NONCE_TOKEN}"></head><body></body></html>'
)


class JudgePolicyTest(unittest.TestCase):
    def test_the_release_policy_with_a_nonced_index_passes(self):
        self.assertEqual(judge_policy(RELEASE_POLICY, NONCED_INDEX), [])

    def test_unsafe_inline_in_the_style_source_fails(self):
        policy = RELEASE_POLICY.replace("style-src 'self'", "style-src 'self' 'unsafe-inline'")

        self.assertEqual(judge_policy(policy, NONCED_INDEX), ["style-src contains 'unsafe-inline'"])

    def test_unsafe_inline_in_a_style_element_source_fails(self):
        policy = RELEASE_POLICY + "; style-src-elem 'self' 'unsafe-inline'"

        self.assertEqual(judge_policy(policy, NONCED_INDEX), ["style-src-elem contains 'unsafe-inline'"])

    def test_unsafe_inline_in_a_style_attribute_source_fails(self):
        policy = RELEASE_POLICY + "; style-src-attr 'unsafe-inline'"

        self.assertEqual(judge_policy(policy, NONCED_INDEX), ["style-src-attr contains 'unsafe-inline'"])

    def test_unsafe_inline_in_another_letter_case_fails(self):
        policy = RELEASE_POLICY.replace("style-src 'self'", "STYLE-SRC 'self' 'Unsafe-Inline'")

        self.assertEqual(judge_policy(policy, NONCED_INDEX), ["style-src contains 'unsafe-inline'"])

    def test_only_the_first_occurrence_of_a_repeated_directive_counts(self):
        policy = RELEASE_POLICY + "; style-src 'unsafe-inline'"

        self.assertEqual(judge_policy(policy, NONCED_INDEX), [])

    def test_a_disabled_asset_modification_fails(self):
        failures = judge_policy(RELEASE_POLICY, NONCED_INDEX, {"dangerousDisableAssetCspModification": ["style-src"]})

        self.assertEqual(failures, ["dangerousDisableAssetCspModification is set, so Tauri would not add the nonce"])

    def test_an_asset_modification_switch_set_to_false_passes(self):
        self.assertEqual(judge_policy(RELEASE_POLICY, NONCED_INDEX, {"dangerousDisableAssetCspModification": False}), [])

    def test_a_stylesheet_link_with_a_capitalized_relation_and_no_nonce_fails(self):
        index_text = NONCED_INDEX.replace("</head>", '<link rel="StyleSheet" href="other.css"></head>')

        self.assertEqual(
            judge_policy(RELEASE_POLICY, index_text),
            ["the style element other.css in index.html has no nonce of __TAURI_STYLE_NONCE__"],
        )

    def test_an_index_without_the_nonce_token_fails_for_the_missing_nonce(self):
        failures = judge_policy(RELEASE_POLICY, "<html><head></head></html>")

        self.assertEqual(failures, ["style-src has no nonce: index.html does not contain __TAURI_STYLE_NONCE__"])

    def test_a_style_element_without_a_nonce_fails(self):
        index_text = NONCED_INDEX.replace("</head>", "<style>p{color:red}</style></head>")

        self.assertEqual(
            judge_policy(RELEASE_POLICY, index_text),
            ["the style element <style> in index.html has no nonce of __TAURI_STYLE_NONCE__"],
        )

    def test_a_stylesheet_link_without_a_nonce_fails(self):
        index_text = NONCED_INDEX.replace("</head>", '<link rel="stylesheet" href="other.css"></head>')

        self.assertEqual(
            judge_policy(RELEASE_POLICY, index_text),
            ["the style element other.css in index.html has no nonce of __TAURI_STYLE_NONCE__"],
        )

    def test_a_style_attribute_fails(self):
        index_text = NONCED_INDEX.replace("<body>", '<body><div style="color:red">')

        self.assertEqual(
            judge_policy(RELEASE_POLICY, index_text),
            ["a div element in index.html has a style attribute, which style-src blocks"],
        )

    def test_a_policy_without_a_style_directive_fails(self):
        failures = judge_policy("default-src 'self'", NONCED_INDEX)

        self.assertEqual(failures, ["the policy has no style-src directive"])

    def test_directives_are_read_by_their_lowercase_name(self):
        self.assertEqual(read_directives("Style-Src 'self'; script-src 'none'"), {"style-src": ["'self'"], "script-src": ["'none'"]})


class MainTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix="wdt-policy-check-test-"))
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        self.index_path = self.directory / "index.html"
        self.index_path.write_text(NONCED_INDEX, encoding="utf-8")

    def write_configuration(self, policy: str) -> Path:
        configuration_path = self.directory / "tauri.conf.json"
        configuration_path.write_text(json.dumps({"app": {"security": {"csp": policy}}}), encoding="utf-8")
        return configuration_path

    def test_the_exit_code_is_zero_for_the_release_policy(self):
        configuration_path = self.write_configuration(RELEASE_POLICY)

        self.assertEqual(main(["--configuration", str(configuration_path), "--index", str(self.index_path)]), 0)

    def test_the_exit_code_is_one_for_a_policy_with_unsafe_inline(self):
        configuration_path = self.write_configuration(RELEASE_POLICY.replace("'report-sample'", "'unsafe-inline'"))

        self.assertEqual(main(["--configuration", str(configuration_path), "--index", str(self.index_path)]), 1)

    def test_the_exit_code_is_one_when_the_asset_modification_is_disabled(self):
        configuration_path = self.directory / "tauri.conf.json"
        configuration_path.write_text(
            json.dumps({"app": {"security": {"csp": RELEASE_POLICY, "dangerousDisableAssetCspModification": ["style-src"]}}}),
            encoding="utf-8",
        )

        self.assertEqual(main(["--configuration", str(configuration_path), "--index", str(self.index_path)]), 1)

    def test_the_exit_code_is_one_when_the_configuration_has_no_text_policy(self):
        configuration_path = self.directory / "tauri.conf.json"
        configuration_path.write_text(json.dumps({"app": {"security": {"csp": None}}}), encoding="utf-8")

        self.assertEqual(main(["--configuration", str(configuration_path), "--index", str(self.index_path)]), 1)

    def test_the_exit_code_is_one_when_the_index_is_missing(self):
        configuration_path = self.write_configuration(RELEASE_POLICY)

        self.assertEqual(main(["--configuration", str(configuration_path), "--index", str(self.directory / "missing.html")]), 1)


if __name__ == "__main__":
    unittest.main()
