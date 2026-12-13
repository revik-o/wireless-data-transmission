import json
import os
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

GUARD_DIRECTORY = Path(__file__).resolve().parent
CONFIGURATION_FILE_PATH = GUARD_DIRECTORY / "configuration.json"
AGENT_LANES_FILE_PATH = GUARD_DIRECTORY.parent / "agent-lanes.json"
EXIT_CODE_ALLOW = 0
EXIT_CODE_BLOCK = 2
POLICY_PREFIX = "WDT branch policy: "
GUARD_SWITCH_ENVIRONMENT_VARIABLE = "WDT_BRANCH_GUARD"

SHELL_OPERATOR_CHARACTERS = set("();<>|&")
COMMAND_WRAPPERS = {"sudo", "command", "exec", "time", "nohup", "env", "nice", "xargs", "builtin", "timeout"}
SHELL_INTERPRETERS = {"bash", "sh", "zsh", "dash"}
DIRECTORY_CHANGING_COMMANDS = {"cd", "pushd"}
GIT_EXECUTABLE_NAMES = {"git", "git.exe"}
GITHUB_EXECUTABLE_NAMES = {"gh", "gh.exe"}
PYTHON_EXECUTABLE_NAMES = {"python", "python3", "py", "python.exe", "python3.exe", "py.exe"}
GUARD_SCRIPT_NAMES = {"branch_guard.py", "style_gate.py"}
READ_ONLY_EXECUTABLES = {"cat", "head", "tail", "less", "more", "grep", "rg", "ls", "wc", "diff", "stat", "file", "echo", "printf", "jq", "test", "["}
ENVIRONMENT_ASSIGNMENT_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
COMMAND_SUBSTITUTION_PATTERN = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
GIT_GLOBAL_OPTIONS_WITH_VALUE = {"-C", "-c", "--namespace", "--exec-path", "--config-env"}

GIT_READ_ONLY_SUBCOMMANDS = {
    "status", "diff", "log", "show", "rev-parse", "merge-base", "ls-files", "ls-tree", "blame", "grep",
    "describe", "shortlog", "reflog", "cat-file", "for-each-ref", "show-ref", "name-rev", "check-ignore",
    "rev-list", "whatchanged", "format-patch", "archive", "count-objects", "version", "help", "var",
    "fsck", "verify-commit", "range-diff", "difftool", "check-attr", "clone",
}
GIT_PATH_CHANGING_SUBCOMMANDS = {"add", "rm", "mv", "restore"}
GIT_MAINTENANCE_SUBCOMMANDS = {"apply", "gc", "lfs"}
GIT_HISTORY_CHANGING_SUBCOMMANDS = {"commit", "push", "pull"}
GIT_PATH_CHECKED_SUBCOMMANDS = GIT_PATH_CHANGING_SUBCOMMANDS | {"checkout", "reset", "commit"}
PATH_OPTIONS_WITH_VALUE_BY_SUBCOMMAND = {"restore": {"--source", "-s"}, "add": {"--chmod"}}
WHOLE_TREE_ADD_OPTIONS = {"-A", "--all", "-u", "--update"}
FORBIDDEN_PUSH_OPTIONS = {
    "--force", "-f", "--force-with-lease", "--force-if-includes", "--all", "--mirror", "--tags",
    "--delete", "-d", "--prune", "--follow-tags",
}
BRANCH_LISTING_OPTIONS = {
    "--show-current", "-a", "--all", "-r", "--remotes", "-v", "-vv", "--verbose", "--list", "-l",
    "--contains", "--no-contains", "--merged", "--no-merged", "--points-at", "--sort", "--format",
    "--column", "--no-column", "--color", "--no-color", "--ignore-case", "--abbrev", "--no-abbrev",
}
BRANCH_PATTERN_OPTIONS = {"--list", "-l", "--contains", "--no-contains", "--merged", "--no-merged", "--points-at"}
CONFIGURATION_READ_OPTIONS = {"--get", "--get-all", "--get-regexp", "--list", "-l", "--show-origin", "--show-scope"}
GITHUB_READ_COMMAND_NAMES = {"view", "list", "diff", "checks", "status", "watch", "download"}
GITHUB_READ_COMMAND_GROUPS = {"search", "help", "version", "--version", "browse"}


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str = ""


@dataclass(frozen=True)
class BranchPolicy:
    integration_branch: str
    remote_name: str
    promotion_target_branches: tuple
    project_root: Path
    protected_path_prefixes: tuple
    protected_path_patterns: tuple
    committing_agent_types: frozenset
    writable_path_prefixes_by_agent_type: dict


@dataclass(frozen=True)
class CommandContext:
    working_directory: Path
    agent_type: str


ALLOW = PolicyDecision(allowed=True)


def block(reason: str) -> PolicyDecision:
    return PolicyDecision(allowed=False, reason=reason)


def run_git(arguments: list, working_directory: Path):
    completed_process = subprocess.run(
        ["git", "-C", str(working_directory), *arguments],
        capture_output=True,
        text=True,
        check=False,
    )
    return completed_process.stdout.strip() if completed_process.returncode == 0 else None


def nearest_existing_directory(candidate_path: Path) -> Path:
    current_path = candidate_path
    while not current_path.exists() and current_path != current_path.parent:
        current_path = current_path.parent
    return current_path if current_path.is_dir() else current_path.parent


@lru_cache(maxsize=64)
def repository_root_of(directory_text: str):
    root_text = run_git(["rev-parse", "--show-toplevel"], Path(directory_text))
    return Path(root_text).resolve() if root_text else None


@lru_cache(maxsize=64)
def current_branch_of(directory_text: str) -> str:
    return run_git(["rev-parse", "--abbrev-ref", "HEAD"], Path(directory_text)) or ""


def is_project_repository(directory: Path, policy: BranchPolicy) -> bool:
    repository_root = repository_root_of(str(nearest_existing_directory(directory)))
    return repository_root is not None and repository_root == policy.project_root


def branch_of(directory: Path) -> str:
    return current_branch_of(str(nearest_existing_directory(directory)))


def project_relative_path(absolute_path: Path, policy: BranchPolicy):
    try:
        relative_text = absolute_path.relative_to(policy.project_root).as_posix()
    except ValueError:
        return None
    return relative_text or "."


def is_under_prefix(relative_path: str, path_prefix: str) -> bool:
    stem = path_prefix.rstrip("/")
    return relative_path == stem or relative_path.startswith(stem + "/")


def is_protected_path(relative_path: str, policy: BranchPolicy) -> bool:
    return any(is_under_prefix(relative_path, protected_prefix) for protected_prefix in policy.protected_path_prefixes)


def may_change_history(agent_type: str, policy: BranchPolicy) -> bool:
    return not agent_type or agent_type in policy.committing_agent_types


def wrong_branch_decision(current_branch: str, policy: BranchPolicy) -> PolicyDecision:
    return block(
        f"agents work only on '{policy.integration_branch}', but the checkout is on '{current_branch or 'a detached HEAD'}'. "
        f"Run 'git switch {policy.integration_branch}' first."
    )


def history_reserved_decision() -> PolicyDecision:
    return block("only the orchestrator commits, pushes and pulls. Report your changed paths to the orchestrator instead.")


def evaluate_agent_write(relative_path: str, agent_type: str, policy: BranchPolicy) -> PolicyDecision:
    if not agent_type:
        return ALLOW
    if is_protected_path(relative_path, policy):
        return block(f"'{relative_path}' is protected. Only the owner changes it.")
    lane_prefixes = policy.writable_path_prefixes_by_agent_type.get(agent_type)
    if lane_prefixes is None or any(is_under_prefix(relative_path, lane_prefix) for lane_prefix in lane_prefixes):
        return ALLOW
    lane_description = ", ".join(lane_prefixes) if lane_prefixes else "no paths, you are read-only"
    return block(f"'{relative_path}' is outside your lane ({lane_description}). Report the needed change to the orchestrator instead.")


def evaluate_path_changes(path_texts: list, context: CommandContext, policy: BranchPolicy) -> PolicyDecision:
    for path_text in path_texts:
        absolute_path = (context.working_directory / os.path.expanduser(path_text)).resolve()
        relative_path = project_relative_path(absolute_path, policy)
        if relative_path is None:
            continue
        decision = evaluate_agent_write(relative_path, context.agent_type, policy)
        if not decision.allowed:
            return decision
    return ALLOW


def positional_arguments(arguments: list) -> list:
    return [argument for argument in arguments if not argument.startswith("-")]


def option_value(arguments: list, option_names: set):
    for index, argument in enumerate(arguments):
        option_name, separator, attached_value = argument.partition("=")
        if option_name in option_names:
            if separator:
                return attached_value
            if index + 1 < len(arguments):
                return arguments[index + 1]
    return None


def path_arguments_of(subcommand: str, arguments: list) -> list:
    if "--" in arguments:
        return arguments[arguments.index("--") + 1:]
    if subcommand in {"commit", "checkout"}:
        return []
    options_with_value = PATH_OPTIONS_WITH_VALUE_BY_SUBCOMMAND.get(subcommand, set())
    collected_paths = []
    skip_next_argument = False
    for argument in arguments:
        if skip_next_argument:
            skip_next_argument = False
            continue
        if argument.startswith("-"):
            skip_next_argument = argument in options_with_value
            continue
        collected_paths.append(argument)
    if subcommand == "reset":
        return [path_text for path_text in collected_paths if path_text != "HEAD"]
    if subcommand == "add" and not collected_paths and any(argument in WHOLE_TREE_ADD_OPTIONS for argument in arguments):
        return [":/"]
    return collected_paths


def strip_reference_prefix(reference: str) -> str:
    return reference.removeprefix("refs/heads/")


def has_short_flag(arguments: list, flag_letter: str) -> bool:
    return any(
        argument.startswith("-") and not argument.startswith("--") and flag_letter in argument[1:]
        for argument in arguments
        if argument != "--"
    )


def evaluate_git_push(arguments: list, current_branch: str, policy: BranchPolicy) -> PolicyDecision:
    for argument in arguments:
        if argument.split("=", 1)[0] in FORBIDDEN_PUSH_OPTIONS:
            return block(f"'git push {argument}' is not allowed. Push only with 'git push origin {policy.integration_branch}'.")
    if current_branch != policy.integration_branch:
        return wrong_branch_decision(current_branch, policy)
    pushed_positions = positional_arguments(arguments)
    if not pushed_positions:
        return ALLOW
    if pushed_positions[0] != policy.remote_name:
        return block(f"push only to the '{policy.remote_name}' remote.")
    for refspec in pushed_positions[1:]:
        if refspec.startswith(("+", ":")):
            return block("forced or deleting refspecs are not allowed.")
        source_reference, separator, destination_reference = refspec.partition(":")
        target_reference = strip_reference_prefix(destination_reference if separator else source_reference)
        if target_reference == "HEAD":
            target_reference = current_branch
        if target_reference != policy.integration_branch:
            return block(f"pushing to '{target_reference}' is not allowed. Agents push only to '{policy.integration_branch}'.")
    return ALLOW


def evaluate_git_pull(arguments: list, current_branch: str, policy: BranchPolicy) -> PolicyDecision:
    if current_branch != policy.integration_branch:
        return wrong_branch_decision(current_branch, policy)
    pulled_positions = positional_arguments(arguments)
    if pulled_positions and pulled_positions[0] != policy.remote_name:
        return block(f"pull only from the '{policy.remote_name}' remote.")
    if any(strip_reference_prefix(reference) != policy.integration_branch for reference in pulled_positions[1:]):
        return block(f"pull only '{policy.integration_branch}'.")
    return ALLOW


def evaluate_git_fetch(arguments: list, current_branch: str, policy: BranchPolicy) -> PolicyDecision:
    if any(":" in refspec for refspec in positional_arguments(arguments)[1:]):
        return block("fetching into local branches is not allowed. Use 'git fetch origin' and read remote branches as origin/<name>.")
    return ALLOW


def evaluate_git_commit(arguments: list, current_branch: str, policy: BranchPolicy) -> PolicyDecision:
    if current_branch != policy.integration_branch:
        return wrong_branch_decision(current_branch, policy)
    if "--amend" in arguments:
        return block("amending commits is not allowed. Create a new commit.")
    if "--all" in arguments or has_short_flag(arguments, "a"):
        return block("'git commit -a' would include other lanes' work. Commit with an explicit path list.")
    if "--" not in arguments or arguments.index("--") == len(arguments) - 1:
        return block("commit with an explicit path list: git commit -m \"WP-<id>: <title>\" -- <paths>")
    return ALLOW


def evaluate_git_checkout(arguments: list, current_branch: str, policy: BranchPolicy) -> PolicyDecision:
    if any(argument in {"-b", "-B", "--orphan", "--detach"} for argument in arguments):
        return block("creating or detaching branches is not allowed.")
    if "--" in arguments:
        source_positions = positional_arguments(arguments[:arguments.index("--")])
        if source_positions not in ([], ["HEAD"]):
            return block("restore files only from the current branch. Use 'git restore <paths>'.")
        return ALLOW
    if positional_arguments(arguments) == [policy.integration_branch]:
        return ALLOW
    return block(
        f"switching away from '{policy.integration_branch}' is not allowed. "
        f"Use 'git restore <paths>' for files and 'git show <branch>:<path>' to read other branches."
    )


def evaluate_git_switch(arguments: list, current_branch: str, policy: BranchPolicy) -> PolicyDecision:
    creating_options = {"-c", "-C", "--create", "--force-create", "--orphan", "--detach", "-d"}
    if any(argument.split("=", 1)[0] in creating_options for argument in arguments):
        return block("creating or detaching branches is not allowed.")
    if positional_arguments(arguments) == [policy.integration_branch]:
        return ALLOW
    return block(f"agents may switch only to '{policy.integration_branch}'. Read other branches with 'git show <branch>:<path>'.")


def evaluate_git_branch(arguments: list, current_branch: str, policy: BranchPolicy) -> PolicyDecision:
    upstream_target = option_value(arguments, {"--set-upstream-to", "-u"})
    if upstream_target is not None:
        if upstream_target == f"{policy.remote_name}/{policy.integration_branch}":
            return ALLOW
        return block(f"the only allowed upstream is '{policy.remote_name}/{policy.integration_branch}'.")
    for argument in arguments:
        if argument.startswith("-") and argument.split("=", 1)[0] not in BRANCH_LISTING_OPTIONS:
            return block("creating, renaming, copying or deleting branches is not allowed.")
    if positional_arguments(arguments) and not any(argument.split("=", 1)[0] in BRANCH_PATTERN_OPTIONS for argument in arguments):
        return block("creating branches is not allowed. Agents work only on the integration branch.")
    return ALLOW


def evaluate_git_reset(arguments: list, current_branch: str, policy: BranchPolicy) -> PolicyDecision:
    if any(argument in {"--hard", "--soft", "--keep", "--merge", "--mixed"} for argument in arguments):
        return block("moving HEAD with 'git reset' is not allowed. Use 'git restore' for files.")
    arguments_before_paths = arguments[:arguments.index("--")] if "--" in arguments else arguments
    if positional_arguments(arguments_before_paths) not in ([], ["HEAD"]):
        return block("use 'git restore --staged <paths>' to unstage files.")
    return ALLOW


def allow_only_subcommand_forms(allowed_forms: set, message: str):
    def evaluate(arguments: list, current_branch: str, policy: BranchPolicy) -> PolicyDecision:
        first_argument = arguments[0] if arguments else ""
        return ALLOW if first_argument in allowed_forms else block(message)
    return evaluate


def evaluate_git_tag(arguments: list, current_branch: str, policy: BranchPolicy) -> PolicyDecision:
    if not arguments or any(argument in {"-l", "--list"} for argument in arguments):
        return ALLOW
    return block("tags are created by the owner when releasing from main.")


def evaluate_git_clean(arguments: list, current_branch: str, policy: BranchPolicy) -> PolicyDecision:
    if "-n" in arguments or "--dry-run" in arguments:
        return ALLOW
    return block("'git clean' can delete another lane's new files. Delete specific files instead.")


def evaluate_git_configuration(arguments: list, current_branch: str, policy: BranchPolicy) -> PolicyDecision:
    if any(argument.split("=", 1)[0] in CONFIGURATION_READ_OPTIONS for argument in arguments):
        return ALLOW
    return block("changing git configuration is the owner's job.")


def evaluate_unrestricted(arguments: list, current_branch: str, policy: BranchPolicy) -> PolicyDecision:
    return ALLOW


GIT_SUBCOMMAND_EVALUATORS = {
    "push": evaluate_git_push,
    "pull": evaluate_git_pull,
    "fetch": evaluate_git_fetch,
    "commit": evaluate_git_commit,
    "checkout": evaluate_git_checkout,
    "switch": evaluate_git_switch,
    "branch": evaluate_git_branch,
    "reset": evaluate_git_reset,
    "tag": evaluate_git_tag,
    "clean": evaluate_git_clean,
    "config": evaluate_git_configuration,
    "stash": allow_only_subcommand_forms({"list", "show"}, "stashing would also hide another lane's work."),
    "worktree": allow_only_subcommand_forms({"list", "prune"}, "git worktrees are not used. Agents work in the main checkout."),
    "merge": allow_only_subcommand_forms({"--abort"}, "merging other branches is not allowed."),
    "rebase": allow_only_subcommand_forms({"--abort"}, "rebasing is not allowed. If a pull stopped on a conflict, run 'git rebase --abort' and tell the owner."),
    "cherry-pick": allow_only_subcommand_forms({"--abort"}, "cherry-picking from other branches is not allowed."),
    "revert": allow_only_subcommand_forms({"--abort"}, "reverts are done as a new work package by the orchestrator."),
    "remote": allow_only_subcommand_forms({"", "-v", "show", "get-url"}, "changing remotes is not allowed."),
    **{subcommand: evaluate_unrestricted for subcommand in GIT_PATH_CHANGING_SUBCOMMANDS | GIT_MAINTENANCE_SUBCOMMANDS},
}


def evaluate_git(arguments: list, context: CommandContext, policy: BranchPolicy) -> PolicyDecision:
    remaining_arguments = list(arguments)
    effective_directory = context.working_directory
    while remaining_arguments and remaining_arguments[0].startswith("-"):
        global_option = remaining_arguments.pop(0)
        if global_option.startswith(("--git-dir", "--work-tree")):
            return block("redirecting git with --git-dir or --work-tree is not allowed.")
        if global_option in GIT_GLOBAL_OPTIONS_WITH_VALUE and remaining_arguments:
            option_argument = remaining_arguments.pop(0)
            if global_option == "-C":
                effective_directory = (effective_directory / option_argument).resolve()
    if not remaining_arguments or not is_project_repository(effective_directory, policy):
        return ALLOW
    subcommand, subcommand_arguments = remaining_arguments[0], remaining_arguments[1:]
    if subcommand in GIT_READ_ONLY_SUBCOMMANDS:
        return ALLOW
    evaluator = GIT_SUBCOMMAND_EVALUATORS.get(subcommand)
    if evaluator is None:
        return block(f"'git {subcommand}' is not on the allowed list. Ask the orchestrator if you need it.")
    if subcommand in GIT_HISTORY_CHANGING_SUBCOMMANDS and not may_change_history(context.agent_type, policy):
        return history_reserved_decision()
    decision = evaluator(subcommand_arguments, branch_of(effective_directory), policy)
    if not decision.allowed or subcommand not in GIT_PATH_CHECKED_SUBCOMMANDS:
        return decision
    path_context = replace(context, working_directory=effective_directory)
    if subcommand == "add" and path_arguments_of(subcommand, subcommand_arguments) == [":/"]:
        return evaluate_path_changes([str(policy.project_root)], path_context, policy)
    return evaluate_path_changes(path_arguments_of(subcommand, subcommand_arguments), path_context, policy)


def evaluate_pull_request_creation(arguments: list, context: CommandContext, policy: BranchPolicy) -> PolicyDecision:
    base_branch = option_value(arguments, {"--base", "-B"})
    head_branch = option_value(arguments, {"--head", "-H"}) or branch_of(context.working_directory)
    if base_branch in policy.promotion_target_branches and head_branch == policy.integration_branch:
        return ALLOW
    return block(
        f"the only pull request agents may open is the promotion request "
        f"'--base {policy.promotion_target_branches[0]} --head {policy.integration_branch}'."
    )


def evaluate_github_api(arguments: list) -> PolicyDecision:
    method = (option_value(arguments, {"-X", "--method"}) or "GET").upper()
    writes_fields = any(argument.split("=", 1)[0] in {"-f", "-F", "--field", "--raw-field", "--input"} for argument in arguments)
    if method != "GET" or writes_fields:
        return block("'gh api' is allowed for reading only.")
    return ALLOW


def evaluate_github_cli(arguments: list, context: CommandContext, policy: BranchPolicy) -> PolicyDecision:
    command_group = arguments[0] if arguments else ""
    command_name = arguments[1] if len(arguments) > 1 else ""
    if command_group == "api":
        return evaluate_github_api(arguments[1:])
    if command_group == "auth" and command_name != "status":
        return block("only 'gh auth status' is allowed.")
    if command_group == "pr" and command_name == "merge":
        return block("only the owner merges pull requests.")
    if command_group == "pr" and command_name == "review" and any(argument in {"--approve", "-a"} for argument in arguments):
        return block("agents never approve pull requests.")
    is_read_command = command_group in GITHUB_READ_COMMAND_GROUPS or command_name in GITHUB_READ_COMMAND_NAMES
    if not is_read_command and not may_change_history(context.agent_type, policy):
        return block("only the orchestrator changes anything on GitHub. Report what you need instead.")
    if command_group == "pr" and command_name in {"close", "reopen"}:
        return block("closing or reopening pull requests is the owner's decision.")
    if command_group == "pr" and command_name == "create":
        return evaluate_pull_request_creation(arguments[2:], context, policy)
    if command_group == "release" and not is_read_command:
        return block("releases are created by the owner from main.")
    if command_group == "repo" and command_name in {"edit", "delete", "rename", "archive", "unarchive", "sync", "set-default", "deploy-key"}:
        return block("changing repository settings is the owner's job.")
    if command_group in {"secret", "variable", "ruleset"} and not is_read_command:
        return block("secrets, variables and rulesets are managed by the owner.")
    if command_group == "workflow" and command_name in {"enable", "disable"}:
        return block("enabling or disabling workflows is the owner's job.")
    if command_group == "workflow" and command_name == "run" and option_value(arguments, {"--ref", "-r"}) not in {None, policy.integration_branch}:
        return block(f"workflows may run only on '{policy.integration_branch}'.")
    return ALLOW


def first_script_argument(arguments: list) -> str:
    script_arguments = positional_arguments(arguments)
    return script_arguments[0] if script_arguments else ""


def evaluate_other_executable(executable_name: str, segment: list, context: CommandContext, policy: BranchPolicy) -> PolicyDecision:
    if not context.agent_type or executable_name in READ_ONLY_EXECUTABLES:
        return ALLOW
    if executable_name in PYTHON_EXECUTABLE_NAMES and Path(first_script_argument(segment[1:])).name in GUARD_SCRIPT_NAMES:
        return ALLOW
    if any(protected_pattern.search(token) for token in segment for protected_pattern in policy.protected_path_patterns):
        return block(f"this command would touch a protected path ({', '.join(policy.protected_path_prefixes)}). Only the owner changes those.")
    return ALLOW


def tokenize_command(command_text: str) -> list:
    normalized_text = command_text.replace("`", " ; ").replace("\n", " ; ")
    lexer = shlex.shlex(normalized_text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    return list(lexer)


def split_into_segments(tokens: list) -> list:
    segments = []
    current_segment = []
    for token in tokens:
        if token and set(token) <= SHELL_OPERATOR_CHARACTERS:
            if current_segment:
                segments.append(current_segment)
            current_segment = []
        else:
            current_segment.append(token)
    if current_segment:
        segments.append(current_segment)
    return segments


def find_executable_index(segment: list) -> int:
    index = 0
    while index < len(segment):
        token = segment[index]
        if ENVIRONMENT_ASSIGNMENT_PATTERN.match(token) or Path(token).name in COMMAND_WRAPPERS or token.startswith("-"):
            index += 1
            continue
        return index
    return len(segment)


def evaluate_substituted_commands(command_text: str, context: CommandContext, policy: BranchPolicy, depth: int) -> PolicyDecision:
    for substitution_match in COMMAND_SUBSTITUTION_PATTERN.finditer(command_text):
        substituted_text = substitution_match.group(1) or substitution_match.group(2) or ""
        decision = evaluate_command(substituted_text, context, policy, depth + 1)
        if not decision.allowed:
            return decision
    return ALLOW


def evaluate_command(command_text: str, context: CommandContext, policy: BranchPolicy, depth: int = 0) -> PolicyDecision:
    if depth > 3:
        return ALLOW
    substitution_decision = evaluate_substituted_commands(command_text, context, policy, depth)
    if not substitution_decision.allowed:
        return substitution_decision
    try:
        segments = split_into_segments(tokenize_command(command_text))
    except ValueError:
        if re.search(r"\b(git|gh)\b", command_text):
            return block("the command could not be parsed. Write git and gh commands plainly, one per line.")
        return ALLOW
    current_context = context
    for segment in segments:
        executable_index = find_executable_index(segment)
        if executable_index >= len(segment):
            continue
        executable_name = Path(segment[executable_index]).name
        arguments = segment[executable_index + 1:]
        if executable_name in DIRECTORY_CHANGING_COMMANDS:
            target_text = arguments[0] if arguments else str(Path.home())
            current_context = replace(current_context, working_directory=(current_context.working_directory / os.path.expanduser(target_text)).resolve())
            continue
        if executable_name == "eval" or (executable_name in SHELL_INTERPRETERS and "-c" in arguments):
            nested_text = " ".join(arguments) if executable_name == "eval" else " ".join(arguments[arguments.index("-c") + 1:arguments.index("-c") + 2])
            decision = evaluate_command(nested_text, current_context, policy, depth + 1)
        elif executable_name in GIT_EXECUTABLE_NAMES:
            decision = evaluate_git(arguments, current_context, policy)
        elif executable_name in GITHUB_EXECUTABLE_NAMES:
            decision = evaluate_github_cli(arguments, current_context, policy)
        else:
            decision = evaluate_other_executable(executable_name, segment[executable_index:], current_context, policy)
        if not decision.allowed:
            return decision
    return ALLOW


def evaluate_file_edit(file_path_text: str, agent_type: str, policy: BranchPolicy) -> PolicyDecision:
    if not file_path_text:
        return ALLOW
    absolute_path = Path(file_path_text).expanduser().resolve()
    target_directory = nearest_existing_directory(absolute_path)
    if not is_project_repository(target_directory, policy):
        return ALLOW
    current_branch = branch_of(target_directory)
    if current_branch != policy.integration_branch:
        return wrong_branch_decision(current_branch, policy)
    relative_path = project_relative_path(absolute_path, policy)
    return ALLOW if relative_path is None else evaluate_agent_write(relative_path, agent_type, policy)


def compile_protected_path_pattern(protected_prefix: str):
    stem = re.escape(protected_prefix.rstrip("/"))
    return re.compile(r"(?:^|[\s/\\='\"(])" + stem + r"(?:[/\\'\"\s)]|$)")


def read_json_file(file_path: Path) -> dict:
    with file_path.open(encoding="utf-8") as json_file:
        return json.load(json_file)


def load_policy(fallback_directory: Path) -> BranchPolicy:
    configuration = read_json_file(CONFIGURATION_FILE_PATH)
    agent_lanes = read_json_file(AGENT_LANES_FILE_PATH)
    project_directory = Path(os.environ.get("CLAUDE_PROJECT_DIR") or fallback_directory).resolve()
    project_root = repository_root_of(str(nearest_existing_directory(project_directory))) or project_directory
    protected_path_prefixes = tuple(configuration["protectedPathPrefixes"])
    return BranchPolicy(
        integration_branch=os.environ.get(configuration["integrationBranchEnvironmentVariable"], configuration["defaultIntegrationBranch"]),
        remote_name=configuration["remoteName"],
        promotion_target_branches=tuple(configuration["promotionTargetBranches"]),
        project_root=project_root,
        protected_path_prefixes=protected_path_prefixes,
        protected_path_patterns=tuple(compile_protected_path_pattern(protected_prefix) for protected_prefix in protected_path_prefixes),
        committing_agent_types=frozenset(agent_lanes["committingAgentTypes"]),
        writable_path_prefixes_by_agent_type=agent_lanes["writablePathPrefixesByAgentType"],
    )


def is_guard_switched_off() -> bool:
    return os.environ.get(GUARD_SWITCH_ENVIRONMENT_VARIABLE, "").lower() == "off"


def read_hook_payload() -> dict:
    raw_payload = sys.stdin.read()
    try:
        return json.loads(raw_payload) if raw_payload.strip() else {}
    except json.JSONDecodeError:
        return {}


def handle_pre_tool_use() -> int:
    hook_payload = read_hook_payload()
    if is_guard_switched_off():
        return EXIT_CODE_ALLOW
    working_directory = Path(hook_payload.get("cwd") or Path.cwd())
    policy = load_policy(working_directory)
    agent_type = hook_payload.get("agent_type") or ""
    tool_name = hook_payload.get("tool_name", "")
    tool_input = hook_payload.get("tool_input") or {}
    if tool_name in {"Bash", "PowerShell"}:
        decision = evaluate_command(tool_input.get("command", ""), CommandContext(working_directory, agent_type), policy)
    else:
        decision = evaluate_file_edit(tool_input.get("file_path") or tool_input.get("notebook_path") or "", agent_type, policy)
    if decision.allowed:
        return EXIT_CODE_ALLOW
    print(POLICY_PREFIX + decision.reason, file=sys.stderr)
    return EXIT_CODE_BLOCK


def handle_session_start() -> int:
    hook_payload = read_hook_payload()
    working_directory = Path(hook_payload.get("cwd") or Path.cwd())
    policy = load_policy(working_directory)
    if is_guard_switched_off():
        print(f"WDT branch guard is OFF for this session ({GUARD_SWITCH_ENVIRONMENT_VARIABLE}=off). Agents must not be started in this session.")
        return EXIT_CODE_ALLOW
    current_branch = branch_of(policy.project_root)
    print(
        f"WDT branch policy: all agent work happens on '{policy.integration_branch}' only. "
        f"No other branches, no worktrees, no merges into main. Only the owner merges into main."
    )
    if current_branch != policy.integration_branch:
        print(f"WARNING: the checkout is on '{current_branch or 'a detached HEAD'}'. Run 'git switch {policy.integration_branch}' before doing anything else.")
    return EXIT_CODE_ALLOW


def handle_check(command_arguments: list) -> int:
    agent_type = next((argument.split("=", 1)[1] for argument in command_arguments if argument.startswith("--agent-type=")), "")
    command_words = [argument for argument in command_arguments if not argument.startswith("--agent-type=")]
    policy = load_policy(Path.cwd())
    decision = evaluate_command(" ".join(command_words), CommandContext(Path.cwd(), agent_type), policy)
    print("ALLOW" if decision.allowed else "BLOCK: " + decision.reason)
    return EXIT_CODE_ALLOW if decision.allowed else EXIT_CODE_BLOCK


def main(arguments: list) -> int:
    command_name = arguments[0] if arguments else ""
    if command_name == "pre-tool-use":
        return handle_pre_tool_use()
    if command_name == "session-start":
        return handle_session_start()
    if command_name == "check":
        return handle_check(arguments[1:])
    print("Usage: branch_guard.py pre-tool-use | session-start | check [--agent-type=<name>] <command>", file=sys.stderr)
    return EXIT_CODE_BLOCK


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
