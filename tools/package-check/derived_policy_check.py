import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

from release_policy import read_release_policy_section

STYLE_NONCE_TOKEN = "__TAURI_STYLE_NONCE__"
DERIVED_NONCE_SOURCE = "'nonce-<generated at every request>'"
ASSET_MODIFICATION_SWITCH = "dangerousDisableAssetCspModification"
CONTENT_SECURITY_POLICY_META_VALUE = "content-security-policy"
EVENT_HANDLER_ATTRIBUTE_PREFIX = "on"
EXIT_CODE_SUCCESS = 0
EXIT_CODE_FAILURE = 1


class PolicyCheckError(Exception):
    pass


class StyleElementCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.styled_tags_without_nonce: list[str] = []
        self.tags_with_style_attribute: list[str] = []
        self.nonce_attribute_count = 0
        self.event_handler_attributes: list[str] = []
        self.policy_meta_count = 0

    def handle_starttag(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        attribute_map = dict(attributes)
        for attribute_name in attribute_map:
            if attribute_name.startswith(EVENT_HANDLER_ATTRIBUTE_PREFIX):
                self.event_handler_attributes.append(f"{tag} {attribute_name}")
        if tag == "meta" and (attribute_map.get("http-equiv") or "").strip().lower() == CONTENT_SECURITY_POLICY_META_VALUE:
            self.policy_meta_count += 1
        if "style" in attribute_map:
            self.tags_with_style_attribute.append(tag)
        if tag == "style" or (tag == "link" and "stylesheet" in (attribute_map.get("rel") or "").lower().split()):
            if attribute_map.get("nonce") == STYLE_NONCE_TOKEN:
                self.nonce_attribute_count += 1
            else:
                self.styled_tags_without_nonce.append(attribute_map.get("href") or f"<{tag}>")


def read_security_configuration(configuration_path: Path) -> dict:
    configuration = json.loads(configuration_path.read_text(encoding="utf-8"))
    security = configuration.get("app", {}).get("security", {})
    if not isinstance(security.get("csp"), str):
        raise PolicyCheckError(f"{configuration_path} has no text policy at app.security.csp")
    return security


def read_directives(policy: str) -> dict[str, list[str]]:
    directives = {}
    for directive in policy.split(";"):
        tokens = directive.split()
        if tokens:
            directives.setdefault(tokens[0].lower(), [source.lower() for source in tokens[1:]])
    return directives


def read_release_policy() -> dict:
    return read_release_policy_section("contentSecurityPolicy")


def derived_style_sources(policy: str, index_text: str, release_policy: dict) -> list[str]:
    style_sources = list(read_directives(policy).get(release_policy["requiredStyleDirective"], []))
    if STYLE_NONCE_TOKEN in index_text:
        style_sources.append(DERIVED_NONCE_SOURCE)
    return style_sources


def allowed_sources_by_directive(release_policy: dict) -> dict[str, list[str]]:
    allowed = {}
    for directives_key, sources_key in (("strictDirectives", "strictSources"), ("imageDirectives", "imageSources"), ("styleDirectives", "styleSources")):
        for directive in release_policy[directives_key]:
            allowed[directive] = release_policy[sources_key]
    for directive, sources in release_policy["requiredDirectives"].items():
        allowed[directive] = sources
    return allowed


def judge_directives(directives: dict[str, list[str]], release_policy: dict) -> list[str]:
    failures = []
    allowed = allowed_sources_by_directive(release_policy)
    for directive, sources in directives.items():
        if directive not in allowed:
            failures.append(f"the policy has the directive {directive}, which the release policy does not allow")
            continue
        for source in dict.fromkeys(sources):
            if source not in allowed[directive]:
                failures.append(f"{directive} contains the source {source}, which the release policy does not allow")
    for directive, sources in release_policy["requiredDirectives"].items():
        if directives.get(directive) != sources:
            failures.append(f"the policy does not set {directive} {' '.join(sources)}")
    for required in (release_policy["fallbackDirective"], release_policy["requiredStyleDirective"]):
        if required not in directives:
            failures.append(f"the policy has no {required} directive")
    return failures


def judge_index(index_text: str) -> list[str]:
    failures = []
    collector = StyleElementCollector()
    collector.feed(index_text)
    for element in collector.styled_tags_without_nonce:
        failures.append(f"the style element {element} in index.html has no nonce of {STYLE_NONCE_TOKEN}")
    for tag in collector.tags_with_style_attribute:
        failures.append(f"a {tag} element in index.html has a style attribute, which style-src blocks")
    for attribute in collector.event_handler_attributes:
        failures.append(f"index.html has the event handler attribute {attribute}, which script-src blocks")
    if collector.policy_meta_count:
        failures.append("index.html has a content security policy meta element, which the release build must not carry")
    return failures


def judge_policy(policy: str, index_text: str, security: dict | None = None, release_policy: dict | None = None) -> list[str]:
    release_policy = release_policy or read_release_policy()
    directives = read_directives(policy)
    failures = judge_directives(directives, release_policy)
    if (security or {}).get(ASSET_MODIFICATION_SWITCH) not in (None, False, []):
        failures.append(f"{ASSET_MODIFICATION_SWITCH} is set, so Tauri would not add the nonce")
    if DERIVED_NONCE_SOURCE not in derived_style_sources(policy, index_text, release_policy):
        failures.append(f"{release_policy['requiredStyleDirective']} has no nonce: index.html does not contain {STYLE_NONCE_TOKEN}")
    failures.extend(judge_index(index_text))
    return failures


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check the content security policy that the release build derives from its configuration and index.html (D-57 point 6).")
    parser.add_argument("--configuration", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    return parser.parse_args(arguments)


def main(arguments: list[str]) -> int:
    parsed = parse_arguments(arguments)
    try:
        security = read_security_configuration(parsed.configuration)
        index_text = parsed.index.read_text(encoding="utf-8")
    except (OSError, ValueError, PolicyCheckError) as failure:
        print(f"derived policy check failed: {failure}", file=sys.stderr)
        return EXIT_CODE_FAILURE
    policy = security["csp"]
    failures = judge_policy(policy, index_text, security)
    if not failures:
        print(f"derived policy check passed: style-src {' '.join(derived_style_sources(policy, index_text, read_release_policy()))}")
        return EXIT_CODE_SUCCESS
    for failure in failures:
        print(f"derived policy check failed: {failure}", file=sys.stderr)
    return EXIT_CODE_FAILURE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
