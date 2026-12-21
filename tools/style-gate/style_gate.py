import fnmatch
import io
import json
import os
import re
import subprocess
import sys
import tokenize
import warnings
from dataclasses import dataclass
from pathlib import Path

CONFIGURATION_FILE_PATH = Path(__file__).with_name("configuration.json")
AGENT_LANES_FILE_PATH = Path(__file__).resolve().parent.parent / "agent-lanes.json"
REQUIREMENTS_FILE_PATH = Path(__file__).with_name("requirements.txt")
LOCAL_PACKAGES_DIRECTORY_PATH = Path(__file__).with_name(".python-packages")
EXIT_CODE_SUCCESS = 0
EXIT_CODE_VIOLATIONS_FOR_CONTINUOUS_INTEGRATION = 1
EXIT_CODE_FEEDBACK_FOR_CLAUDE = 2
EXIT_CODE_MISSING_DEPENDENCIES = 3
FILE_CLASSIFICATION_CHECKED = "checked"
FILE_CLASSIFICATION_EXCLUDED = "excluded"
FILE_CLASSIFICATION_IGNORED = "ignored"

COMMENT_NODE_TYPES_BY_LANGUAGE = {
    "kotlin": {"line_comment", "block_comment"},
    "rust": {"line_comment", "block_comment"},
    "typescript": {"comment"},
    "tsx": {"comment"},
    "javascript": {"comment"},
    "html": {"comment"},
    "css": {"comment"},
    "scss": {"comment", "js_comment"},
    "xml": {"Comment"},
}

IDENTIFIER_NODE_TYPES = {
    "identifier",
    "type_identifier",
    "field_identifier",
    "property_identifier",
    "shorthand_property_identifier_pattern",
}

DECLARATION_NAME_FIELDS_BY_LANGUAGE = {
    "kotlin": {
        "class_declaration": "name",
        "object_declaration": "name",
        "function_declaration": "name",
        "type_alias": "type",
    },
    "rust": {
        "function_item": "name",
        "function_signature_item": "name",
        "struct_item": "name",
        "enum_item": "name",
        "enum_variant": "name",
        "const_item": "name",
        "static_item": "name",
        "trait_item": "name",
        "mod_item": "name",
        "type_item": "name",
        "field_declaration": "name",
        "parameter": "pattern",
        "let_declaration": "pattern",
        "for_expression": "pattern",
    },
    "typescript": {
        "variable_declarator": "name",
        "function_declaration": "name",
        "generator_function_declaration": "name",
        "class_declaration": "name",
        "abstract_class_declaration": "name",
        "method_definition": "name",
        "public_field_definition": "name",
        "interface_declaration": "name",
        "property_signature": "name",
        "type_alias_declaration": "name",
        "enum_declaration": "name",
        "required_parameter": "pattern",
        "optional_parameter": "pattern",
        "arrow_function": "parameter",
    },
}
DECLARATION_NAME_FIELDS_BY_LANGUAGE["tsx"] = DECLARATION_NAME_FIELDS_BY_LANGUAGE["typescript"]
DECLARATION_NAME_FIELDS_BY_LANGUAGE["javascript"] = DECLARATION_NAME_FIELDS_BY_LANGUAGE["typescript"]

DECLARATION_FIRST_IDENTIFIER_CHILD_BY_LANGUAGE = {
    "kotlin": {"class_parameter", "parameter", "variable_declaration", "enum_entry"},
    "rust": {"closure_parameters"},
    "typescript": set(),
    "tsx": set(),
    "javascript": {"formal_parameters"},
}

MULTIPLE_NAME_FIELDS_BY_LANGUAGE = {
    "typescript": {"enum_body": "name"},
    "tsx": {"enum_body": "name"},
}

WORD_PATTERN = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+\d*|[A-Z]+\d*|\d+")
IDENTIFIER_SEPARATOR_PATTERN = re.compile(r"[_$\-]+")


@dataclass(frozen=True)
class StyleViolation:
    file_path: Path
    line_number: int
    column_number: int
    rule_name: str
    description: str
    blocking: bool

    def render(self, repository_root: Path) -> str:
        try:
            displayed_path = self.file_path.resolve().relative_to(repository_root.resolve())
        except ValueError:
            displayed_path = self.file_path
        return f"{displayed_path.as_posix()}:{self.line_number}:{self.column_number}: [{self.rule_name}] {self.description}"


class MissingStyleGateDependencies(Exception):
    pass


def load_configuration() -> dict:
    with CONFIGURATION_FILE_PATH.open(encoding="utf-8") as configuration_file:
        return json.load(configuration_file)


def append_local_packages_directory_to_search_path() -> None:
    if not LOCAL_PACKAGES_DIRECTORY_PATH.is_dir():
        return
    local_packages_directory_text = str(LOCAL_PACKAGES_DIRECTORY_PATH)
    if local_packages_directory_text not in sys.path:
        sys.path.append(local_packages_directory_text)


def import_tree_sitter():
    append_local_packages_directory_to_search_path()
    try:
        import tree_sitter
    except ImportError as import_error:
        raise MissingStyleGateDependencies(str(import_error)) from import_error
    return tree_sitter


def load_tree_sitter_language(language_name: str):
    tree_sitter = import_tree_sitter()
    try:
        import tree_sitter_css
        import tree_sitter_html
        import tree_sitter_javascript
        import tree_sitter_kotlin
        import tree_sitter_rust
        import tree_sitter_scss
        import tree_sitter_typescript
        import tree_sitter_xml
    except ImportError as import_error:
        raise MissingStyleGateDependencies(str(import_error)) from import_error
    language_factories = {
        "kotlin": tree_sitter_kotlin.language,
        "rust": tree_sitter_rust.language,
        "typescript": tree_sitter_typescript.language_typescript,
        "tsx": tree_sitter_typescript.language_tsx,
        "javascript": tree_sitter_javascript.language,
        "html": tree_sitter_html.language,
        "css": tree_sitter_css.language,
        "scss": tree_sitter_scss.language,
        "xml": tree_sitter_xml.language_xml,
    }
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return tree_sitter.Language(language_factories[language_name]())


def parse_source(language_name: str, source_bytes: bytes):
    tree_sitter = import_tree_sitter()
    parser = tree_sitter.Parser(load_tree_sitter_language(language_name))
    return parser.parse(source_bytes)


def iterate_nodes(root_node):
    pending_nodes = [root_node]
    while pending_nodes:
        current_node = pending_nodes.pop()
        yield current_node
        pending_nodes.extend(reversed(current_node.children))


def node_text(node, source_bytes: bytes) -> str:
    return source_bytes[node.start_byte:node.end_byte].decode("utf-8", errors="replace")


def summarize_text(text: str) -> str:
    single_line_text = " ".join(text.split())
    return single_line_text if len(single_line_text) <= 70 else single_line_text[:67] + "..."


def find_comment_violations(file_path: Path, language_name: str, source_bytes: bytes) -> list:
    if language_name == "python":
        return find_python_comment_violations(file_path, source_bytes)
    comment_node_types = COMMENT_NODE_TYPES_BY_LANGUAGE[language_name]
    syntax_tree = parse_source(language_name, source_bytes)
    return [
        StyleViolation(
            file_path=file_path,
            line_number=node.start_point[0] + 1,
            column_number=node.start_point[1] + 1,
            rule_name="no-comments",
            description=f"Remove this comment; documentation belongs in docs/: {summarize_text(node_text(node, source_bytes))}",
            blocking=True,
        )
        for node in iterate_nodes(syntax_tree.root_node)
        if node.type in comment_node_types
    ]


def find_python_comment_violations(file_path: Path, source_bytes: bytes) -> list:
    violations = []
    token_stream = tokenize.tokenize(io.BytesIO(source_bytes).readline)
    try:
        for token in token_stream:
            if token.type == tokenize.COMMENT:
                violations.append(
                    StyleViolation(
                        file_path=file_path,
                        line_number=token.start[0],
                        column_number=token.start[1] + 1,
                        rule_name="no-comments",
                        description=f"Remove this comment: {summarize_text(token.string)}",
                        blocking=True,
                    )
                )
    except (tokenize.TokenError, SyntaxError):
        return violations
    return violations


def split_identifier_into_words(identifier_text: str) -> list:
    words = []
    for identifier_part in IDENTIFIER_SEPARATOR_PATTERN.split(identifier_text):
        words.extend(word.lower() for word in WORD_PATTERN.findall(identifier_part))
    return words


def collect_identifier_nodes(node) -> list:
    if node.type in IDENTIFIER_NODE_TYPES:
        return [node]
    return [descendant for descendant in iterate_nodes(node) if descendant.type in IDENTIFIER_NODE_TYPES]


def collect_declared_name_nodes(language_name: str, syntax_tree) -> list:
    name_fields = DECLARATION_NAME_FIELDS_BY_LANGUAGE.get(language_name, {})
    first_identifier_parents = DECLARATION_FIRST_IDENTIFIER_CHILD_BY_LANGUAGE.get(language_name, set())
    multiple_name_fields = MULTIPLE_NAME_FIELDS_BY_LANGUAGE.get(language_name, {})
    declared_name_nodes = []
    for node in iterate_nodes(syntax_tree.root_node):
        if node.type in name_fields:
            named_child = node.child_by_field_name(name_fields[node.type])
            if named_child is not None:
                declared_name_nodes.extend(collect_identifier_nodes(named_child))
        if node.type in first_identifier_parents:
            declared_name_nodes.extend(child for child in node.children if child.type == "identifier")
        if node.type in multiple_name_fields:
            declared_name_nodes.extend(node.children_by_field_name(multiple_name_fields[node.type]))
    return declared_name_nodes


def describe_naming_problem(identifier_text: str, configuration: dict):
    if identifier_text in configuration.get("allowedIdentifiers", []):
        return None
    if len(identifier_text) == 1 and not configuration["singleLetterNamesAllowed"]:
        return f"'{identifier_text}' is a single-letter name; use a full descriptive name"
    allowed_words = set(configuration["allowedWords"])
    banned_abbreviations = configuration["bannedAbbreviations"]
    for word in split_identifier_into_words(identifier_text):
        if word in allowed_words:
            continue
        if word in banned_abbreviations:
            return f"'{identifier_text}' contains the abbreviation '{word}'; use '{banned_abbreviations[word]}'"
    return None


def find_naming_violations(file_path: Path, language_name: str, source_bytes: bytes, configuration: dict) -> list:
    if language_name not in configuration["namingCheckedLanguages"]:
        return []
    syntax_tree = parse_source(language_name, source_bytes)
    violations = []
    reported_positions = set()
    for name_node in collect_declared_name_nodes(language_name, syntax_tree):
        position = (name_node.start_point[0], name_node.start_point[1])
        if position in reported_positions:
            continue
        reported_positions.add(position)
        problem_description = describe_naming_problem(node_text(name_node, source_bytes), configuration)
        if problem_description is not None:
            violations.append(
                StyleViolation(
                    file_path=file_path,
                    line_number=position[0] + 1,
                    column_number=position[1] + 1,
                    rule_name="full-names",
                    description=problem_description,
                    blocking=False,
                )
            )
    if language_name == "kotlin":
        violations.extend(find_implicit_lambda_parameter_violations(file_path, syntax_tree, source_bytes))
    return violations


def find_implicit_lambda_parameter_violations(file_path: Path, syntax_tree, source_bytes: bytes) -> list:
    return [
        StyleViolation(
            file_path=file_path,
            line_number=node.start_point[0] + 1,
            column_number=node.start_point[1] + 1,
            rule_name="no-implicit-it",
            description="Replace the implicit 'it' with a named lambda parameter",
            blocking=True,
        )
        for node in iterate_nodes(syntax_tree.root_node)
        if node.type == "identifier" and node_text(node, source_bytes) == "it"
    ]


def relative_posix_path(file_path: Path, repository_root: Path) -> str:
    try:
        return file_path.resolve().relative_to(repository_root.resolve()).as_posix()
    except ValueError:
        return file_path.as_posix()


def is_excluded(file_path: Path, repository_root: Path, configuration: dict) -> bool:
    relative_path = relative_posix_path(file_path, repository_root)
    candidate_paths = (relative_path, "/" + relative_path)
    return any(
        fnmatch.fnmatchcase(candidate_path, excluded_pattern)
        for excluded_pattern in configuration["excludedPathPatterns"]
        for candidate_path in candidate_paths
    )


def detect_language(file_path: Path, configuration: dict):
    return configuration["checkedExtensions"].get(file_path.suffix.lower())


def classify_file(file_path: Path, repository_root: Path, configuration: dict) -> str:
    if detect_language(file_path, configuration) is None or not file_path.is_file():
        return FILE_CLASSIFICATION_IGNORED
    if is_excluded(file_path, repository_root, configuration):
        return FILE_CLASSIFICATION_EXCLUDED
    return FILE_CLASSIFICATION_CHECKED


def check_file(file_path: Path, repository_root: Path, configuration: dict, include_naming: bool) -> list:
    if classify_file(file_path, repository_root, configuration) != FILE_CLASSIFICATION_CHECKED:
        return []
    language_name = detect_language(file_path, configuration)
    source_bytes = file_path.read_bytes()
    violations = find_comment_violations(file_path, language_name, source_bytes)
    if include_naming:
        violations.extend(find_naming_violations(file_path, language_name, source_bytes, configuration))
    return violations


def run_git_command(arguments: list, working_directory: Path):
    completed_process = subprocess.run(
        ["git", *arguments],
        cwd=working_directory,
        capture_output=True,
        text=True,
        check=False,
    )
    return completed_process.stdout.strip() if completed_process.returncode == 0 else None


def find_repository_root(working_directory: Path) -> Path:
    repository_root_text = run_git_command(["rev-parse", "--show-toplevel"], working_directory)
    return Path(repository_root_text) if repository_root_text else working_directory


def find_merge_base(repository_root: Path, configuration: dict):
    integration_branch = os.environ.get(
        configuration["integrationBranchEnvironmentVariable"],
        configuration["defaultIntegrationBranch"],
    )
    for candidate_reference in (integration_branch, f"origin/{integration_branch}"):
        merge_base = run_git_command(["merge-base", "HEAD", candidate_reference], repository_root)
        if merge_base:
            return merge_base
    return None


def list_changed_files(repository_root: Path, configuration: dict) -> list:
    merge_base = find_merge_base(repository_root, configuration)
    diff_reference = merge_base if merge_base else "HEAD"
    changed_output = run_git_command(["diff", "--name-only", "--diff-filter=ACMR", diff_reference], repository_root) or ""
    untracked_output = run_git_command(["ls-files", "--others", "--exclude-standard"], repository_root) or ""
    relative_paths = {line for line in (changed_output + "\n" + untracked_output).splitlines() if line.strip()}
    return sorted(repository_root / relative_path for relative_path in relative_paths)


def list_tracked_files(repository_root: Path) -> list:
    tracked_output = run_git_command(["ls-files"], repository_root) or ""
    return sorted(repository_root / line for line in tracked_output.splitlines() if line.strip())


def read_hook_payload() -> dict:
    raw_payload = sys.stdin.read()
    if not raw_payload.strip():
        return {}
    try:
        return json.loads(raw_payload)
    except json.JSONDecodeError:
        return {}


def report(violations: list, repository_root: Path, heading: str) -> None:
    print(heading, file=sys.stderr)
    for violation in violations:
        print(violation.render(repository_root), file=sys.stderr)


def missing_dependency_message() -> str:
    return (
        "Style gate dependencies are missing. Install them with: "
        f"python3 -m pip install -r {REQUIREMENTS_FILE_PATH.as_posix()}"
    )


def handle_post_tool_use(configuration: dict) -> int:
    hook_payload = read_hook_payload()
    tool_input = hook_payload.get("tool_input") or {}
    edited_file_text = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not edited_file_text:
        return EXIT_CODE_SUCCESS
    edited_file_path = Path(edited_file_text)
    working_directory = Path(hook_payload.get("cwd") or edited_file_path.parent)
    repository_root = find_repository_root(working_directory if working_directory.exists() else Path.cwd())
    violations = check_file(edited_file_path, repository_root, configuration, include_naming=True)
    if not violations:
        return EXIT_CODE_SUCCESS
    report(violations, repository_root, "WDT style gate found problems in the file you just edited. Fix them now:")
    return EXIT_CODE_FEEDBACK_FOR_CLAUDE


def load_lane_path_prefixes(agent_type: str):
    if not AGENT_LANES_FILE_PATH.exists():
        return None
    with AGENT_LANES_FILE_PATH.open(encoding="utf-8") as agent_lanes_file:
        return json.load(agent_lanes_file)["writablePathPrefixesByAgentType"].get(agent_type)


def is_inside_scope(file_path: Path, repository_root: Path, scope_path_prefixes) -> bool:
    if scope_path_prefixes is None:
        return True
    relative_path = relative_posix_path(file_path, repository_root)
    return any(
        relative_path == scope_path_prefix.rstrip("/") or relative_path.startswith(scope_path_prefix.rstrip("/") + "/")
        for scope_path_prefix in scope_path_prefixes
    )


def handle_subagent_stop(configuration: dict) -> int:
    hook_payload = read_hook_payload()
    if hook_payload.get("stop_hook_active"):
        return EXIT_CODE_SUCCESS
    repository_root = find_repository_root(Path(hook_payload.get("cwd") or Path.cwd()))
    lane_path_prefixes = load_lane_path_prefixes(hook_payload.get("agent_type", ""))
    violations = [
        violation
        for changed_file_path in list_changed_files(repository_root, configuration)
        if is_inside_scope(changed_file_path, repository_root, lane_path_prefixes)
        for violation in check_file(changed_file_path, repository_root, configuration, include_naming=True)
    ]
    blocking_violations = [violation for violation in violations if violation.blocking]
    if not blocking_violations:
        return EXIT_CODE_SUCCESS
    report(violations, repository_root, "WDT style gate: fix these problems before you finish (comments and implicit 'it' are not allowed):")
    return EXIT_CODE_FEEDBACK_FOR_CLAUDE


def describe_clean_run(checked_file_count: int, excluded_file_count: int) -> str:
    summary = (
        f"WDT style gate: {checked_file_count} files checked, "
        f"{excluded_file_count} skipped by exclusions, no problems found."
    )
    if checked_file_count == 0 and excluded_file_count > 0:
        return summary + " Every source file in scope is excluded, so nothing was checked."
    return summary


def handle_check(configuration: dict, arguments: list) -> int:
    repository_root = find_repository_root(Path.cwd())
    include_naming = "--no-naming" not in arguments
    path_arguments = [argument for argument in arguments if not argument.startswith("--")]
    scope_path_prefixes = [argument.split("=", 1)[1] for argument in arguments if argument.startswith("--scope=")] or None
    if "--all" in arguments:
        candidate_files = list_tracked_files(repository_root)
    elif "--changed" in arguments:
        candidate_files = list_changed_files(repository_root, configuration)
    else:
        candidate_files = [Path(path_argument).resolve() for path_argument in path_arguments]
    candidate_files = [
        candidate_file for candidate_file in candidate_files if is_inside_scope(candidate_file, repository_root, scope_path_prefixes)
    ]
    classifications = [classify_file(candidate_file, repository_root, configuration) for candidate_file in candidate_files]
    checked_file_count = classifications.count(FILE_CLASSIFICATION_CHECKED)
    excluded_file_count = classifications.count(FILE_CLASSIFICATION_EXCLUDED)
    violations = [
        violation
        for candidate_file in candidate_files
        for violation in check_file(candidate_file, repository_root, configuration, include_naming)
    ]
    if not violations:
        print(describe_clean_run(checked_file_count, excluded_file_count))
        return EXIT_CODE_SUCCESS
    report(violations, repository_root, f"WDT style gate: {len(violations)} problems found:")
    return EXIT_CODE_VIOLATIONS_FOR_CONTINUOUS_INTEGRATION


def main(arguments: list) -> int:
    configuration = load_configuration()
    command_name = arguments[0] if arguments else "check"
    command_handlers = {
        "post-tool-use": lambda: handle_post_tool_use(configuration),
        "subagent-stop": lambda: handle_subagent_stop(configuration),
        "check": lambda: handle_check(configuration, arguments[1:]),
    }
    if command_name not in command_handlers:
        print(f"Unknown command '{command_name}'. Use one of: {', '.join(command_handlers)}", file=sys.stderr)
        return EXIT_CODE_VIOLATIONS_FOR_CONTINUOUS_INTEGRATION
    try:
        return command_handlers[command_name]()
    except MissingStyleGateDependencies:
        print(missing_dependency_message(), file=sys.stderr)
        if command_name == "post-tool-use":
            return EXIT_CODE_FEEDBACK_FOR_CLAUDE
        if command_name == "subagent-stop":
            print("WDT style gate WARNING: the parser is missing, so the check stopped early and the agent was allowed to finish.", file=sys.stderr)
            return EXIT_CODE_SUCCESS
        return EXIT_CODE_MISSING_DEPENDENCIES


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
