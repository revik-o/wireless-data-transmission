import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

STYLE_NONCE_TOKEN = "__TAURI_STYLE_NONCE__"
STYLE_DIRECTIVE = "style-src"
UNSAFE_INLINE_FORBIDDEN_DIRECTIVES = ("style-src", "style-src-elem", "style-src-attr")
UNSAFE_INLINE_SOURCE = "'unsafe-inline'"
DERIVED_NONCE_SOURCE = "'nonce-<generated at every request>'"
ASSET_MODIFICATION_SWITCH = "dangerousDisableAssetCspModification"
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

    def handle_starttag(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        attribute_map = dict(attributes)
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


def derived_style_sources(policy: str, index_text: str) -> list[str]:
    style_sources = list(read_directives(policy).get(STYLE_DIRECTIVE, []))
    if STYLE_NONCE_TOKEN in index_text:
        style_sources.append(DERIVED_NONCE_SOURCE)
    return style_sources


def judge_policy(policy: str, index_text: str, security: dict | None = None) -> list[str]:
    failures = []
    directives = read_directives(policy)
    if STYLE_DIRECTIVE not in directives:
        failures.append(f"the policy has no {STYLE_DIRECTIVE} directive")
    for directive in UNSAFE_INLINE_FORBIDDEN_DIRECTIVES:
        if UNSAFE_INLINE_SOURCE in directives.get(directive, []):
            failures.append(f"{directive} contains {UNSAFE_INLINE_SOURCE}")
    if (security or {}).get(ASSET_MODIFICATION_SWITCH) not in (None, False, []):
        failures.append(f"{ASSET_MODIFICATION_SWITCH} is set, so Tauri would not add the nonce")
    if DERIVED_NONCE_SOURCE not in derived_style_sources(policy, index_text):
        failures.append(f"{STYLE_DIRECTIVE} has no nonce: index.html does not contain {STYLE_NONCE_TOKEN}")
    collector = StyleElementCollector()
    collector.feed(index_text)
    for element in collector.styled_tags_without_nonce:
        failures.append(f"the style element {element} in index.html has no nonce of {STYLE_NONCE_TOKEN}")
    for tag in collector.tags_with_style_attribute:
        failures.append(f"a {tag} element in index.html has a style attribute, which {STYLE_DIRECTIVE} blocks")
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
        print(f"derived policy check passed: {STYLE_DIRECTIVE} {' '.join(derived_style_sources(policy, index_text))}")
        return EXIT_CODE_SUCCESS
    for failure in failures:
        print(f"derived policy check failed: {failure}", file=sys.stderr)
    return EXIT_CODE_FAILURE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
