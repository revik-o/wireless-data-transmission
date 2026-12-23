import contextlib
import io
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import apk_dex_report as report_module

DEX_HEADER_LENGTH = 112


def dex_bytes(method_reference_count: int) -> bytes:
    header = bytearray(DEX_HEADER_LENGTH)
    header[0:8] = b"dex\n039\x00"
    struct.pack_into("<I", header, report_module.METHOD_IDENTIFIERS_SIZE_OFFSET, method_reference_count)
    return bytes(header) + b"payload"


def dex_with_types(type_descriptors: list[str]) -> bytes:
    descriptor_count = len(type_descriptors)
    string_identifiers_offset = DEX_HEADER_LENGTH
    type_identifiers_offset = string_identifiers_offset + 4 * descriptor_count
    string_data = bytearray()
    string_data_offsets = []
    string_data_start = type_identifiers_offset + 4 * descriptor_count
    for descriptor in type_descriptors:
        encoded = descriptor.encode("utf-8")
        string_data_offsets.append(string_data_start + len(string_data))
        string_data += bytes([len(encoded) | 0x80, 0x01]) + encoded + b"\x00"
    header = bytearray(dex_bytes(descriptor_count)[:DEX_HEADER_LENGTH])
    struct.pack_into("<I", header, report_module.STRING_IDENTIFIERS_SIZE_OFFSET, descriptor_count)
    struct.pack_into("<I", header, report_module.STRING_IDENTIFIERS_OFFSET_OFFSET, string_identifiers_offset)
    struct.pack_into("<I", header, report_module.TYPE_IDENTIFIERS_SIZE_OFFSET, descriptor_count)
    struct.pack_into("<I", header, report_module.TYPE_IDENTIFIERS_OFFSET_OFFSET, type_identifiers_offset)
    string_identifiers = b"".join(struct.pack("<I", offset) for offset in string_data_offsets)
    type_identifiers = b"".join(struct.pack("<I", index) for index in range(descriptor_count))
    return bytes(header) + string_identifiers + type_identifiers + bytes(string_data)


FORBIDDEN_PACKAGE = "com.revik.wdt.conformance"
SHIPPED_TYPES = ["Lcom/revik/wdt/app/WdtApplication;", "Lcom/revik/wdt/conformancetools/Other;", "Lkotlin/Unit;"]


class ApkDexReportTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

    def build_apk(self, name: str, entries: dict[str, bytes]) -> Path:
        apk_path = Path(self.directory.name) / name
        with zipfile.ZipFile(apk_path, "w") as archive:
            for entry_name, content in entries.items():
                archive.writestr(entry_name, content)
        return apk_path

    def run_command(self, arguments: list[str]) -> tuple[int, str, str]:
        standard_output = io.StringIO()
        standard_error = io.StringIO()
        with contextlib.redirect_stdout(standard_output), contextlib.redirect_stderr(standard_error):
            exit_code = report_module.run(arguments)
        return exit_code, standard_output.getvalue(), standard_error.getvalue()

    def test_reads_method_reference_counts_in_dex_order(self):
        apk_path = self.build_apk(
            "multi.apk",
            {
                "classes10.dex": dex_bytes(30),
                "classes2.dex": dex_bytes(20),
                "classes.dex": dex_bytes(10),
                "AndroidManifest.xml": b"manifest",
            },
        )

        report = report_module.read_apk(apk_path)

        self.assertEqual(["classes.dex", "classes2.dex", "classes10.dex"], [dex_file.entry_name for dex_file in report.dex_files])
        self.assertEqual([10, 20, 30], [dex_file.method_reference_count for dex_file in report.dex_files])
        self.assertEqual(60, report.total_method_reference_count)

    def test_single_dex_apk_passes_and_is_reported(self):
        apk_path = self.build_apk("single.apk", {"classes.dex": dex_bytes(44858)})

        exit_code, output, errors = self.run_command(["--single-dex-apk", str(apk_path)])

        self.assertEqual(0, exit_code)
        self.assertIn("single.apk: 1 dex file(s), 44858 method references in total", output)
        self.assertIn("  classes.dex: 44858 method references", output)
        self.assertEqual("", errors)

    def test_two_dex_files_fail_the_single_dex_check(self):
        apk_path = self.build_apk("double.apk", {"classes.dex": dex_bytes(60000), "classes2.dex": dex_bytes(5)})

        exit_code, output, errors = self.run_command(["--single-dex-apk", str(apk_path)])

        self.assertEqual(1, exit_code)
        self.assertIn("double.apk: 2 dex file(s), 60005 method references in total", output)
        self.assertIn("FAILED: double.apk has 2 dex files", errors)

    def test_report_only_never_fails_on_several_dex_files(self):
        apk_path = self.build_apk("debug.apk", {"classes.dex": dex_bytes(60000), "classes2.dex": dex_bytes(5)})

        exit_code, output, _ = self.run_command(["--report-apk", str(apk_path)])

        self.assertEqual(0, exit_code)
        self.assertIn("classes2.dex: 5 method references", output)

    def test_apk_without_dex_fails_the_single_dex_check(self):
        apk_path = self.build_apk("empty.apk", {"AndroidManifest.xml": b"manifest"})

        exit_code, _, errors = self.run_command(["--single-dex-apk", str(apk_path)])

        self.assertEqual(1, exit_code)
        self.assertIn("contains no dex file", errors)

    def test_corrupt_dex_header_is_rejected(self):
        apk_path = self.build_apk("corrupt.apk", {"classes.dex": b"not a dex file at all"})

        with self.assertRaises(ValueError):
            report_module.read_apk(apk_path)

    def test_missing_apk_fails_with_one_clear_line(self):
        missing_path = Path(self.directory.name) / "missing.apk"

        exit_code, _, errors = self.run_command(["--single-dex-apk", str(missing_path)])

        self.assertEqual(1, exit_code)
        self.assertEqual(1, len(errors.strip().splitlines()))
        self.assertIn(f"FAILED: {missing_path}:", errors)

    def test_single_dex_apk_with_a_corrupt_header_fails_with_one_clear_line(self):
        apk_path = self.build_apk("corrupt.apk", {"classes.dex": b"not a dex file at all"})

        exit_code, _, errors = self.run_command(["--single-dex-apk", str(apk_path)])

        self.assertEqual(1, exit_code)
        self.assertEqual(1, len(errors.strip().splitlines()))
        self.assertIn(f"FAILED: {apk_path}: classes.dex is not a dex file", errors)

    def test_file_that_is_not_a_zip_fails_with_one_clear_line(self):
        apk_path = Path(self.directory.name) / "broken.apk"
        apk_path.write_bytes(b"plain text")

        exit_code, _, errors = self.run_command(["--report-apk", str(apk_path)])

        self.assertEqual(1, exit_code)
        self.assertIn(f"FAILED: {apk_path}:", errors)

    def test_signature_entries_fail_the_unsigned_check(self):
        apk_path = self.build_apk(
            "signed.apk",
            {"classes.dex": dex_bytes(1), "META-INF/CERT.RSA": b"x", "META-INF/CERT.SF": b"x"},
        )

        exit_code, _, errors = self.run_command(["--unsigned-apk", str(apk_path)])

        self.assertEqual(1, exit_code)
        self.assertIn("signed.apk carries signature entries: META-INF/CERT.RSA, META-INF/CERT.SF", errors)

    def test_unsigned_apk_passes_the_unsigned_check(self):
        apk_path = self.build_apk("unsigned.apk", {"classes.dex": dex_bytes(1), "META-INF/MANIFEST.MF": b"x"})

        exit_code, _, _ = self.run_command(["--unsigned-apk", str(apk_path)])

        self.assertEqual(0, exit_code)

    def test_reads_the_type_descriptors_of_a_dex_file(self):
        dex = dex_with_types(SHIPPED_TYPES)

        self.assertEqual(SHIPPED_TYPES, report_module.read_type_descriptors("classes.dex", dex))

    def test_release_apk_without_the_forbidden_package_passes(self):
        apk_path = self.build_apk("clean.apk", {"classes.dex": dex_with_types(SHIPPED_TYPES), "kotlin/kotlin.kotlin_builtins": b"x"})

        exit_code, _, errors = self.run_command(["--forbidden-package", FORBIDDEN_PACKAGE, "--forbidden-package-apk", str(apk_path)])

        self.assertEqual(0, exit_code)
        self.assertEqual("", errors)

    def test_a_class_of_the_forbidden_package_in_any_dex_file_fails(self):
        apk_path = self.build_apk(
            "leaky.apk",
            {
                "classes.dex": dex_with_types(SHIPPED_TYPES),
                "classes2.dex": dex_with_types(["Lcom/revik/wdt/conformance/vectors/VectorSet;"]),
            },
        )

        exit_code, _, errors = self.run_command(["--forbidden-package", FORBIDDEN_PACKAGE, "--forbidden-package-apk", str(apk_path)])

        self.assertEqual(1, exit_code)
        self.assertIn(
            "FAILED: leaky.apk classes2.dex contains the class Lcom/revik/wdt/conformance/vectors/VectorSet; "
            "of the package com.revik.wdt.conformance",
            errors,
        )

    def test_a_resource_of_the_forbidden_package_fails(self):
        apk_path = self.build_apk(
            "resources.apk",
            {"classes.dex": dex_with_types(SHIPPED_TYPES), "com/revik/wdt/conformance/vector-index.tsv": b"x"},
        )

        exit_code, _, errors = self.run_command(["--forbidden-package", FORBIDDEN_PACKAGE, "--forbidden-package-apk", str(apk_path)])

        self.assertEqual(1, exit_code)
        self.assertIn("resources.apk contains com/revik/wdt/conformance/vector-index.tsv", errors)

    def test_a_kept_class_of_the_forbidden_package_in_the_mapping_fails(self):
        mapping_path = Path(self.directory.name) / "mapping.txt"
        mapping_path.write_text(
            "# compiler: R8\n"
            "com.revik.wdt.app.WdtApplication -> com.revik.wdt.app.WdtApplication:\n"
            "com.revik.wdt.conformance.vectors.VectorSet -> a1:\n"
            "    int folderName -> a\n",
            encoding="utf-8",
        )

        exit_code, _, errors = self.run_command(
            ["--forbidden-package", FORBIDDEN_PACKAGE, "--forbidden-package-mapping", str(mapping_path)]
        )

        self.assertEqual(1, exit_code)
        self.assertIn(
            "mapping.txt:3 names the package com.revik.wdt.conformance: "
            "com.revik.wdt.conformance.vectors.VectorSet -> a1:",
            errors,
        )

    def test_an_inlined_or_merged_member_of_the_forbidden_package_in_the_mapping_fails(self):
        mapping_path = Path(self.directory.name) / "mapping.txt"
        mapping_path.write_text(
            "com.revik.wdt.app.WdtApplication -> com.revik.wdt.app.WdtApplication:\n"
            "    # {\"id\":\"sourceFile\",\"fileName\":\"com.revik.wdt.conformance.Comment.kt\"}\n"
            "    1:4:void com.revik.wdt.conformance.vectors.VectorSet.check():12:15 -> onCreate\n",
            encoding="utf-8",
        )

        exit_code, _, errors = self.run_command(
            ["--forbidden-package", FORBIDDEN_PACKAGE, "--forbidden-package-mapping", str(mapping_path)]
        )

        self.assertEqual(1, exit_code)
        self.assertEqual(1, len(errors.strip().splitlines()))
        self.assertIn("mapping.txt:3 names the package com.revik.wdt.conformance: 1:4:void", errors)

    def test_removed_classes_and_other_packages_in_the_mapping_pass(self):
        mapping_path = Path(self.directory.name) / "mapping.txt"
        mapping_path.write_text(
            "com.revik.wdt.conformance.vectors.VectorSet -> R8$$REMOVED$$CLASS$$7:\n"
            "com.revik.wdt.conformancetools.Other -> b2:\n",
            encoding="utf-8",
        )

        exit_code, _, errors = self.run_command(
            ["--forbidden-package", FORBIDDEN_PACKAGE, "--forbidden-package-mapping", str(mapping_path)]
        )

        self.assertEqual(0, exit_code)
        self.assertEqual("", errors)

    def test_a_missing_mapping_fails_with_one_clear_line(self):
        missing_path = Path(self.directory.name) / "missing-mapping.txt"

        exit_code, _, errors = self.run_command(
            ["--forbidden-package", FORBIDDEN_PACKAGE, "--forbidden-package-mapping", str(missing_path)]
        )

        self.assertEqual(1, exit_code)
        self.assertEqual(1, len(errors.strip().splitlines()))
        self.assertIn("missing-mapping.txt", errors)

    def test_a_forbidden_package_check_without_a_package_is_a_usage_error(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            report_module.parse_arguments(["--forbidden-package-apk", "release.apk"])


if __name__ == "__main__":
    unittest.main()
