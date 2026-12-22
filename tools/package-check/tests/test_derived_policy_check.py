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


STRICT_DIRECTIVES = (
    "default-src", "script-src", "script-src-elem", "script-src-attr", "connect-src",
    "worker-src", "child-src", "frame-src", "font-src",
)
STYLE_DIRECTIVES = ("style-src", "style-src-elem", "style-src-attr")
REJECTED_SOURCES = (
    "https://example.com", "//example.com", "http://localhost:*", "*", "*.example.com", "https://*.example.com",
    "https:", "http:", "ws:", "wss:", "asset:", "tauri:", "blob:", "filesystem:", "data:",
    "'unsafe-inline'", "'unsafe-eval'", "'strict-dynamic'", "'unsafe-hashes'", "'unsafe-allow-redirects'",
    "'nonce-abc'", "'sha256-abc='", "'sha384-abc='", "'sha512-abc='",
)
COMMITTED_CONFIGURATION_PATH = Path(__file__).resolve().parents[3] / "desktop" / "src-tauri" / "tauri.conf.json"


def rejection_message(directive: str, source: str) -> str:
    return f"{directive} contains the source {source.lower()}, which the release policy does not allow"


def policy_with(directive: str, sources: str) -> str:
    directives = [part.strip() for part in RELEASE_POLICY.split(";")]
    if all(part.split()[0] != directive for part in directives):
        return "; ".join(directives + [f"{directive} {sources}"])
    return "; ".join(f"{directive} {sources}" if part.split()[0] == directive else part for part in directives)


class JudgePolicyTest(unittest.TestCase):
    def test_the_release_policy_with_a_nonced_index_passes(self):
        self.assertEqual(judge_policy(RELEASE_POLICY, NONCED_INDEX), [])

    def test_the_committed_release_configuration_passes(self):
        policy = json.loads(COMMITTED_CONFIGURATION_PATH.read_text(encoding="utf-8"))["app"]["security"]["csp"]

        self.assertEqual(judge_policy(policy, NONCED_INDEX), [])

    def test_every_strict_directive_accepts_each_listed_source(self):
        for directive in STRICT_DIRECTIVES:
            with self.subTest(directive=directive):
                self.assertEqual(judge_policy(policy_with(directive, "'self' 'none' ipc: http://ipc.localhost"), NONCED_INDEX), [])

    def test_every_strict_directive_rejects_each_unlisted_source(self):
        for directive in STRICT_DIRECTIVES:
            for source in REJECTED_SOURCES:
                with self.subTest(directive=directive, source=source):
                    failures = judge_policy(policy_with(directive, f"'self' {source}"), NONCED_INDEX)

                    self.assertEqual(failures, [rejection_message(directive, source)])

    def test_a_source_in_another_letter_case_is_judged_by_its_lowercase_form(self):
        failures = judge_policy(policy_with("connect-src", "'self' HTTPS://Example.COM 'Unsafe-Eval'"), NONCED_INDEX)

        self.assertEqual(failures, [rejection_message("connect-src", "https://example.com"), rejection_message("connect-src", "'unsafe-eval'")])

    def test_every_style_directive_accepts_the_listed_sources(self):
        for directive in STYLE_DIRECTIVES:
            with self.subTest(directive=directive):
                self.assertEqual(judge_policy(policy_with(directive, "'self' 'report-sample'"), NONCED_INDEX), [])

    def test_every_style_directive_rejects_each_unlisted_source(self):
        for directive in STYLE_DIRECTIVES:
            for source in REJECTED_SOURCES + ("data:",):
                with self.subTest(directive=directive, source=source):
                    failures = judge_policy(policy_with(directive, f"'self' {source}"), NONCED_INDEX)

                    self.assertEqual(failures, [rejection_message(directive, source)])

    def test_the_image_directive_accepts_the_listed_sources(self):
        self.assertEqual(judge_policy(policy_with("img-src", "'self' data:"), NONCED_INDEX), [])

    def test_the_image_directive_rejects_each_unlisted_source(self):
        for source in (item for item in REJECTED_SOURCES if item != "data:"):
            with self.subTest(source=source):
                failures = judge_policy(policy_with("img-src", f"'self' data: {source}"), NONCED_INDEX)

                self.assertEqual(failures, [rejection_message("img-src", source)])

    def test_a_script_element_directive_cannot_loosen_a_strict_script_directive(self):
        failures = judge_policy(RELEASE_POLICY + "; script-src-elem 'unsafe-inline'", NONCED_INDEX)

        self.assertEqual(failures, [rejection_message("script-src-elem", "'unsafe-inline'")])

    def test_a_directive_that_the_release_policy_does_not_list_fails(self):
        for directive in ("media-src", "manifest-src", "prefetch-src", "navigate-to", "report-uri", "sandbox"):
            with self.subTest(directive=directive):
                failures = judge_policy(RELEASE_POLICY + f"; {directive} 'self'", NONCED_INDEX)

                self.assertEqual(failures, [f"the policy has the directive {directive}, which the release policy does not allow"])

    def test_a_policy_without_an_object_source_directive_fails(self):
        policy = RELEASE_POLICY.replace("object-src 'none'; ", "")

        self.assertEqual(judge_policy(policy, NONCED_INDEX), ["the policy does not set object-src 'none'"])

    def test_an_object_source_directive_other_than_none_fails(self):
        failures = judge_policy(policy_with("object-src", "'self'"), NONCED_INDEX)

        self.assertEqual(failures, [rejection_message("object-src", "'self'"), "the policy does not set object-src 'none'"])

    def test_a_policy_without_a_base_uri_directive_fails(self):
        policy = RELEASE_POLICY.replace("base-uri 'self'; ", "")

        self.assertEqual(judge_policy(policy, NONCED_INDEX), ["the policy does not set base-uri 'self'"])

    def test_a_base_uri_directive_with_a_host_fails(self):
        failures = judge_policy(policy_with("base-uri", "'self' https://example.com"), NONCED_INDEX)

        self.assertEqual(failures, [rejection_message("base-uri", "https://example.com"), "the policy does not set base-uri 'self'"])

    def test_a_policy_without_a_form_action_directive_fails(self):
        policy = RELEASE_POLICY.replace("; form-action 'none'", "")

        self.assertEqual(judge_policy(policy, NONCED_INDEX), ["the policy does not set form-action 'none'"])

    def test_a_form_action_directive_other_than_none_fails(self):
        failures = judge_policy(policy_with("form-action", "'self'"), NONCED_INDEX)

        self.assertEqual(failures, [rejection_message("form-action", "'self'"), "the policy does not set form-action 'none'"])

    def test_required_directives_are_found_in_another_letter_case(self):
        policy = RELEASE_POLICY.replace("object-src 'none'", "Object-Src 'NONE'")

        self.assertEqual(judge_policy(policy, NONCED_INDEX), [])

    def test_a_policy_without_a_default_directive_fails(self):
        policy = RELEASE_POLICY.replace("default-src 'self'; ", "")

        self.assertEqual(judge_policy(policy, NONCED_INDEX), ["the policy has no default-src directive"])

    def test_a_policy_without_a_style_directive_fails(self):
        policy = RELEASE_POLICY.replace("style-src 'self' 'report-sample'; ", "")

        self.assertEqual(judge_policy(policy, NONCED_INDEX), ["the policy has no style-src directive"])

    def test_directives_are_read_by_their_lowercase_name(self):
        self.assertEqual(read_directives("Style-Src 'self'; script-src 'none'"), {"style-src": ["'self'"], "script-src": ["'none'"]})

    def test_an_event_handler_attribute_in_the_index_fails(self):
        index_text = NONCED_INDEX.replace("<body>", '<body><img src="a.png" onerror="alert(1)">')

        self.assertEqual(
            judge_policy(RELEASE_POLICY, index_text),
            ["index.html has the event handler attribute img onerror, which script-src blocks"],
        )

    def test_a_load_handler_on_a_stylesheet_link_fails(self):
        index_text = NONCED_INDEX.replace("</head>", f'<link rel="stylesheet" href="o.css" nonce="{STYLE_NONCE_TOKEN}" media="print" onload="this.media=\'all\'"></head>')

        self.assertEqual(
            judge_policy(RELEASE_POLICY, index_text),
            ["index.html has the event handler attribute link onload, which script-src blocks"],
        )

    def test_a_content_security_policy_meta_element_in_the_index_fails(self):
        index_text = NONCED_INDEX.replace("</head>", '<meta http-equiv="Content-Security-Policy" content="default-src *"></head>')

        self.assertEqual(
            judge_policy(RELEASE_POLICY, index_text),
            ["index.html has a content security policy meta element, which the release build must not carry"],
        )

    def test_a_charset_meta_element_in_the_index_passes(self):
        self.assertEqual(judge_policy(RELEASE_POLICY, NONCED_INDEX.replace("<head>", '<head><meta charset="utf-8">')), [])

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
