import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from package_check import PackageCheckError, check_package, find_forbidden_dependencies, main


def write_rpm_script(directory: Path, requires: str, recommends: str = "") -> str:
    script_path = directory / "rpm"
    script_path.write_text(
        "#!/bin/sh\n"
        'case "$*" in\n'
        f"  *--recommends*) cat <<'READER_OUTPUT'\n{recommends}\nREADER_OUTPUT\n;;\n"
        f"  *) cat <<'READER_OUTPUT'\n{requires}\nREADER_OUTPUT\n;;\n"
        "esac\n",
        encoding="utf-8",
    )
    script_path.chmod(script_path.stat().st_mode | stat.S_IEXEC)
    return str(script_path)


def build_debian_package(directory: Path, depends: str, recommends: str = "", pre_depends: str = "") -> Path:
    package_root = directory / "package-root"
    (package_root / "DEBIAN").mkdir(parents=True)
    optional_fields = "".join(
        f"{field}: {value}\n" for field, value in (("Recommends", recommends), ("Pre-Depends", pre_depends)) if value
    )
    control_text = textwrap.dedent(
        f"""\
        Package: scratch-package
        Version: 1.0
        Architecture: all
        Maintainer: Scratch <scratch@example.invalid>
        Description: scratch
        Depends: {depends}
        """
    )
    (package_root / "DEBIAN" / "control").write_text(control_text + optional_fields, encoding="utf-8")
    package_path = directory / "scratch.deb"
    subprocess.run(["dpkg-deb", "--build", str(package_root), str(package_path)], check=True, capture_output=True)
    return package_path


class FindForbiddenDependenciesTest(unittest.TestCase):
    def test_a_webview_and_toolkit_dependency_list_passes(self):
        self.assertEqual(find_forbidden_dependencies("libwebkit2gtk-4.1-0, libgtk-3-0"), [])

    def test_the_ayatana_appindicator_package_is_found(self):
        self.assertEqual(
            find_forbidden_dependencies("libwebkit2gtk-4.1-0, libayatana-appindicator3-1, libgtk-3-0"),
            ["libayatana-appindicator3-1"],
        )

    def test_the_canonical_appindicator_package_is_found(self):
        self.assertEqual(find_forbidden_dependencies("libappindicator3-1 (>= 12.10)"), ["libappindicator3-1 (>= 12.10)"])

    def test_a_dbusmenu_package_is_found_in_any_letter_case(self):
        self.assertEqual(find_forbidden_dependencies("LibDbusMenu-GTK3-4"), ["LibDbusMenu-GTK3-4"])

    def test_an_appindicator_alternative_is_found(self):
        self.assertEqual(find_forbidden_dependencies("libgtk-3-0 | libayatana-appindicator3-1"), ["libayatana-appindicator3-1"])

    def test_an_rpm_library_requirement_is_found(self):
        self.assertEqual(
            find_forbidden_dependencies("libgtk-3.so.0()(64bit)\nlibayatana-appindicator3.so.1()(64bit)\n"),
            ["libayatana-appindicator3.so.1()(64bit)"],
        )

    def test_an_empty_field_passes(self):
        self.assertEqual(find_forbidden_dependencies(""), [])


class CheckPackageTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix="wdt-package-check-test-"))
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)

    def test_an_rpm_requiring_an_appindicator_library_fails(self):
        rpm_command = write_rpm_script(self.directory, "libgtk-3.so.0()(64bit)\nlibappindicator3.so.1()(64bit)")

        failures = check_package(Path("scratch.rpm"), "unused", rpm_command)

        self.assertEqual(failures, ["scratch.rpm: Requires names libappindicator3.so.1()(64bit)"])

    def test_an_rpm_without_a_tray_library_passes(self):
        rpm_command = write_rpm_script(self.directory, "libgtk-3.so.0()(64bit)\nlibwebkit2gtk-4.1.so.0()(64bit)")

        self.assertEqual(check_package(Path("scratch.rpm"), "unused", rpm_command), [])

    def test_a_real_debian_package_declaring_the_ayatana_library_fails(self):
        package_path = build_debian_package(self.directory, "libwebkit2gtk-4.1-0, libayatana-appindicator3-1")

        failures = check_package(package_path, "dpkg-deb", "unused")

        self.assertEqual(failures, ["scratch.deb: Depends names libayatana-appindicator3-1"])

    def test_a_real_debian_package_recommending_the_ayatana_library_fails(self):
        package_path = build_debian_package(self.directory, "libgtk-3-0", recommends="libayatana-appindicator3-1")

        failures = check_package(package_path, "dpkg-deb", "unused")

        self.assertEqual(failures, ["scratch.deb: Recommends names libayatana-appindicator3-1"])

    def test_a_real_debian_package_pre_depending_on_a_dbusmenu_library_fails(self):
        package_path = build_debian_package(self.directory, "libgtk-3-0", pre_depends="libdbusmenu-gtk3-4")

        failures = check_package(package_path, "dpkg-deb", "unused")

        self.assertEqual(failures, ["scratch.deb: Pre-Depends names libdbusmenu-gtk3-4"])

    def test_an_rpm_recommending_an_appindicator_library_fails(self):
        rpm_command = write_rpm_script(self.directory, requires="libgtk-3.so.0()(64bit)", recommends="libayatana-appindicator3-1")

        failures = check_package(Path("scratch.rpm"), "unused", rpm_command)

        self.assertEqual(failures, ["scratch.rpm: Recommends names libayatana-appindicator3-1"])

    def test_a_real_debian_package_without_a_tray_library_passes(self):
        package_path = build_debian_package(self.directory, "libwebkit2gtk-4.1-0, libgtk-3-0")

        self.assertEqual(check_package(package_path, "dpkg-deb", "unused"), [])

    def test_a_file_that_is_no_package_is_rejected(self):
        with self.assertRaises(PackageCheckError):
            check_package(Path("scratch.zip"), "unused", "unused")

    def test_a_missing_reader_command_is_reported_as_a_failure(self):
        with self.assertRaises(PackageCheckError):
            check_package(Path("scratch.rpm"), "unused", str(self.directory / "missing-rpm"))


class MainTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix="wdt-package-check-main-test-"))
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)

    def test_the_exit_code_is_one_for_a_forbidden_dependency(self):
        package_path = build_debian_package(self.directory, "libayatana-appindicator3-1")

        self.assertEqual(main([str(package_path)]), 1)

    def test_the_exit_code_is_zero_for_a_clean_package(self):
        package_path = build_debian_package(self.directory, "libgtk-3-0")

        self.assertEqual(main([str(package_path)]), 0)

    def test_the_exit_code_is_one_when_a_reader_cannot_run(self):
        self.assertEqual(main(["--rpm-command", str(self.directory / "missing-rpm"), "scratch.rpm"]), 1)


if __name__ == "__main__":
    unittest.main()
