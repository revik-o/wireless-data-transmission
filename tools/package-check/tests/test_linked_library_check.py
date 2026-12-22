import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from linked_library_check import check_binary, find_forbidden_libraries, find_forbidden_strings, main
from package_check import PackageCheckError


def needed_line(library: str) -> str:
    return f" 0x0000000000000001 (NEEDED)             Shared library: [{library}]"


def write_readelf_script(directory: Path, libraries: list[str], extra_lines: tuple[str, ...] = ()) -> str:
    script_path = directory / "readelf"
    dynamic_section = "\n".join(["Dynamic section at offset 0x1000 contains 3 entries:", *map(needed_line, libraries), *extra_lines])
    script_path.write_text(f"#!/bin/sh\ncat <<'READER_OUTPUT'\n{dynamic_section}\nREADER_OUTPUT\n", encoding="utf-8")
    script_path.chmod(script_path.stat().st_mode | stat.S_IEXEC)
    return str(script_path)


class FindForbiddenLibrariesTest(unittest.TestCase):
    def test_a_webview_and_toolkit_library_list_passes(self):
        self.assertEqual(find_forbidden_libraries(["libwebkit2gtk-4.1.so.0", "libgtk-3.so.0", "libdbus-1.so.3"]), [])

    def test_the_ayatana_appindicator_library_is_found(self):
        self.assertEqual(find_forbidden_libraries(["libgtk-3.so.0", "libayatana-appindicator3.so.1"]), ["libayatana-appindicator3.so.1"])

    def test_the_canonical_appindicator_library_is_found(self):
        self.assertEqual(find_forbidden_libraries(["libappindicator3.so.1"]), ["libappindicator3.so.1"])

    def test_a_dbusmenu_library_is_found_in_any_letter_case(self):
        self.assertEqual(find_forbidden_libraries(["libDbusMenu-gtk3.so.4"]), ["libDbusMenu-gtk3.so.4"])

    def test_an_ayatana_indicator_library_is_found(self):
        self.assertEqual(find_forbidden_libraries(["libayatana-indicator3.so.7"]), ["libayatana-indicator3.so.7"])


def write_binary(directory: Path, content: bytes = b"\x7fELF plain program text") -> Path:
    binary_path = directory / "wdt-desktop"
    binary_path.write_bytes(content)
    return binary_path


class FindForbiddenStringsTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix="wdt-linked-library-strings-test-"))
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)

    def test_a_binary_naming_a_library_it_could_open_at_run_time_is_found(self):
        binary_path = write_binary(self.directory, b"\x00libayatana-appindicator3.so.1\x00")

        self.assertEqual(find_forbidden_strings(binary_path), ["appindicator", "ayatana"])

    def test_a_dbusmenu_name_in_another_letter_case_is_found(self):
        binary_path = write_binary(self.directory, b"\x00LibDbusMenu-Glib.so.4\x00")

        self.assertEqual(find_forbidden_strings(binary_path), ["dbusmenu"])

    def test_a_binary_without_a_tray_library_name_passes(self):
        self.assertEqual(find_forbidden_strings(write_binary(self.directory)), [])

    def test_a_missing_binary_is_reported_as_a_failure(self):
        with self.assertRaises(PackageCheckError):
            find_forbidden_strings(self.directory / "missing")


class CheckBinaryTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix="wdt-linked-library-test-"))
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        self.binary_path = write_binary(self.directory)

    def test_a_binary_that_opens_an_appindicator_library_at_run_time_fails(self):
        readelf_command = write_readelf_script(self.directory, ["libgtk-3.so.0"])
        write_binary(self.directory, b"\x00libappindicator3.so.1\x00")

        failures = check_binary(self.binary_path, readelf_command)

        self.assertEqual(failures, ["wdt-desktop: the file contains the text appindicator, which a library opened at run time would need"])

    def test_a_binary_with_a_run_path_fails(self):
        extra_lines = (" 0x000000000000001d (RUNPATH)            Library runpath: [/opt/tray/lib]",)
        readelf_command = write_readelf_script(self.directory, ["libgtk-3.so.0"], extra_lines)

        failures = check_binary(self.binary_path, readelf_command)

        self.assertEqual(failures, ["wdt-desktop: RUNPATH sets the library search path /opt/tray/lib"])

    def test_a_binary_with_a_search_path_fails(self):
        extra_lines = (" 0x000000000000000f (RPATH)              Library rpath: [$ORIGIN/../lib]",)
        readelf_command = write_readelf_script(self.directory, ["libgtk-3.so.0"], extra_lines)

        failures = check_binary(self.binary_path, readelf_command)

        self.assertEqual(failures, ["wdt-desktop: RPATH sets the library search path $ORIGIN/../lib"])

    def test_the_reader_runs_with_the_c_locale(self):
        script_path = self.directory / "readelf"
        script_path.write_text(f'#!/bin/sh\nif [ "$LC_ALL" = C ]; then\n  echo \'{needed_line("libgtk-3.so.0")}\'\nfi\n', encoding="utf-8")
        script_path.chmod(script_path.stat().st_mode | stat.S_IEXEC)

        self.assertEqual(check_binary(self.binary_path, str(script_path)), [])

    def test_a_binary_linking_an_appindicator_library_fails(self):
        readelf_command = write_readelf_script(self.directory, ["libgtk-3.so.0", "libayatana-appindicator3.so.1"])

        failures = check_binary(self.binary_path, readelf_command)

        self.assertEqual(failures, ["wdt-desktop: NEEDED names libayatana-appindicator3.so.1"])

    def test_a_binary_linking_only_the_webview_stack_passes(self):
        readelf_command = write_readelf_script(self.directory, ["libwebkit2gtk-4.1.so.0", "libgtk-3.so.0", "libc.so.6"])

        self.assertEqual(check_binary(self.binary_path, readelf_command), [])

    def test_a_binary_without_a_needed_library_is_rejected(self):
        readelf_command = write_readelf_script(self.directory, [])

        with self.assertRaises(PackageCheckError):
            check_binary(self.binary_path, readelf_command)

    def test_a_missing_reader_command_is_reported_as_a_failure(self):
        with self.assertRaises(PackageCheckError):
            check_binary(self.binary_path, str(self.directory / "missing-readelf"))

    def test_the_real_reader_finds_the_libraries_of_a_system_binary(self):
        shell_path = Path(shutil.which("sh") or "/bin/sh").resolve()

        self.assertEqual(check_binary(shell_path, "readelf"), [])


class MainTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix="wdt-linked-library-main-test-"))
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        self.binary_path = write_binary(self.directory)

    def test_the_exit_code_is_one_for_a_forbidden_library(self):
        readelf_command = write_readelf_script(self.directory, ["libappindicator3.so.1"])

        self.assertEqual(main(["--readelf-command", readelf_command, str(self.binary_path)]), 1)

    def test_the_exit_code_is_zero_for_a_clean_binary(self):
        readelf_command = write_readelf_script(self.directory, ["libgtk-3.so.0"])

        self.assertEqual(main(["--readelf-command", readelf_command, str(self.binary_path)]), 0)

    def test_the_exit_code_is_one_when_the_reader_cannot_run(self):
        self.assertEqual(main(["--readelf-command", str(self.directory / "missing-readelf"), str(self.binary_path)]), 1)


if __name__ == "__main__":
    unittest.main()
