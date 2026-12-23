import argparse
import re
import struct
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

DEX_ENTRY_PATTERN = re.compile(r"^classes\d*\.dex$")
SIGNATURE_ENTRY_PATTERN = re.compile(r"^META-INF/[^/]+\.(RSA|DSA|EC|SF)$", re.IGNORECASE)
DEX_MAGIC_PREFIX = b"dex\n"
DEX_MAGIC_LENGTH = 8
STRING_IDENTIFIERS_SIZE_OFFSET = 56
STRING_IDENTIFIERS_OFFSET_OFFSET = 60
TYPE_IDENTIFIERS_SIZE_OFFSET = 64
TYPE_IDENTIFIERS_OFFSET_OFFSET = 68
METHOD_IDENTIFIERS_SIZE_OFFSET = 88
HEADER_LENGTH = METHOD_IDENTIFIERS_SIZE_OFFSET + 4
UNSIGNED_INTEGER_LENGTH = 4
LEB128_CONTINUATION_BIT = 0x80
MAPPING_CLASS_LINE_PATTERN = re.compile(r"^(\S+) -> (\S+):$")
REMOVED_CLASS_PREFIX = "R8$$REMOVED$$CLASS$$"
MAPPING_COMMENT_PREFIX = "#"
EXIT_CODE_SUCCESS = 0
EXIT_CODE_FAILURE = 1


@dataclass(frozen=True, kw_only=True)
class DexFileReport:
    entry_name: str
    method_reference_count: int


@dataclass(frozen=True, kw_only=True)
class ApkDexReport:
    apk_path: Path
    dex_files: tuple[DexFileReport, ...]
    signature_entries: tuple[str, ...]

    @property
    def dex_file_count(self) -> int:
        return len(self.dex_files)

    @property
    def total_method_reference_count(self) -> int:
        return sum(dex_file.method_reference_count for dex_file in self.dex_files)


def dex_sort_key(entry_name: str) -> int:
    digits = entry_name.removeprefix("classes").removesuffix(".dex")
    return int(digits) if digits else 1


def read_method_reference_count(entry_name: str, header: bytes) -> int:
    if len(header) < HEADER_LENGTH or not header.startswith(DEX_MAGIC_PREFIX):
        raise ValueError(f"{entry_name} is not a dex file")
    (method_reference_count,) = struct.unpack_from("<I", header, METHOD_IDENTIFIERS_SIZE_OFFSET)
    return method_reference_count


def read_apk(apk_path: Path) -> ApkDexReport:
    with zipfile.ZipFile(apk_path) as archive:
        entry_names = archive.namelist()
        dex_entry_names = sorted(
            (entry_name for entry_name in entry_names if DEX_ENTRY_PATTERN.match(entry_name)),
            key=dex_sort_key,
        )
        dex_files = []
        for entry_name in dex_entry_names:
            with archive.open(entry_name) as dex_stream:
                header = dex_stream.read(HEADER_LENGTH)
            dex_files.append(
                DexFileReport(
                    entry_name=entry_name,
                    method_reference_count=read_method_reference_count(entry_name, header),
                )
            )
    signature_entries = tuple(entry_name for entry_name in entry_names if SIGNATURE_ENTRY_PATTERN.match(entry_name))
    return ApkDexReport(apk_path=apk_path, dex_files=tuple(dex_files), signature_entries=signature_entries)


def skip_uleb128(dex: bytes, offset: int) -> int:
    while dex[offset] & LEB128_CONTINUATION_BIT:
        offset += 1
    return offset + 1


def read_string(dex: bytes, string_index: int, string_identifiers_offset: int) -> str:
    (string_data_offset,) = struct.unpack_from(
        "<I", dex, string_identifiers_offset + string_index * UNSIGNED_INTEGER_LENGTH
    )
    text_start = skip_uleb128(dex, string_data_offset)
    text_end = dex.index(b"\x00", text_start)
    return dex[text_start:text_end].decode("utf-8", errors="replace")


def read_type_descriptors(entry_name: str, dex: bytes) -> list[str]:
    read_method_reference_count(entry_name, dex[:HEADER_LENGTH])
    (string_identifiers_offset,) = struct.unpack_from("<I", dex, STRING_IDENTIFIERS_OFFSET_OFFSET)
    (type_identifiers_size,) = struct.unpack_from("<I", dex, TYPE_IDENTIFIERS_SIZE_OFFSET)
    (type_identifiers_offset,) = struct.unpack_from("<I", dex, TYPE_IDENTIFIERS_OFFSET_OFFSET)
    descriptors = []
    for type_index in range(type_identifiers_size):
        (string_index,) = struct.unpack_from("<I", dex, type_identifiers_offset + type_index * UNSIGNED_INTEGER_LENGTH)
        descriptors.append(read_string(dex, string_index, string_identifiers_offset))
    return descriptors


def judge_forbidden_packages_in_apk(apk_path: Path, forbidden_packages: list[str]) -> list[str]:
    failures = []
    with zipfile.ZipFile(apk_path) as archive:
        for entry_name in archive.namelist():
            entry_packages = [package for package in forbidden_packages if entry_name.startswith(package_path(package))]
            failures.extend(f"{apk_path.name} contains {entry_name} of the package {package}" for package in entry_packages)
            if DEX_ENTRY_PATTERN.match(entry_name):
                failures.extend(
                    f"{apk_path.name} {entry_name} contains the class {descriptor} of the package {package}"
                    for descriptor in read_type_descriptors(entry_name, archive.read(entry_name))
                    for package in forbidden_packages
                    if descriptor.startswith(f"L{package_path(package)}")
                )
    return failures


def judge_forbidden_packages_in_mapping(mapping_path: Path, forbidden_packages: list[str]) -> list[str]:
    failures = []
    for line_number, line in enumerate(mapping_path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.lstrip().startswith(MAPPING_COMMENT_PREFIX):
            continue
        match = MAPPING_CLASS_LINE_PATTERN.match(line)
        if match is not None and match.group(2).startswith(REMOVED_CLASS_PREFIX):
            continue
        failures.extend(
            f"{mapping_path}:{line_number} names the package {package}: {line.strip()}"
            for package in forbidden_packages
            if f"{package}." in line
        )
    return failures


def package_path(package: str) -> str:
    return package.replace(".", "/") + "/"


def format_report(report: ApkDexReport) -> list[str]:
    lines = [
        f"{report.apk_path.name}: {report.dex_file_count} dex file(s), "
        f"{report.total_method_reference_count} method references in total"
    ]
    lines.extend(
        f"  {dex_file.entry_name}: {dex_file.method_reference_count} method references"
        for dex_file in report.dex_files
    )
    return lines


def judge_single_dex(report: ApkDexReport) -> list[str]:
    if report.dex_file_count == 0:
        return [f"{report.apk_path.name} contains no dex file"]
    if report.dex_file_count > 1:
        return [
            f"{report.apk_path.name} has {report.dex_file_count} dex files, "
            f"{report.total_method_reference_count} method references in total; "
            "the legacy release APK must fit one dex file (D-55)"
        ]
    return []


def judge_unsigned(report: ApkDexReport) -> list[str]:
    if report.signature_entries:
        return [f"{report.apk_path.name} carries signature entries: {', '.join(report.signature_entries)}"]
    return []


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Report the dex files of APKs, enforce the single dex rule and keep forbidden packages out")
    parser.add_argument("--report-apk", action="append", default=[], type=Path)
    parser.add_argument("--single-dex-apk", action="append", default=[], type=Path)
    parser.add_argument("--unsigned-apk", action="append", default=[], type=Path)
    parser.add_argument("--forbidden-package", action="append", default=[])
    parser.add_argument("--forbidden-package-apk", action="append", default=[], type=Path)
    parser.add_argument("--forbidden-package-mapping", action="append", default=[], type=Path)
    parsed = parser.parse_args(arguments)
    if (parsed.forbidden_package_apk or parsed.forbidden_package_mapping) and not parsed.forbidden_package:
        parser.error("--forbidden-package-apk and --forbidden-package-mapping need at least one --forbidden-package")
    return parsed


def judge_forbidden_packages(parsed: argparse.Namespace) -> list[str]:
    failures = []
    for apk_path in parsed.forbidden_package_apk:
        failures.extend(judge_forbidden_packages_in_apk(apk_path, parsed.forbidden_package))
    for mapping_path in parsed.forbidden_package_mapping:
        failures.extend(judge_forbidden_packages_in_mapping(mapping_path, parsed.forbidden_package))
    return failures


def run(arguments: list[str]) -> int:
    parsed = parse_arguments(arguments)
    failures = []
    reported_paths = [*parsed.report_apk, *parsed.single_dex_apk, *parsed.unsigned_apk]
    reports = {}
    for apk_path in dict.fromkeys(reported_paths):
        try:
            reports[apk_path] = read_apk(apk_path)
        except (FileNotFoundError, zipfile.BadZipFile, ValueError) as error:
            print(f"FAILED: {apk_path}: {error}", file=sys.stderr)
            return EXIT_CODE_FAILURE
    for report in reports.values():
        print("\n".join(format_report(report)))
    for apk_path in parsed.single_dex_apk:
        failures.extend(judge_single_dex(reports[apk_path]))
    for apk_path in parsed.unsigned_apk:
        failures.extend(judge_unsigned(reports[apk_path]))
    try:
        failures.extend(judge_forbidden_packages(parsed))
    except (OSError, zipfile.BadZipFile, ValueError, struct.error, IndexError) as error:
        print(f"FAILED: {error}", file=sys.stderr)
        return EXIT_CODE_FAILURE
    for failure in failures:
        print(f"FAILED: {failure}", file=sys.stderr)
    return EXIT_CODE_FAILURE if failures else EXIT_CODE_SUCCESS


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
