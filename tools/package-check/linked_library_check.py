import argparse
import re
import sys
from pathlib import Path

from package_check import FORBIDDEN_PACKAGE_NAME_FRAGMENTS, PackageCheckError, run_reader

SEARCH_PATH_ENTRY = re.compile(r"\((?P<kind>RPATH|RUNPATH)\)\s+Library (?:rpath|runpath):\s+\[(?P<path>[^\]]*)\]")
NEEDED_ENTRY = re.compile(r"\(NEEDED\)\s+Shared library:\s+\[(?P<library>[^\]]+)\]")
EXIT_CODE_SUCCESS = 0
EXIT_CODE_FAILURE = 1


def read_dynamic_section(binary_path: Path, readelf_command: str) -> str:
    return run_reader([readelf_command, "--dynamic", str(binary_path)])


def find_forbidden_libraries(needed_libraries: list[str]) -> list[str]:
    return [
        library
        for library in needed_libraries
        if any(fragment in library.lower() for fragment in FORBIDDEN_PACKAGE_NAME_FRAGMENTS)
    ]


def find_forbidden_strings(binary_path: Path) -> list[str]:
    try:
        content = binary_path.read_bytes().lower()
    except OSError as failure:
        raise PackageCheckError(f"{binary_path} cannot be read: {failure}") from failure
    return [fragment for fragment in FORBIDDEN_PACKAGE_NAME_FRAGMENTS if fragment.encode("ascii") in content]


def check_binary(binary_path: Path, readelf_command: str) -> list[str]:
    dynamic_section = read_dynamic_section(binary_path, readelf_command)
    needed_libraries = NEEDED_ENTRY.findall(dynamic_section)
    if not needed_libraries:
        raise PackageCheckError(f"{binary_path.name} lists no needed library, so it is not a dynamically linked binary")
    failures = [f"{binary_path.name}: NEEDED names {library}" for library in find_forbidden_libraries(needed_libraries)]
    failures.extend(f"{binary_path.name}: {match.group('kind')} sets the library search path {match.group('path')}" for match in SEARCH_PATH_ENTRY.finditer(dynamic_section))
    failures.extend(f"{binary_path.name}: the file contains the text {fragment}, which a library opened at run time would need" for fragment in find_forbidden_strings(binary_path))
    return failures


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fail when a Linux binary links an AppIndicator or dbusmenu library (D-44).")
    parser.add_argument("--readelf-command", default="readelf")
    parser.add_argument("binary_path", type=Path)
    return parser.parse_args(arguments)


def main(arguments: list[str]) -> int:
    parsed = parse_arguments(arguments)
    try:
        failures = check_binary(parsed.binary_path, parsed.readelf_command)
    except PackageCheckError as failure:
        print(f"linked library check failed: {failure}", file=sys.stderr)
        return EXIT_CODE_FAILURE
    for failure in failures:
        print(f"linked library check failed: {failure}", file=sys.stderr)
    if not failures:
        print(f"linked library check passed: {parsed.binary_path.name}")
    return EXIT_CODE_FAILURE if failures else EXIT_CODE_SUCCESS


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
