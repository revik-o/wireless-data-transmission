import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

FORBIDDEN_PACKAGE_NAME_FRAGMENTS = ("appindicator", "dbusmenu", "ayatana")
DEBIAN_DEPENDENCY_FIELDS = ("Depends", "Pre-Depends", "Recommends")
RPM_DEPENDENCY_QUERIES = {"Requires": "--requires", "Recommends": "--recommends"}
DEBIAN_SUFFIX = ".deb"
RPM_SUFFIX = ".rpm"
READER_LOCALE = "C"
ENTRY_SEPARATOR = re.compile(r"[,\n|]")
EXIT_CODE_SUCCESS = 0
EXIT_CODE_FAILURE = 1


class PackageCheckError(Exception):
    pass


def find_forbidden_dependencies(dependency_text: str) -> list[str]:
    entries = (entry.strip() for entry in ENTRY_SEPARATOR.split(dependency_text))
    return [
        entry
        for entry in entries
        if entry and any(fragment in entry.lower() for fragment in FORBIDDEN_PACKAGE_NAME_FRAGMENTS)
    ]


def run_reader(command: list[str]) -> str:
    try:
        completed = subprocess.run(command, check=True, capture_output=True, text=True, env={**os.environ, "LC_ALL": READER_LOCALE})
    except (OSError, subprocess.CalledProcessError) as failure:
        raise PackageCheckError(f"{' '.join(command)} failed: {failure}") from failure
    return completed.stdout


def read_debian_dependencies(package_path: Path, debian_command: str) -> dict[str, str]:
    return {
        field: run_reader([debian_command, "--field", str(package_path), field])
        for field in DEBIAN_DEPENDENCY_FIELDS
    }


def read_rpm_dependencies(package_path: Path, rpm_command: str) -> dict[str, str]:
    return {
        field: run_reader([rpm_command, "--query", "--package", query_option, str(package_path)])
        for field, query_option in RPM_DEPENDENCY_QUERIES.items()
    }


def read_dependencies(package_path: Path, debian_command: str, rpm_command: str) -> dict[str, str]:
    if package_path.suffix == DEBIAN_SUFFIX:
        return read_debian_dependencies(package_path, debian_command)
    if package_path.suffix == RPM_SUFFIX:
        return read_rpm_dependencies(package_path, rpm_command)
    raise PackageCheckError(f"{package_path} is neither a {DEBIAN_SUFFIX} nor a {RPM_SUFFIX} package")


def check_package(package_path: Path, debian_command: str, rpm_command: str) -> list[str]:
    failures = []
    for field, dependency_text in read_dependencies(package_path, debian_command, rpm_command).items():
        for entry in find_forbidden_dependencies(dependency_text):
            failures.append(f"{package_path.name}: {field} names {entry}")
    return failures


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fail when a package depends on an AppIndicator or dbusmenu package (D-44).")
    parser.add_argument("--debian-command", default="dpkg-deb")
    parser.add_argument("--rpm-command", default="rpm")
    parser.add_argument("package_paths", nargs="+", type=Path)
    return parser.parse_args(arguments)


def main(arguments: list[str]) -> int:
    parsed = parse_arguments(arguments)
    failures = []
    try:
        for package_path in parsed.package_paths:
            package_failures = check_package(package_path, parsed.debian_command, parsed.rpm_command)
            failures.extend(package_failures)
            if not package_failures:
                print(f"package check passed: {package_path.name}")
    except PackageCheckError as failure:
        print(f"package check failed: {failure}", file=sys.stderr)
        return EXIT_CODE_FAILURE
    for failure in failures:
        print(f"package check failed: {failure}", file=sys.stderr)
    return EXIT_CODE_FAILURE if failures else EXIT_CODE_SUCCESS


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
