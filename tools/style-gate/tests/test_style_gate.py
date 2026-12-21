import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

STYLE_GATE_PATH = Path(__file__).resolve().parents[1] / "style_gate.py"
STYLE_GATE_MODULE_NAME = "style_gate_under_test"


def load_style_gate_module():
    module_specification = importlib.util.spec_from_file_location(STYLE_GATE_MODULE_NAME, STYLE_GATE_PATH)
    style_gate_module = importlib.util.module_from_spec(module_specification)
    sys.modules[STYLE_GATE_MODULE_NAME] = style_gate_module
    module_specification.loader.exec_module(style_gate_module)
    return style_gate_module


style_gate = load_style_gate_module()

CLEAN_RUST_SOURCE = "fn main() {}\n"
COMMENTED_RUST_SOURCE = "fn main() {}\n// a comment\n"


def parser_is_installed() -> bool:
    style_gate.append_local_packages_directory_to_search_path()
    try:
        import tree_sitter
        import tree_sitter_rust
    except ImportError:
        return False
    return tree_sitter is not None and tree_sitter_rust is not None


class StyleGateCase(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.repository_root = Path(temporary_directory.name).resolve()
        repository_root_patch = mock.patch.object(style_gate, "find_repository_root", return_value=self.repository_root)
        repository_root_patch.start()
        self.addCleanup(repository_root_patch.stop)
        search_path_patch = mock.patch.object(sys, "path", list(sys.path))
        search_path_patch.start()
        self.addCleanup(search_path_patch.stop)

    def write_file(self, relative_path: str, content: str) -> Path:
        file_path = self.repository_root / relative_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return file_path

    def run_main(self, arguments: list, standard_input: str = ""):
        standard_output = io.StringIO()
        standard_error = io.StringIO()
        with contextlib.redirect_stdout(standard_output), contextlib.redirect_stderr(standard_error):
            with mock.patch.object(sys, "stdin", io.StringIO(standard_input)):
                exit_code = style_gate.main(arguments)
        return exit_code, standard_output.getvalue(), standard_error.getvalue()

    def hook_payload(self, file_path: Path) -> str:
        return json.dumps({"tool_input": {"file_path": str(file_path)}, "cwd": str(self.repository_root)})


class MissingParserTest(StyleGateCase):
    def setUp(self):
        super().setUp()
        missing_parser_patch = mock.patch.dict(sys.modules, {"tree_sitter": None})
        missing_parser_patch.start()
        self.addCleanup(missing_parser_patch.stop)
        self.rust_file_path = self.write_file("source/main.rs", CLEAN_RUST_SOURCE)

    def test_parse_source_raises_the_dedicated_exception(self):
        with self.assertRaises(style_gate.MissingStyleGateDependencies):
            style_gate.parse_source("rust", CLEAN_RUST_SOURCE.encode("utf-8"))

    def test_check_exits_with_the_missing_dependencies_code_and_the_install_message(self):
        exit_code, _, standard_error = self.run_main(["check", str(self.rust_file_path)])
        self.assertEqual(style_gate.EXIT_CODE_MISSING_DEPENDENCIES, exit_code)
        self.assertIn("Style gate dependencies are missing. Install them with: python3 -m pip install -r", standard_error)
        self.assertNotIn("Traceback", standard_error)

    def test_post_tool_use_blocks_the_edit_with_the_message_on_standard_error(self):
        exit_code, standard_output, standard_error = self.run_main(
            ["post-tool-use"], self.hook_payload(self.rust_file_path)
        )
        self.assertEqual(style_gate.EXIT_CODE_FEEDBACK_FOR_CLAUDE, exit_code)
        self.assertEqual("", standard_output)
        self.assertIn("Style gate dependencies are missing", standard_error)
        self.assertNotIn("Traceback", standard_error)

    def test_post_tool_use_still_passes_an_edit_of_an_excluded_file(self):
        excluded_file_path = self.write_file("spikes/main.rs", CLEAN_RUST_SOURCE)
        exit_code, _, standard_error = self.run_main(["post-tool-use"], self.hook_payload(excluded_file_path))
        self.assertEqual(style_gate.EXIT_CODE_SUCCESS, exit_code)
        self.assertEqual("", standard_error)

    def test_subagent_stop_exits_zero_and_warns_that_nothing_was_checked(self):
        with mock.patch.object(style_gate, "list_changed_files", return_value=[self.rust_file_path]):
            exit_code, _, standard_error = self.run_main(
                ["subagent-stop"], json.dumps({"cwd": str(self.repository_root)})
            )
        self.assertEqual(style_gate.EXIT_CODE_SUCCESS, exit_code)
        self.assertIn("the check stopped early", standard_error)
        self.assertIn("Style gate dependencies are missing", standard_error)
        self.assertNotIn("Traceback", standard_error)


    def test_a_python_comment_is_found_without_the_parser(self):
        commented_path = self.write_file("source/commented.py", "value = 1  # a comment\n")
        exit_code, _, standard_error = self.run_main(["check", str(commented_path)])
        self.assertEqual(style_gate.EXIT_CODE_VIOLATIONS_FOR_CONTINUOUS_INTEGRATION, exit_code)
        self.assertIn("[no-comments]", standard_error)

class LocalPackagesDirectoryTest(StyleGateCase):
    def setUp(self):
        super().setUp()
        self.local_packages_directory = self.repository_root / "local-packages"
        directory_patch = mock.patch.object(style_gate, "LOCAL_PACKAGES_DIRECTORY_PATH", self.local_packages_directory)
        directory_patch.start()
        self.addCleanup(directory_patch.stop)

    def test_an_existing_folder_is_put_at_the_end_of_the_search_path_once(self):
        self.local_packages_directory.mkdir()
        style_gate.append_local_packages_directory_to_search_path()
        style_gate.append_local_packages_directory_to_search_path()
        self.assertEqual(str(self.local_packages_directory), sys.path[-1])
        self.assertEqual(1, sys.path.count(str(self.local_packages_directory)))

    def test_an_absent_folder_leaves_the_search_path_unchanged(self):
        search_path_before = list(sys.path)
        style_gate.append_local_packages_directory_to_search_path()
        self.assertEqual(search_path_before, sys.path)

    def test_the_parser_is_imported_from_the_folder(self):
        package_directory = self.local_packages_directory / "tree_sitter"
        package_directory.mkdir(parents=True)
        (package_directory / "__init__.py").write_text("MARKER = 'from the local folder'\n", encoding="utf-8")
        importlib.invalidate_caches()
        sys.path[:] = [entry for entry in sys.path if not (Path(entry) / "tree_sitter").exists()]
        with mock.patch.dict(sys.modules):
            sys.modules.pop("tree_sitter", None)
            imported_module = style_gate.import_tree_sitter()
        self.assertEqual("from the local folder", imported_module.MARKER)

    def test_an_absent_folder_still_fails_closed_without_the_parser(self):
        self.assertFalse(self.local_packages_directory.exists())
        with mock.patch.dict(sys.modules, {"tree_sitter": None}):
            with self.assertRaises(style_gate.MissingStyleGateDependencies):
                style_gate.import_tree_sitter()


class CheckedAndSkippedCountTest(StyleGateCase):
    def test_a_fully_excluded_scope_reports_zero_files_checked(self):
        first_excluded_path = self.write_file("spikes/first.rs", COMMENTED_RUST_SOURCE)
        second_excluded_path = self.write_file("spikes/nested/second.py", "# a comment\n")
        exit_code, standard_output, _ = self.run_main(["check", str(first_excluded_path), str(second_excluded_path)])
        self.assertEqual(style_gate.EXIT_CODE_SUCCESS, exit_code)
        self.assertIn("0 files checked, 2 skipped by exclusions, no problems found.", standard_output)
        self.assertIn("Every source file in scope is excluded, so nothing was checked.", standard_output)

    def test_a_partly_excluded_scope_counts_both_kinds_separately(self):
        checked_path = self.write_file("source/clean.py", "value = 1\n")
        excluded_path = self.write_file("spikes/first.rs", COMMENTED_RUST_SOURCE)
        exit_code, standard_output, _ = self.run_main(["check", str(checked_path), str(excluded_path)])
        self.assertEqual(style_gate.EXIT_CODE_SUCCESS, exit_code)
        self.assertIn("1 files checked, 1 skipped by exclusions, no problems found.", standard_output)
        self.assertNotIn("nothing was checked", standard_output)

    def test_files_of_unchecked_types_are_counted_in_neither_number(self):
        checked_path = self.write_file("source/clean.py", "value = 1\n")
        ignored_path = self.write_file("docs/notes.md", "# heading\n")
        _, standard_output, _ = self.run_main(["check", str(checked_path), str(ignored_path)])
        self.assertIn("1 files checked, 0 skipped by exclusions, no problems found.", standard_output)


class ParserPresentTest(StyleGateCase):
    def setUp(self):
        super().setUp()
        if not parser_is_installed():
            sys.stderr.write("SKIPPED ParserPresentTest: tree_sitter is not installed; CI installs it\n")
            self.skipTest("tree_sitter is not installed; CI installs it")

    def test_a_comment_in_a_rust_file_is_found(self):
        commented_path = self.write_file("source/commented.rs", COMMENTED_RUST_SOURCE)
        exit_code, _, standard_error = self.run_main(["check", str(commented_path)])
        self.assertEqual(style_gate.EXIT_CODE_VIOLATIONS_FOR_CONTINUOUS_INTEGRATION, exit_code)
        self.assertIn("commented.rs:2:1: [no-comments]", standard_error)

    def test_a_clean_rust_file_is_counted_as_checked(self):
        clean_path = self.write_file("source/clean.rs", CLEAN_RUST_SOURCE)
        exit_code, standard_output, _ = self.run_main(["check", str(clean_path)])
        self.assertEqual(style_gate.EXIT_CODE_SUCCESS, exit_code)
        self.assertIn("1 files checked, 0 skipped by exclusions, no problems found.", standard_output)


if __name__ == "__main__":
    unittest.main()
